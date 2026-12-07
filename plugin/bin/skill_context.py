"""Resolve an isolated Antigravity / Codex ARIS child context without executing the workflow."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def contained(path, parent):
    resolved = path.resolve()
    if not resolved.is_relative_to(parent.resolve()):
        raise ValueError(f"Path escapes isolation directory: {path}")
    return resolved


def isolated(path, project):
    current = project
    for part in path.relative_to(project).parts:
        current /= part
        if current.is_symlink() or current.is_junction():
            raise ValueError(f"Linked isolation path is not allowed: {current}")
    return contained(path, project)


def default_repo():
    env_repo = os.environ.get("ARIS_REPO", "").strip()
    if env_repo:
        return env_repo
    pointer = Path.home() / ".aris/repo"
    if pointer.is_file():
        pointed = pointer.read_text(encoding="utf-8", errors="replace").strip()
        if pointed and Path(pointed).is_dir():
            return pointed
    for candidate in (
        Path.home() / ".agents/skills/aris",
        Path.home() / ".claude/skills/aris",
    ):
        if (candidate / "skills").is_dir():
            return str(candidate)
    return str(Path.home() / ".agents/skills/aris")


def resolve_skill_entry(repo, skill):
    for rel in (
        Path("skills/skills-codex") / skill / "SKILL.md",
        Path("skills") / skill / "SKILL.md",
    ):
        cand = contained(repo / rel, repo)
        if cand.is_file():
            return cand
    raise ValueError(f"ARIS skill not found: {skill}")


def prepare(project, mode, identity, skill, repo, reviewer=None, model=None, host="codex"):
    project, repo = Path(project).resolve(), Path(repo).resolve()
    if not project.is_dir() or project == repo or project in (Path.home() / ".codex", Path.home() / ".agents"):
        raise ValueError("Use the research project root")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", identity):
        raise ValueError("Invalid round or verification identifier")
    if not re.fullmatch(r"[a-z0-9-]+", skill):
        raise ValueError("Invalid ARIS skill")
    entry = resolve_skill_entry(repo, skill)
    if mode == "refine":
        if not re.fullmatch(r"r\d{2,}", identity):
            raise ValueError("Expected refinement round r01, r02, ...")
        anchor = isolated(project / "_refine" / identity, project)
    else:
        anchor = isolated(project / "_verify-idea-stage" / identity, project)
    if not (anchor / "STATUS.json").is_file():
        raise ValueError("Initialize the round/verification with RR new or VS new first")
    state = json.loads((anchor / "STATUS.json").read_text(encoding="utf-8"))
    if (state.get("round") if mode == "refine" else state.get("slug")) != identity:
        raise ValueError("State does not match the requested round/verification")
    parent = anchor if mode == "refine" else isolated(project / "_verify-pilot" / identity, project)
    cwd = isolated(parent / "aris", project)
    if cwd.is_symlink() or (cwd.exists() and not cwd.is_dir()):
        raise ValueError("Invalid isolation workspace")
    # 已有隔离目录也可能含指向主线的链接，重入前逐项拒绝，避免默认输出穿透隔离边界。
    for directory, folders, files in os.walk(cwd):
        for name in folders + files:
            path = Path(directory) / name
            if path.is_symlink() or path.is_junction():
                raise ValueError(f"Linked child path is not allowed: {path}")
    # Resolve the project selection before creating a local profile, then preserve
    # it inside the child cwd so nested ARIS reviewers use the same route.
    command = [sys.executable, str(repo / "tools/reviewer_route.py"),
               "--project", str(project), "--host", host, "--tier", "deep"]
    if reviewer:
        command += ["--reviewer", reviewer]
    if model:
        command += ["--model", model]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", check=True)
    route = json.loads(result.stdout)
    profile = {"backend": route["backend"]}
    if route.get("model"):
        profile["model"] = route["model"]
    if route.get("effort"):
        profile["effort"] = route["effort"]
    cwd.mkdir(parents=True, exist_ok=True)
    config = isolated(cwd / ".aris", project)
    config.mkdir(exist_ok=True)
    profile_path = isolated(config / "reviewer.json", project)
    profile_path.write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"entry": str(entry), "cwd": str(cwd), "output_root": str(cwd),
            "project_read_only": str(project), "reviewer": route,
            "env": {"ARIS_REPO": str(repo),
                    "GPU_PYTHON": os.environ.get("ARIS_GPU_PYTHON", "").strip() or sys.executable}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--mode", choices=["refine", "verify"], required=True)
    parser.add_argument("--id", required=True)
    parser.add_argument("--skill", required=True)
    parser.add_argument("--repo", default=default_repo())
    parser.add_argument("--reviewer")
    parser.add_argument("--model")
    parser.add_argument("--host", default="codex", choices=["claude-code", "codex", "copilot"])
    args = parser.parse_args()
    try:
        print(json.dumps(prepare(args.project, args.mode, args.id, args.skill, args.repo,
                                 args.reviewer, args.model, args.host), ensure_ascii=False))
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
