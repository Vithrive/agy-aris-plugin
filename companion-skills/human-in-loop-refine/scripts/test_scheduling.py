"""Regression tests for verification scheduling in refine_round.py."""

import argparse
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("refine_round.py")
SPEC = importlib.util.spec_from_file_location("refine_round_scheduling", SCRIPT)
refine_round = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(refine_round)

INPUTS = "# Inputs\nNotes reviewed.\n"


class SchedulingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="hil-scheduling-")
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
        (self.rd / "REVISION.md").write_text("# Revision\nRevised plan.\n\n" + revision,
                                              encoding="utf-8")

    def approve(self):
        return refine_round.cmd_approve(argparse.Namespace(round=self.rid, stage="triage"), self.root)

    def check(self):
        return refine_round.cmd_check(argparse.Namespace(round=self.rid), self.root)

    def queue(self, change=None):
        return refine_round.cmd_queue(argparse.Namespace(round=self.rid, change=change), self.root)

    def link(self, slug="trial-one", status="open", verdict=None):
        path = self.root / "_verify-idea-stage" / slug / "STATUS.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"status": status, "verdict": verdict}), encoding="utf-8")

    def test_pending_and_deferred_are_separate(self):
        self.write_docs("- [ ] C01 [验证] First ｜安排：待执行\n"
                        "- [ ] C02 [验证] Second ｜安排：暂存\n")
        self.approve()
        out = self.check()
        self.assertEqual([item["id"] for item in out["execution_queue"]], ["C01"])
        self.assertEqual([item["change"] for item in out["deferred"]], ["C02"])
        self.assertEqual([item["change"] for item in out["waiting"]], ["C01"])

    def test_old_format_is_unscheduled_not_started(self):
        self.write_docs("- [ ] C01 [验证] Legacy format\n")
        out = self.check()
        self.assertEqual(out["execution_queue"], [])
        self.assertEqual([x["change"] for x in out["unscheduled"]], ["C01"])
        self.assertEqual(out["waiting"], [])
        with self.assertRaises(refine_round.RefineError):
            self.approve()

    def test_queue_empty_until_triage_approved(self):
        self.assertEqual(self.check()["execution_queue"], [])
        self.assertEqual(self.queue()["execution_queue"], [])
        self.assertTrue(self.queue()["dispatch_blockers"])

    def test_approved_pending_unlinked_verification_is_queued(self):
        self.approve()
        out = self.queue()
        self.assertEqual([item["id"] for item in out["execution_queue"]], ["C01"])

    def test_linked_legacy_verification_is_tracked_not_restarted(self):
        self.write_docs("- [ ] C01 [验证] Existing run ｜验证：trial-one\n")
        self.link()
        self.approve()
        out = self.check()
        self.assertEqual(out["execution_queue"], [])
        self.assertEqual([item["change"] for item in out["waiting"]], ["C01"])
        self.assertEqual(self.queue()["execution_queue"], [])

    def test_conflicting_schedule_markers_are_rejected(self):
        self.write_docs("- [ ] C01 [验证] Conflict ｜安排：待执行 ｜安排：暂存\n")
        self.assertTrue(self.check()["schedule_errors"])
        with self.assertRaises(refine_round.RefineError):
            self.approve()

    def test_unknown_schedule_marker_is_rejected(self):
        self.write_docs("- [ ] C01 [验证] Unknown ｜安排：later\n")
        self.assertTrue(self.check()["schedule_errors"])
        with self.assertRaises(refine_round.RefineError):
            self.approve()

    def test_explicitly_selecting_deferred_item_is_rejected(self):
        self.write_docs("- [ ] C01 [验证] Deferred ｜安排：暂存\n")
        self.approve()
        with self.assertRaises(refine_round.RefineError):
            self.queue("C01")

    def test_moving_deferred_item_to_pending_invalidates_approval(self):
        self.write_docs("- [ ] C01 [验证] Deferred ｜安排：暂存\n")
        self.approve()
        self.write_docs("- [ ] C01 [验证] Deferred ｜安排：待执行\n")
        self.assertEqual(self.queue()["execution_queue"], [])
        self.assertTrue(self.check()["schedule_review_required"])
        self.approve()
        self.assertEqual([item["id"] for item in self.queue()["execution_queue"]], ["C01"])

    def test_adding_change_invalidates_previous_triage_approval(self):
        self.approve()
        self.write_docs("- [ ] C01 [验证] First ｜安排：待执行\n"
                        "- [ ] C02 [验证] Added ｜安排：待执行\n")
        self.assertEqual(self.queue()["execution_queue"], [])
        self.assertTrue(self.check()["schedule_review_required"])
        self.approve()
        self.assertEqual({x["id"] for x in self.queue()["execution_queue"]}, {"C01", "C02"})

    def test_dropped_item_never_enters_execution_queue(self):
        self.write_docs("- [-] C01 [验证] Dropped ｜安排：待执行\n")
        self.approve()
        self.assertEqual(self.queue()["execution_queue"], [])

    def test_point_selection_rejects_unknown_change(self):
        self.approve()
        with self.assertRaises(refine_round.RefineError):
            self.queue("C99")

    def test_point_selection_rejects_already_linked_change(self):
        self.write_docs("- [ ] C01 [验证] Existing ｜安排：待执行 ｜验证：trial-one\n")
        self.link()
        self.approve()
        with self.assertRaises(refine_round.RefineError):
            self.queue("C01")

    def test_linking_a_run_keeps_other_approved_items_dispatchable(self):
        self.write_docs("- [ ] C01 [验证] First ｜安排：待执行\n"
                        "- [ ] C02 [验证] Second ｜安排：待执行\n")
        self.approve()
        self.write_docs("- [ ] C01 [验证] First ｜安排：待执行 ｜验证：trial-one\n"
                        "- [ ] C02 [验证] Second ｜安排：待执行\n")
        self.link()
        self.assertFalse(self.check()["schedule_review_required"])
        self.assertEqual([x["id"] for x in self.queue()["execution_queue"]], ["C02"])

    def test_deferred_only_round_does_not_wait_for_experiment(self):
        self.write_docs("- [ ] C01 [验证] Deferred ｜安排：暂存\n")
        self.approve()
        self.assertEqual(self.check()["phase"], "confirm")
        self.assertEqual(self.check()["waiting"], [])

    def test_duplicate_ids_block_approval_and_dispatch(self):
        self.write_docs("- [ ] C01 [验证] First ｜安排：待执行\n"
                        "- [ ] C01 [验证] Held ｜安排：暂存\n")
        self.assertEqual(self.queue()["execution_queue"], [])
        with self.assertRaises(refine_round.RefineError):
            self.approve()

    def test_mainline_drift_blocks_dispatch(self):
        self.approve()
        (self.root / "src").mkdir()
        (self.root / "src/core.py").write_text("changed", encoding="utf-8")
        self.assertEqual(self.queue()["execution_queue"], [])
        with self.assertRaises(refine_round.RefineError):
            self.queue("C01")


if __name__ == "__main__":
    unittest.main()
