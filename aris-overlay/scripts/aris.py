#!/usr/bin/env python3
"""ARIS 入口路由助手（仅用标准库）。

这个脚本服务于 ``~/.claude/skills/aris/SKILL.md`` 这个入口技能。它不执行
研究流程本身，只负责三件事：定位子技能、生成目录、检查运行环境。

常用命令::

    python scripts/aris.py list [--group lit-search] [--json]
    python scripts/aris.py show paper-writing
    python scripts/aris.py resolve "写论文"
    python scripts/aris.py env
    python scripts/aris.py doctor
    python scripts/aris.py catalog [--write]
    python scripts/aris.py alias paper-writing research-lit
    python scripts/aris.py update

约定：所有路径都相对于本文件所在目录的父目录（ARIS_HOME）。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent
SKILLS_DIR = HOME / "skills"
CATALOG_TSV = HOME / "tools" / "skill-groups.tsv"
ALIAS_TAG = "<!-- aris-alias -->"

NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")

# 中文口语到规范技能的固定映射。语义路由仍由入口模型完成，这里只消解
# 高频、容易混淆的意图（例如“写论文”应走 pipeline 而不是单节写作）。
INTENTS: dict[str, str] = {
    "全流程": "research-pipeline",
    "端到端": "research-pipeline",
    "从找idea到投稿": "research-pipeline",
    "文献综述": "research-lit",
    "相关工作": "research-lit",
    "写论文": "paper-writing",
    "论文写作": "paper-writing",
    "从报告到pdf": "paper-writing",
    "找idea": "idea-discovery",
    "找想法": "idea-discovery",
    "选题": "idea-discovery",
    "查新": "novelty-check",
    "回复审稿意见": "rebuttal",
    "审稿意见": "rebuttal",
    "重投": "resubmit-pipeline",
    "被拒": "resubmit-pipeline",
    "实验计划": "experiment-plan",
    "跑实验": "experiment-bridge",
    "实验执行": "experiment-bridge",
    "分析结果": "analyze-results",
    "自动评审": "auto-review-loop",
    "自动review": "auto-review-loop",
    "对抗评审": "kill-argument",
    "海报": "paper-poster-html",
    "幻灯片": "paper-slides",
    "幻灯": "paper-slides",
    "演讲": "paper-talk",
    "专利": "patent-pipeline",
    "基金": "grant-proposal",
    "证明": "proof-writer",
    "公式推导": "formula-derivation",
    "研究知识库": "research-wiki",
}


# ---------------------------------------------------------------- frontmatter

def read_frontmatter(path: Path) -> tuple[dict[str, str], str]:
    """读取 SKILL.md 的 YAML frontmatter（只支持本仓库用到的扁平语法）。"""
    text = path.read_text(encoding="utf-8", errors="replace")
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text
    block = text[3:end]
    data: dict[str, str] = {}
    key = ""
    for raw in block.splitlines():
        if not raw.strip():
            continue
        if raw[:1].isspace() and key:
            data[key] = (data.get(key, "") + " " + raw.strip()).strip()
            continue
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", raw)
        if not m:
            continue
        key, value = m.group(1), m.group(2).strip()
        if value in {">", "|", ">-", "|-"}:
            value = ""
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        data[key] = value
    return data, text


def iter_skills() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for skill_file in sorted(SKILLS_DIR.glob("*/SKILL.md")):
        meta, _ = read_frontmatter(skill_file)
        name = meta.get("name") or skill_file.parent.name
        rows.append(
            {
                "name": name,
                "dir": skill_file.parent.name,
                "description": " ".join(meta.get("description", "").split()),
                "argument_hint": meta.get("argument-hint", ""),
                "path": str(skill_file),
            }
        )
    return rows


def read_catalog() -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    """解析 skill-groups.tsv，返回 (groups, skills)。"""
    groups: dict[str, dict[str, str]] = {}
    skills: dict[str, dict[str, str]] = {}
    if not CATALOG_TSV.exists():
        return groups, skills
    for line in CATALOG_TSV.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if parts[0] == "group" and len(parts) >= 4:
            groups[parts[1]] = {"id": parts[1], "name": parts[2], "desc": parts[3]}
        elif parts[0] == "skill" and len(parts) >= 5:
            skills[parts[1]] = {
                "group": parts[2],
                "requires": "" if parts[3] in {"-", ""} else parts[3],
                "short": parts[4],
            }
    return groups, skills


def merged_rows() -> tuple[list[dict[str, str]], dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    groups, catalog = read_catalog()
    rows = []
    for row in iter_skills():
        extra = catalog.get(row["dir"], catalog.get(row["name"], {}))
        row = dict(row)
        row["group"] = extra.get("group", "other")
        row["requires"] = extra.get("requires", "")
        row["short"] = extra.get("short", "")
        rows.append(row)
    return rows, groups, catalog


# ------------------------------------------------------------------- commands

def cmd_list(args: argparse.Namespace) -> int:
    rows, groups, _ = merged_rows()
    if args.group:
        wanted = {g.strip() for g in args.group.split(",")}
        rows = [r for r in rows if r["group"] in wanted]
    # 按目录中的分组顺序排列，组内按技能名，避免同名分组表头反复出现。
    order = {gid: i for i, gid in enumerate(groups)}
    rows.sort(key=lambda r: (order.get(r["group"], len(order)), r["name"]))
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    current = ""
    for row in rows:
        if row["group"] != current:
            current = row["group"]
            g = groups.get(current, {"name": current, "desc": ""})
            print(f"\n[{current}] {g['name']} — {g['desc']}")
        print(f"  {row['name']:<30} {row['short'] or row['description'][:60]}")
    print(f"\n共 {len(rows)} 个技能。入口：/aris <skill> <args>")
    return 0


def find_skill(name: str) -> dict[str, str] | None:
    name = name.strip().lstrip("/")
    rows, _, _ = merged_rows()
    for row in rows:
        if row["name"] == name or row["dir"] == name:
            return row
    lowered = name.lower()
    for row in rows:
        if row["name"].lower() == lowered or row["dir"].lower() == lowered:
            return row
    return None


def cmd_show(args: argparse.Namespace) -> int:
    row = find_skill(args.skill)
    if not row:
        print(f"未找到技能：{args.skill}", file=sys.stderr)
        return 2
    print(f"name:        {row['name']}")
    print(f"group:       {row['group']}")
    print(f"requires:    {row['requires'] or '-'}")
    print(f"argument:    {row['argument_hint'] or '-'}")
    print(f"file:        {row['path']}")
    print(f"description: {row['description']}")
    return 0


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    cjk = re.findall(r"[一-鿿]{2,}", text)
    grams: set[str] = set(words)
    for chunk in cjk:
        grams.add(chunk)
        for i in range(len(chunk) - 1):
            grams.add(chunk[i : i + 2])
    return grams


def intent_target(query: str) -> str | None:
    """把口语意图映射到规范技能；取命中短语最长的一条。"""
    q = query.lower().replace(" ", "")
    hits = [(phrase, skill) for phrase, skill in INTENTS.items() if phrase in q]
    if not hits:
        return None
    return max(hits, key=lambda item: len(item[0]))[1]


def cmd_resolve(args: argparse.Namespace) -> int:
    query = args.query.strip()
    ql = query.lower().lstrip("/")
    q_tokens = _tokens(query)
    rows, _, _ = merged_rows()
    pinned = intent_target(query)
    scored: list[tuple[float, dict[str, str]]] = []
    for row in rows:
        name = row["name"].lower()
        hay = f"{row['name']} {row['short']} {row['description']}".lower()
        score = 0.0
        if pinned and row["name"] == pinned:
            score += 200
        if name == ql:
            score += 100
        elif name.startswith(ql):
            score += 60
        elif ql in name:
            score += 40
        if ql in hay:
            score += 15
        overlap = q_tokens & _tokens(hay)
        score += min(len(overlap), 12) * 2
        if score:
            scored.append((score, row))
    scored.sort(key=lambda item: (-item[0], item[1]["name"]))
    if not scored:
        print("没有匹配项。先读 CATALOG.md 或运行 list 查看全部分组。", file=sys.stderr)
        return 1
    for score, row in scored[: args.limit]:
        print(f"{score:6.1f}  {row['name']:<28} {row['short'] or row['description'][:70]}")
        print(f"        {row['path']}")
    return 0


def cmd_env(_: argparse.Namespace) -> int:
    home = HOME.as_posix()
    print(f"export ARIS_HOME='{home}'")
    print('export ARIS_REPO="$ARIS_HOME"')
    print('export PATH="$ARIS_HOME/bin:$PATH"')
    return 0


def _which(cmd: str) -> str | None:
    from shutil import which

    return which(cmd)


def _probe(cmd: list[str], timeout: int = 10, env: dict[str, str] | None = None) -> str | None:
    from shutil import which

    run_cmd = list(cmd)
    search_path = (env or os.environ).get("PATH")
    resolved = which(run_cmd[0], path=search_path)
    if resolved:
        run_cmd[0] = resolved
    try:
        out = subprocess.run(
            run_cmd, capture_output=True, text=True, timeout=timeout, errors="replace", env=env
        )
    except Exception:
        return None
    if out.returncode != 0:
        return None
    return (out.stdout or out.stderr).strip().splitlines()[0] if (out.stdout or out.stderr).strip() else ""


def cmd_doctor(_: argparse.Namespace) -> int:
    """检查依赖；只报告，不修改环境。"""
    problems = 0
    warnings = 0

    def line(status: str, label: str, detail: str = "") -> None:
        nonlocal problems, warnings
        if status == "FAIL":
            problems += 1
        elif status == "WARN":
            warnings += 1
        print(f"[{status}] {label}{(' — ' + detail) if detail else ''}")

    line("OK" if SKILLS_DIR.is_dir() else "FAIL", "ARIS 技能目录", str(SKILLS_DIR))
    rows, groups, _ = merged_rows()
    line("OK" if rows else "FAIL", "子技能数量", f"{len(rows)} 个 / {len(groups)} 组")

    py = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    line("OK", "当前 Python", f"{py} ({sys.executable})")

    shim = HOME / "bin" / "python3"
    line("OK" if shim.exists() else "WARN", "python3 兼容层", str(shim))
    probe_env = dict(os.environ)
    probe_env["PATH"] = f"{HOME / 'bin'}{os.pathsep}{probe_env.get('PATH', '')}"
    real_py3 = _probe(["python3", "-c", "import sys;print(sys.version.split()[0])"], env=probe_env)
    if real_py3:
        line("OK", "PATH 中的 python3", real_py3)
    else:
        line(
            "WARN",
            "PATH 中的 python3",
            "不可用（Windows 应用商店别名）。运行任何 ARIS 脚本前先 "
            'export PATH="$ARIS_HOME/bin:$PATH"',
        )

    for tool, required in (("git", True), ("bash", True), ("codex", False), ("latexmk", False), ("pdfinfo", False), ("ssh", False)):
        found = _which(tool)
        if found:
            line("OK", tool, found)
        else:
            line("FAIL" if required else "WARN", tool, "未找到（该能力相关技能会受限）")

    pointer = Path.home() / ".aris" / "repo"
    if pointer.exists():
        target = pointer.read_text(encoding="utf-8", errors="replace").strip()
        ok = bool(target) and Path(target).exists()
        line("OK" if ok else "WARN", "~/.aris/repo", target or "(空)")
        if ok and Path(target).resolve() != HOME.resolve():
            line("WARN", "helper 解析目标", f"指向 {target}，不是当前安装 {HOME}")
    else:
        line("WARN", "~/.aris/repo", "缺失；建议运行 python scripts/aris.py pointer")

    codex = _probe(["codex", "--version"])
    if codex:
        line("OK", "codex CLI", codex)
    # MCP 注册是跨模型评审的可选项；缺失或指向已移除的子命令时按
    # REVIEW_UNAVAILABLE 降级，并在报告里说明。
    codex_cfg: dict | None = None
    claude_json = Path.home() / ".claude.json"
    if claude_json.exists():
        try:
            data = json.loads(claude_json.read_text(encoding="utf-8", errors="replace"))
            codex_cfg = (data.get("mcpServers") or {}).get("codex")
            if not codex_cfg:
                for proj in (data.get("projects") or {}).values():
                    if isinstance(proj, dict) and (proj.get("mcpServers") or {}).get("codex"):
                        codex_cfg = proj["mcpServers"]["codex"]
                        break
        except Exception:
            pass
    if not codex_cfg:
        line("WARN", "codex MCP", "未注册，评审槽将降级为会话内评审")
    else:
        args = [str(a) for a in (codex_cfg.get("args") or [])]
        joined = " ".join(args)
        if "codex-exec" in joined:
            bridge = Path(args[-1]) if args else None
            ok = bridge is not None and bridge.exists()
            line("OK" if ok else "FAIL", "codex MCP", f"{codex_cfg.get('command', '')} {joined}")
            if not ok:
                line("FAIL", "codex MCP 桥接文件", f"不存在：{bridge}")
        elif "mcp-server" in args:
            line(
                "WARN",
                "codex MCP",
                "仍指向已移除的 `codex mcp-server`；改为 "
                f"{sys.executable} {HOME.as_posix()}/mcp-servers/codex-exec/server.py",
            )
        else:
            line("OK", "codex MCP", f"{codex_cfg.get('command', '')} {joined}")

    print(f"\n结果：{problems} 个失败，{warnings} 个警告。")
    return 0 if problems == 0 else 1


def build_catalog() -> str:
    rows, groups, catalog = merged_rows()
    by_group: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        by_group.setdefault(row["group"], []).append(row)
    order = list(groups) + [g for g in by_group if g not in groups]
    commit = _probe(["git", "-C", str(HOME), "rev-parse", "--short", "HEAD"]) or "unknown"
    lines = [
        "# ARIS 技能目录",
        "",
        f"- 安装位置：`{HOME.as_posix()}`",
        f"- 上游：https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep",
        f"- 提交：`{commit}`",
        "- 本文件由 `python scripts/aris.py catalog --write` 生成，勿手工编辑。",
        "",
        "## 使用方法",
        "",
        "```text",
        "/aris <skill> <参数>        # 直接指定子技能",
        "/aris <自然语言任务>         # 由入口按本目录路由",
        "/aris list | show <skill> | resolve <query> | doctor",
        "```",
        "",
        "## 分组总览",
        "",
        "| 组 | 用途 | 技能数 |",
        "|---|---|---|",
    ]
    for gid in order:
        if gid not in by_group:
            continue
        g = groups.get(gid, {"name": gid, "desc": ""})
        lines.append(f"| `{gid}` | {g['name']} — {g['desc']} | {len(by_group[gid])} |")
    lines += ["", "## 技能明细", ""]
    for gid in order:
        if gid not in by_group:
            continue
        g = groups.get(gid, {"name": gid, "desc": ""})
        lines += [f"### {g['name']} (`{gid}`)", "", f"{g['desc']}", "",
                  "| 技能 | 作用 | 依赖 | 参数 |", "|---|---|---|---|"]
        for row in sorted(by_group[gid], key=lambda r: r["name"]):
            short = row["short"] or row["description"][:80]
            short = short.replace("|", "\\|")
            req = row["requires"].replace(",", ", ") or "-"
            hint = (row["argument_hint"] or "-").replace("|", "\\|")
            lines.append(
                f"| [`{row['name']}`](skills/{row['dir']}/SKILL.md) | {short} | {req} | {hint} |"
            )
        lines.append("")
    return "\n".join(lines) + "\n"


def cmd_catalog(args: argparse.Namespace) -> int:
    content = build_catalog()
    if args.write:
        target = HOME / "CATALOG.md"
        target.write_text(content, encoding="utf-8")
        print(f"已写入 {target}")
    else:
        print(content)
    return 0


def cmd_pointer(_: argparse.Namespace) -> int:
    """把 ~/.aris/repo 指向当前安装，旧值备份一次。"""
    aris_dir = Path.home() / ".aris"
    aris_dir.mkdir(parents=True, exist_ok=True)
    pointer = aris_dir / "repo"
    if pointer.exists():
        old = pointer.read_text(encoding="utf-8", errors="replace").strip()
        if old and Path(old).exists() and Path(old).resolve() == HOME.resolve():
            print(f"已指向当前安装：{old}")
            return 0
        backup = aris_dir / "repo.bak"
        n = 1
        while backup.exists():
            backup = aris_dir / f"repo.bak.{n}"
            n += 1
        pointer.replace(backup)
        print(f"旧指针已备份：{backup}")
    pointer.write_text(HOME.as_posix() + "\n", encoding="utf-8")
    print(f"已写入 {pointer} -> {HOME.as_posix()}")
    return 0


def _alias_body(skill: str) -> str:
    return f"""{ALIAS_TAG}
# {skill}

这是 ARIS 子技能 `{skill}` 的薄别名，真正的流程在入口技能里。

## 执行

1. 读取 `{HOME.as_posix()}/SKILL.md`，按其中「执行协议」工作。
2. 读取 `{HOME.as_posix()}/skills/{skill}/SKILL.md` 全文并执行；参数作为
   `$ARGUMENTS`，相对链接以 `{HOME.as_posix()}/skills/{skill}/` 为基准。
3. 每次 Bash 调用前先执行：
   `export ARIS_HOME='{HOME.as_posix()}'; export ARIS_REPO="$ARIS_HOME"; export PATH="$ARIS_HOME/bin:$PATH"`
"""


def cmd_alias(args: argparse.Namespace) -> int:
    created = 0
    for name in args.skills:
        row = find_skill(name)
        if not row:
            print(f"跳过：未找到 {name}", file=sys.stderr)
            continue
        target = HOME.parent / row["name"] / "SKILL.md"
        if target.exists():
            text = target.read_text(encoding="utf-8", errors="replace")
            if ALIAS_TAG not in text:
                print(f"跳过：{target} 已存在且不是 ARIS 别名", file=sys.stderr)
                continue
        target.parent.mkdir(parents=True, exist_ok=True)
        desc = row["description"][:900].replace('"', "'")
        hint = row["argument_hint"] or "[args]"
        target.write_text(
            "---\n"
            f"name: {row['name']}\n"
            f'description: "{desc}"\n'
            f'argument-hint: "{hint}"\n'
            "---\n\n"
            + _alias_body(row["dir"]),
            encoding="utf-8",
        )
        created += 1
        print(f"已创建别名：{target}")
    return 0 if created or not args.skills else 1


def cmd_unalias(args: argparse.Namespace) -> int:
    for name in args.skills:
        row = find_skill(name)
        target = HOME.parent / (row["name"] if row else name) / "SKILL.md"
        if not target.exists():
            print(f"不存在：{target}", file=sys.stderr)
            continue
        text = target.read_text(encoding="utf-8", errors="replace")
        if ALIAS_TAG not in text:
            print(f"拒绝删除非 ARIS 别名：{target}", file=sys.stderr)
            continue
        target.unlink()
        try:
            target.parent.rmdir()
        except OSError:
            pass
        print(f"已删除别名：{target}")
    return 0


def cmd_update(args: argparse.Namespace) -> int:
    """拉取上游更新并重建目录。"""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    pull = subprocess.run(
        ["git", "-C", str(HOME), "pull", "--ff-only"], capture_output=True, text=True, errors="replace", env=env
    )
    print((pull.stdout or "").strip())
    if pull.returncode != 0:
        print((pull.stderr or "").strip(), file=sys.stderr)
        print("提示：本地对 SKILL.md/CATALOG.md 的改动会阻止 fast-forward；"
              "这些文件是新增文件，通常不会冲突。", file=sys.stderr)
        return pull.returncode
    if not args.no_catalog:
        target = HOME / "CATALOG.md"
        target.write_text(build_catalog(), encoding="utf-8")
        print(f"已重建 {target}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ARIS 入口路由助手")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("list", help="按分组列出技能")
    p.add_argument("--group", help="逗号分隔的分组 id")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("show", help="显示单个技能的元数据与文件路径")
    p.add_argument("skill")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("resolve", help="按名称或描述打分匹配技能")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=5)
    p.set_defaults(func=cmd_resolve)

    p = sub.add_parser("env", help="输出 shell 环境变量")
    p.set_defaults(func=cmd_env)

    p = sub.add_parser("doctor", help="检查运行环境")
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("catalog", help="生成技能目录")
    p.add_argument("--write", action="store_true", help="写入 CATALOG.md")
    p.set_defaults(func=cmd_catalog)

    p = sub.add_parser("pointer", help="把 ~/.aris/repo 指向当前安装")
    p.set_defaults(func=cmd_pointer)

    p = sub.add_parser("alias", help="为子技能创建顶层别名")
    p.add_argument("skills", nargs="+")
    p.set_defaults(func=cmd_alias)

    p = sub.add_parser("unalias", help="删除 ARIS 创建的别名")
    p.add_argument("skills", nargs="+")
    p.set_defaults(func=cmd_unalias)

    p = sub.add_parser("update", help="git pull 并重建目录")
    p.add_argument("--no-catalog", action="store_true")
    p.set_defaults(func=cmd_update)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
