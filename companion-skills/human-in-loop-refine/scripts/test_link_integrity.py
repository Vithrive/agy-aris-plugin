"""Regression tests for durable verification-link deduplication."""

import argparse
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("refine_round.py")
SPEC = importlib.util.spec_from_file_location("refine_round_link_integrity", SCRIPT)
refine_round = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(refine_round)

INPUTS = "# Inputs\nNotes reviewed.\n"


class LinkIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="hil-link-integrity-")
        self.root = Path(self.temp.name).resolve() / "project"
        self.root.mkdir()
        created = refine_round.cmd_new(argparse.Namespace(title="test"), self.root)
        self.rid = created["round"]
        self.rd = self.root / "_refine" / self.rid
        self.write_docs("- [ ] C01 [验证] Example hypothesis ｜安排：待执行\n")

    def tearDown(self):
        self.temp.cleanup()

    def write_docs(self, revision):
        (self.rd / "INPUTS.md").write_text(INPUTS, encoding="utf-8")
        (self.rd / "REVISION.md").write_text(
            "# Revision\nRevised plan.\n\n" + revision,
            encoding="utf-8",
        )

    def approve(self):
        return refine_round.cmd_approve(
            argparse.Namespace(round=self.rid, stage="triage"),
            self.root,
        )

    def check(self):
        return refine_round.cmd_check(
            argparse.Namespace(round=self.rid),
            self.root,
        )

    def queue(self, change=None):
        return refine_round.cmd_queue(
            argparse.Namespace(round=self.rid, change=change),
            self.root,
        )

    def link(self, slug="trial-one", status="open", verdict=None, source=None):
        path = self.root / "_verify-idea-stage" / slug / "STATUS.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"status": status, "verdict": verdict}
        if source is not None:
            payload["source"] = source
        path.write_text(json.dumps(payload), encoding="utf-8")

    def round_state(self):
        path = self.rd / "STATUS.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def queue_ids(self):
        return [item["id"] for item in self.queue()["execution_queue"]]

    def assert_blocked(self, output, change="C01"):
        self.assertEqual(output["execution_queue"], [], output)
        self.assertTrue(
            output["schedule_errors"] or output["schedule_review_required"],
            output,
        )
        with self.assertRaises(refine_round.RefineError):
            self.queue(change)

    def test_backtick_wrapped_link_is_recognized_without_restart(self):
        self.write_docs(
            "- [ ] C01 [验证] Existing run ｜安排：待执行 ｜验证：`trial-one`\n"
        )
        parsed = refine_round.parse_changes(
            "- [ ] C01 [验证] Existing run ｜安排：待执行 ｜验证：`trial-one`\n"
        )
        self.assertEqual(parsed[0]["verify"], "trial-one")
        self.assertFalse(parsed[0]["verify_error"])

        self.link("trial-one")
        self.approve()
        out = self.check()
        self.assertEqual(out["execution_queue"], [])
        self.assertFalse(out["schedule_review_required"])
        self.assertEqual([item["change"] for item in out["waiting"]], ["C01"])
        with self.assertRaises(refine_round.RefineError):
            self.queue("C01")

    def test_invalid_duplicate_overlong_and_punctuated_slugs_block_dispatch(self):
        cases = (
            ("illegal underscore", "trial_one", "trial"),
            ("illegal uppercase", "Trial-One", None),
            ("overlong", "a" * 65, "a" * 64),
            ("trailing punctuation", "trial-one.", "trial-one"),
            ("duplicate field", "trial-one ｜验证：trial-two", "trial-one"),
        )
        for label, raw_slug, plausible_prefix in cases:
            with self.subTest(label=label):
                if plausible_prefix:
                    # A valid prefix must not let the malformed full field pass.
                    self.link(plausible_prefix)
                self.write_docs(
                    "- [ ] C01 [验证] Malformed link ｜安排：待执行 "
                    f"｜验证：{raw_slug}\n"
                )
                out = self.check()
                self.assertTrue(out["changes"][0]["verify_error"], out)
                self.assert_blocked(out)
                with self.assertRaises(refine_round.RefineError):
                    self.approve()

    def test_triage_links_are_persisted_and_merged_on_reapproval(self):
        self.write_docs(
            "- [ ] C01 [验证] First ｜安排：待执行 ｜验证：trial-one\n"
            "- [ ] C02 [验证] Second ｜安排：待执行 ｜验证：trial-two\n"
        )
        self.link("trial-one")
        self.link("trial-two")
        self.approve()
        self.assertEqual(
            self.round_state()["triage_links"],
            {"C01": "trial-one", "C02": "trial-two"},
        )

        self.write_docs(
            "- [ ] C01 [验证] First ｜安排：待执行 ｜验证：trial-one\n"
            "- [ ] C02 [验证] Second ｜安排：待执行 ｜验证：trial-two\n"
            "- [ ] C03 [验证] Third ｜安排：待执行 ｜验证：trial-three\n"
        )
        self.link("trial-three")
        self.approve()
        self.assertEqual(
            self.round_state()["triage_links"],
            {
                "C01": "trial-one",
                "C02": "trial-two",
                "C03": "trial-three",
            },
        )

    def test_legacy_link_without_source_is_protected_after_approval(self):
        self.link("legacy-run")
        self.write_docs("- [ ] C01 [验证] Existing ｜安排：待执行 ｜验证：legacy-run\n")
        self.approve()
        self.write_docs("- [ ] C01 [验证] Existing ｜安排：待执行\n")
        self.assert_blocked(self.check())
        with self.assertRaises(refine_round.RefineError):
            self.approve()

    def test_missing_link_pauses_round_then_repair_restores_other_dispatch(self):
        self.write_docs("- [ ] C01 [验证] First ｜安排：待执行\n"
                        "- [ ] C02 [验证] Second ｜安排：待执行\n")
        self.approve()
        self.link("first-run", source="refine r01 C01")
        self.assertEqual(self.queue_ids(), [])
        self.write_docs("- [ ] C01 [验证] First ｜安排：待执行 ｜验证：first-run\n"
                        "- [ ] C02 [验证] Second ｜安排：待执行\n")
        self.assertFalse(self.check()["schedule_review_required"])
        self.assertEqual(self.queue_ids(), ["C02"])

    def test_source_record_blocks_link_removed_before_approval(self):
        self.write_docs(
            "- [ ] C01 [验证] Existing run ｜安排：待执行 ｜验证：trial-one\n"
        )
        self.link("trial-one", source="refine r01 C01")
        self.write_docs("- [ ] C01 [验证] Existing run ｜安排：待执行\n")

        try:
            self.approve()
        except refine_round.RefineError:
            # Approval may reject the already-detectable loss; either way the
            # dispatch gate must remain closed.
            pass
        self.assert_blocked(self.check())

    def test_source_created_after_approval_blocks_loss_without_check(self):
        self.write_docs("- [ ] C01 [验证] New run ｜安排：待执行\n")
        self.approve()
        self.assertEqual(self.queue_ids(), ["C01"])

        self.link("late-run", source="refine r01 C01")
        self.write_docs(
            "- [ ] C01 [验证] New run ｜安排：待执行 ｜验证：late-run\n"
        )
        # Deliberately do not check between writing and deleting this link.
        self.write_docs("- [ ] C01 [验证] New run ｜安排：待执行\n")

        self.assertEqual(self.round_state()["triage_links"], {})
        self.assert_blocked(self.check())

    def test_reapproval_does_not_clear_source_link_deduplication(self):
        self.write_docs(
            "- [ ] C01 [验证] Existing run ｜安排：待执行 ｜验证：trial-one\n"
        )
        self.link("trial-one", source="refine r01 C01")
        self.approve()
        self.write_docs("- [ ] C01 [验证] Existing run ｜安排：待执行\n")
        self.assert_blocked(self.check())

        with self.assertRaises(refine_round.RefineError):
            self.approve()
        self.assertEqual(self.round_state()["triage_links"]["C01"], "trial-one")
        self.assert_blocked(self.check())

    def test_switching_link_to_unrelated_slug_blocks_and_restoring_clears_it(self):
        self.write_docs(
            "- [ ] C01 [验证] Existing run ｜安排：待执行 ｜验证：trial-one\n"
        )
        self.link("trial-one", source="refine r01 C01")
        self.approve()

        self.link("trial-unrelated")
        self.write_docs(
            "- [ ] C01 [验证] Existing run ｜安排：待执行 "
            "｜验证：trial-unrelated\n"
        )
        self.assert_blocked(self.check())

        self.write_docs(
            "- [ ] C01 [验证] Existing run ｜安排：待执行 ｜验证：trial-one\n"
        )
        restored = self.check()
        self.assertFalse(restored["schedule_errors"], restored)
        self.assertFalse(restored["schedule_review_required"], restored)
        self.assertEqual(restored["execution_queue"], [])
        with self.assertRaises(refine_round.RefineError):
            self.queue("C01")

    def test_new_change_id_can_dispatch_a_distinct_follow_up(self):
        self.write_docs(
            "- [ ] C01 [验证] Existing run ｜安排：待执行 ｜验证：trial-one\n"
        )
        self.link("trial-one", source="refine r01 C01")
        self.approve()

        self.write_docs(
            "- [ ] C01 [验证] Existing run ｜安排：待执行 "
            "｜验证：trial-unrelated\n"
        )
        self.link("trial-unrelated")
        self.assert_blocked(self.check())

        self.write_docs(
            "- [ ] C01 [验证] Existing run ｜安排：待执行 ｜验证：trial-one\n"
            "- [ ] C02 [验证] Follow-up run ｜安排：待执行\n"
        )
        self.approve()
        self.assertEqual(self.queue_ids(), ["C02"])

    def test_normal_post_approval_link_does_not_require_reapproval(self):
        self.write_docs(
            "- [ ] C01 [验证] First ｜安排：待执行\n"
            "- [ ] C02 [验证] Second ｜安排：待执行\n"
        )
        self.approve()
        self.assertEqual(set(self.queue_ids()), {"C01", "C02"})

        self.link("created-after-approval", source="refine r01 C01")
        self.write_docs(
            "- [ ] C01 [验证] First ｜安排：待执行 "
            "｜验证：created-after-approval\n"
            "- [ ] C02 [验证] Second ｜安排：待执行\n"
        )
        out = self.check()
        self.assertFalse(out["schedule_errors"], out)
        self.assertFalse(out["schedule_review_required"], out)
        self.assertEqual([item["id"] for item in out["execution_queue"]], ["C02"])
        self.assertEqual(self.queue_ids(), ["C02"])

    def test_completed_verdicts_do_not_requeue(self):
        self.write_docs(
            "- [ ] C01 [验证] Supported ｜安排：待执行 ｜验证：trial-supported\n"
            "- [ ] C02 [验证] Refuted ｜安排：待执行 ｜验证：trial-refuted\n"
            "- [ ] C03 [验证] Inconclusive ｜安排：待执行 ｜验证：trial-inconclusive\n"
        )
        self.link("trial-supported", status="closed", verdict="supported")
        self.link("trial-refuted", status="closed", verdict="refuted")
        self.link("trial-inconclusive", status="closed", verdict="inconclusive")
        self.approve()

        out = self.check()
        self.assertEqual(out["execution_queue"], [])
        with self.assertRaises(refine_round.RefineError):
            self.queue("C01")
        with self.assertRaises(refine_round.RefineError):
            self.queue("C02")
        with self.assertRaises(refine_round.RefineError):
            self.queue("C03")

    def test_queue_is_read_only_for_round_and_verification_status(self):
        self.write_docs(
            "- [ ] C01 [验证] Existing run ｜安排：待执行 ｜验证：trial-one\n"
        )
        self.link("trial-one", source="refine r01 C01")
        self.approve()
        before = {
            path.relative_to(self.root).as_posix(): path.read_bytes()
            for path in self.root.rglob("STATUS.json")
        }

        self.queue()

        after = {
            path.relative_to(self.root).as_posix(): path.read_bytes()
            for path in self.root.rglob("STATUS.json")
        }
        self.assertEqual(after, before)

    def test_three_line_low_photon_squeeze_stock_scenario(self):
        self.write_docs(
            "- [ ] C01 [验证] Low-photon loss control ｜安排：待执行\n"
            "- [ ] C02 [依据] Squeeze debug prerequisite\n"
            "- [ ] C03 [验证] Stock forecast ｜安排：暂存\n"
        )
        self.approve()

        out = self.check()
        self.assertEqual([item["id"] for item in out["execution_queue"]], ["C01"])
        self.assertEqual([item["change"] for item in out["deferred"]], ["C03"])
        self.assertNotIn("C02", [item["id"] for item in out["execution_queue"]])
        self.assertEqual([item["id"] for item in self.queue()["execution_queue"]], ["C01"])
        with self.assertRaises(refine_round.RefineError):
            self.queue("C03")


if __name__ == "__main__":
    unittest.main()
