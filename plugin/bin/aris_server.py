#!/usr/bin/env python3
"""ARIS Workbench MCP Server for Antigravity (stdio JSON-RPC 2.0)."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import traceback
import urllib.request
from pathlib import Path
from typing import Any

if hasattr(sys.stdin, "reconfigure"):
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", newline="\n", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

SERVER_NAME = "aris-workbench"
SERVER_VERSION = "1.1.0"
DEFAULT_PROTOCOL_VERSION = "2025-03-26"
APP_URI = "ui://aris/workbench.html"

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
APP_HTML_PATH = Path(os.environ.get("ARIS_WORKBENCH_HTML", str(PLUGIN_ROOT / "ui" / "aris_app.html")))
GPU_PYTHON_PATH = os.environ.get("ARIS_GPU_PYTHON", "").strip() or sys.executable

ANTIGRAVITY_FALLBACK_LABELS = [
    "Gemini 4 Argon (High)",
    "Gemini 3.8 Flash (High)",
    "Gemini 4 Neon (High)",
    "Gemini 4 Neon (XHigh)",
    "Gemini 4 Neon (Medium)",
    "Gemini 4 Neon (Low)",
    "Gemini 4 Carbon (High)",
    "Gemini 4 Carbon (Medium)",
    "Gemini 4 Carbon (Low)",
    "Gemini 4 Argon (Medium)",
    "Gemini 4 Argon (Low)",
    "Gemini 4 Hydrogen (High)",
    "Gemini 4 Hydrogen (XHigh)",
    "Gemini 4 Hydrogen (Medium)",
    "Gemini 4 Hydrogen (Low)",
    "Gemini 3.8 Flash (Medium)",
    "Gemini 3.8 Flash (Low)",
    "Claude Opus 5.5 (High)",
    "Claude Opus 5.5 (Medium)",
    "Claude Opus 5.5 (Low)",
    "Claude Sonnet 5.5 (High)",
    "Claude Sonnet 5.5 (Medium)",
    "Claude Sonnet 5.5 (Low)",
    "GPT-OSS 120B (Medium)",
]


def log_err(msg: str) -> None:
    sys.stderr.write(f"[{SERVER_NAME}] {msg}\n")
    sys.stderr.flush()


def _read_json_safe(path: Path) -> Any:
    try:
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        pass
    return None


def _add_model(bucket: list[dict[str, str]], seen: set[str], model_id: str, label: str = "") -> None:
    mid = (model_id or "").strip()
    if not mid or mid in seen:
        return
    seen.add(mid)
    bucket.append({"id": mid, "label": (label or "").strip()})


def _antigravity_label_to_id(label: str) -> str | None:
    clean = (label or "").strip()
    if not clean or clean.lower().startswith("orchestrator"):
        return None
    m = re.match(r"^(.+?)\s*\((Low|Medium|High|XHigh|Max)\)$", clean, re.I)
    if m:
        base = re.sub(r"\s+", "-", m.group(1).strip().lower())
        effort = m.group(2).strip().lower()
        if base.startswith("claude-"):
            base = base.replace(".", "-")
        return f"{base}-{effort}"
    slug = re.sub(r"\s+", "-", clean.lower())
    if slug.startswith("claude-"):
        slug = slug.replace(".", "-")
    return slug


def _discover_codex_models() -> list[dict[str, str]]:
    home = Path.home()
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    _add_model(out, seen, "gpt-6-astra", "GPT-6-Astra（ARIS 默认）")

    for fname in ("models_cache.json", "models_cache.codex_work_desktop.json", "cc-switch-model-catalog.json"):
        data = _read_json_safe(home / ".codex" / fname)
        models = data.get("models") if isinstance(data, dict) else data
        if not isinstance(models, list):
            continue
        for entry in models:
            if not isinstance(entry, dict):
                continue
            slug = str(entry.get("slug") or entry.get("id") or "").strip()
            if not slug or slug.startswith("ccs-codekey/claude-"):
                continue
            disp = str(entry.get("display_name") or entry.get("name") or "").strip()
            _add_model(out, seen, slug, disp)

    for fallback_id, fallback_label in (
        ("gpt-6.2-sol", "GPT-6.2-Sol"),
        ("gpt-6.2-astra", "GPT-6.2-Astra"),
        ("gpt-6.1-terra", "GPT-6.1 Terra"),
        ("gpt-6.1-sol", "GPT-6.1-Sol"),
        ("gpt-6-sol", "GPT-6-Sol"),
        ("gpt-5.6-sol", "GPT-5.6-Sol"),
        ("gpt-5.5", "GPT-5.5"),
    ):
        _add_model(out, seen, fallback_id, fallback_label)
    return out


def _discover_claude_models() -> list[dict[str, str]]:
    home = Path.home()
    out: list[dict[str, str]] = []
    seen: set[str] = set()

    for mid, label in (
        ("claude-opus-5-5", "Claude Opus 5.5（默认）"),
        ("claude-sonnet-5-5", "Claude Sonnet 5.5"),
        ("claude-fable-5-2", "Claude Fable 5.2"),
        ("claude-haiku-5-5", "Claude Haiku 5.5"),
    ):
        _add_model(out, seen, mid, label)

    settings = _read_json_safe(home / ".claude" / "settings.json")
    if isinstance(settings, dict):
        env = settings.get("env") or {}
        if isinstance(env, dict):
            for key in (
                "ANTHROPIC_MODEL",
                "ANTHROPIC_DEFAULT_OPUS_MODEL",
                "ANTHROPIC_DEFAULT_SONNET_MODEL",
                "ANTHROPIC_DEFAULT_FABLE_MODEL",
                "ANTHROPIC_DEFAULT_HAIKU_MODEL",
                "CLAUDE_CODE_SUBAGENT_MODEL",
            ):
                val = str(env.get(key) or "").strip()
                if val:
                    _add_model(out, seen, val, val)
        ms = settings.get("modelSettings") or {}
        if isinstance(ms, dict):
            for k in ms:
                _add_model(out, seen, str(k), f"{k}（settings）")

    routing = _read_json_safe(home / ".codex" / "workbench" / "claude-review" / "routing.json")
    if isinstance(routing, dict):
        for role, tag in (("primary", "primary 路由"), ("fallback", "fallback 路由")):
            val = str(routing.get(role) or "").strip()
            if val:
                _add_model(out, seen, val, f"{val}（{tag}）")
        for val in routing.get("model_fallbacks") or []:
            if isinstance(val, str) and val.strip():
                _add_model(out, seen, val.strip(), f"{val.strip()}（备选路由）")

    compat = _read_json_safe(home / ".codex" / "workbench" / "claude-review" / "model-compat.json")
    if isinstance(compat, dict):
        overrides = compat.get("modelOverrides") or {}
        if isinstance(overrides, dict):
            for k, v in overrides.items():
                if isinstance(v, str) and v.strip():
                    _add_model(out, seen, v.strip(), f"{k}（兼容映射）")

    ccs = _read_json_safe(home / ".codex" / "cc-switch-model-catalog.json")
    if isinstance(ccs, dict) and isinstance(ccs.get("models"), list):
        for entry in ccs["models"]:
            if not isinstance(entry, dict):
                continue
            slug = str(entry.get("slug") or entry.get("id") or "").strip()
            if slug.startswith("ccs-codekey/claude-") or slug.startswith("ccs-deepseek/"):
                _add_model(out, seen, slug, str(entry.get("display_name") or entry.get("name") or ""))

    for alias in ("opus", "sonnet", "haiku"):
        _add_model(out, seen, alias, f"{alias}（CLI 别名）")
    return out


def _discover_antigravity_models() -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    seen: set[str] = set()

    _add_model(out, seen, "gemini-4-argon-high", "Gemini 4 Argon (High) · ARIS 默认")
    _add_model(out, seen, "gemini-3.8-flash-high", "Gemini 3.8 Flash (High) · Bridge 默认")

    # 1. Try live Antigravity Language Server GetUserStatus
    addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
    csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    if addr and csrf:
        try:
            req = urllib.request.Request(
                f"http://{addr}/exa.language_server_pb.LanguageServerService/GetUserStatus",
                data=b"{}",
                headers={"Content-Type": "application/json", "x-codeium-csrf-token": csrf},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=2.5) as resp:
                us = json.loads(resp.read().decode("utf-8", errors="replace"))
            configs = ((us.get("userStatus") or {}).get("cascadeModelConfigData") or {}).get("clientModelConfigs") or []
            for cfg in configs:
                if not isinstance(cfg, dict):
                    continue
                label = str(cfg.get("label") or "").strip()
                mid = _antigravity_label_to_id(label)
                if mid:
                    _add_model(out, seen, mid, label)
        except Exception:
            pass

    # 2. Try `agy models` if agy CLI is installed
    agy_bin = os.environ.get("AGY_BIN") or shutil.which("agy") or shutil.which("agy.exe")
    if agy_bin:
        try:
            res = subprocess.run(
                [agy_bin, "models"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=4,
            )
            if res.returncode == 0:
                for line in res.stdout.splitlines():
                    clean = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", line).strip()
                    if not clean or re.match(r"^(model|models|available)", clean, re.I):
                        continue
                    m = re.match(r"^(\S+)(?:\s{2,}|\t+)(.+)$", clean)
                    if m:
                        _add_model(out, seen, m.group(1), m.group(2).strip())
                    elif re.match(r"^[A-Za-z0-9._:/-]+$", clean):
                        _add_model(out, seen, clean, clean)
        except Exception:
            pass

    # 3. Fallback known Antigravity catalog labels
    for label in ANTIGRAVITY_FALLBACK_LABELS:
        mid = _antigravity_label_to_id(label)
        if mid:
            _add_model(out, seen, mid, label)

    return out


def _discover_grok_models() -> list[dict[str, str]]:
    home = Path.home()
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    _add_model(out, seen, "grok-4.7", "Grok 4.7（默认）")

    cache = _read_json_safe(home / ".grok" / "models_cache.json")
    if isinstance(cache, dict) and isinstance(cache.get("models"), dict):
        for mid, payload in cache["models"].items():
            info = payload.get("info") if isinstance(payload, dict) else {}
            name = str((info or {}).get("name") or "").strip()
            _add_model(out, seen, str(mid), name)

    cfg_path = home / ".grok" / "config.toml"
    if cfg_path.is_file():
        try:
            txt = cfg_path.read_text(encoding="utf-8", errors="replace")
            for m in re.finditer(r'^\[model\."([^"]+)"\]', txt, re.M):
                _add_model(out, seen, m.group(1), m.group(1))
        except Exception:
            pass

    for fallback_id, fallback_label in (
        ("grok-4.7-build", "Grok 4.7 Build"),
        ("grok-4.6", "Grok 4.6"),
        ("grok-4.5", "Grok 4.5"),
    ):
        _add_model(out, seen, fallback_id, fallback_label)
    return out


def discover_reviewer_models() -> dict[str, list[dict[str, str]]]:
    return {
        "codex": _discover_codex_models(),
        "claude-code": _discover_claude_models(),
        "antigravity": _discover_antigravity_models(),
        "grok": _discover_grok_models(),
    }


def resolve_aris_repo() -> Path:
    candidates = [
        Path.home() / ".agents" / "skills" / "aris",
        Path.home() / ".claude" / "skills" / "aris",
    ]
    env_repo = os.environ.get("ARIS_REPO", "").strip()
    if env_repo:
        candidates.insert(0, Path(env_repo))
    for cand in candidates:
        if (cand / "CATALOG.md").is_file() and (cand / "skills").is_dir():
            return cand
    return candidates[0]


def resolve_local_skill_entry(skill_name: str) -> str:
    for base in (
        Path.home() / ".agents" / "skills",
        Path.home() / ".claude" / "skills",
    ):
        entry = base / skill_name / "SKILL.md"
        if entry.is_file():
            return entry.as_posix()
    return (Path.home() / ".agents" / "skills" / skill_name / "SKILL.md").as_posix()


def load_catalog() -> dict[str, Any]:
    aris_repo = resolve_aris_repo()
    catalog_path = aris_repo / "CATALOG.md"
    catalog: list[dict[str, str]] = []
    stage = "其他"

    if catalog_path.is_file():
        for line in catalog_path.read_text(encoding="utf-8", errors="replace").splitlines():
            group = re.match(r"^### (.+?) \(`[\w-]+`\)", line)
            if group:
                stage = group.group(1)
                continue
            row = re.match(r"^\| \[`([\w-]+)`\]\(skills/[^)]+\) \| ([^|]+)", line)
            if row:
                catalog.append(
                    {
                        "name": row.group(1),
                        "description": row.group(2).strip(),
                        "stage": stage,
                    }
                )

    for name, description in (
        ("human-in-loop-refine", "融入用户意见和参考论文，验证改动后交接主线"),
        ("verify-manager", "隔离验证想法，完成基线对照、结论与转正交接"),
    ):
        catalog.append(
            {
                "name": name,
                "description": description,
                "stage": "本地扩展",
                "entry": resolve_local_skill_entry(name),
            }
        )

    return {
        "catalog": catalog,
        "aris_root": (aris_repo / "skills" / "skills-codex").as_posix(),
        "aris_skills_root": (aris_repo / "skills").as_posix(),
        "aris_repo_path": aris_repo.as_posix(),
        "gpu_python_path": GPU_PYTHON_PATH,
        "plugin_bin": (PLUGIN_ROOT / "bin").as_posix(),
        "reviewer_models": discover_reviewer_models(),
    }


def get_tool_definitions() -> list[dict[str, Any]]:
    return [
        {
            "name": "aris_workbench_panel",
            "title": "ARIS",
            "description": (
                "打开 ARIS 科研工作流交互式工作台面板（支持 W1–W7 主线工作流、审计链、研究记忆、"
                "人在环路修订、隔离想法验证及全部 89 个技能的参数配置、审稿路由关联模型选择与命令组装复制）。"
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "skill": {
                        "type": "string",
                        "description": "可选：初始选中的 ARIS 技能名称（如 idea-discovery、paper-writing）",
                    },
                    "task": {
                        "type": "string",
                        "description": "可选：初始填入的研究方向、论文路径或实验结果目录",
                    },
                },
            },
            "_meta": {
                "ui": {"resourceUri": APP_URI},
                "com.google.antigravity/ui": {
                    "entrypoints": [
                        {"type": "aux_pane", "title": "ARIS"},
                        {"type": "global", "title": "ARIS"},
                    ]
                },
            },
        },
        {
            "name": "app_aris_catalog",
            "description": "App-only internal tool returning the ARIS workflow catalog, reviewer model lists, and environment paths.",
            "inputSchema": {
                "type": "object",
                "properties": {},
            },
            "_meta": {
                "ui": {
                    "visibility": ["app"],
                }
            },
        },
    ]


def handle_tool_call_result(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name not in ("aris_workbench_panel", "app_aris_catalog"):
        return {
            "content": [{"type": "text", "text": f"Unknown tool: {name}"}],
            "isError": True,
        }

    data = load_catalog()
    initial_skill = str(args.get("skill") or "").strip()
    initial_task = str(args.get("task") or "").strip()
    if initial_skill:
        data["initial_skill"] = initial_skill
    if initial_task:
        data["initial_task"] = initial_task

    summary = (
        f"ARIS 科研工作流工作台已就绪：共 {len(data['catalog'])} 个技能"
        f"（ARIS_REPO={data['aris_repo_path']}）。"
    )
    return {
        "content": [{"type": "text", "text": summary}],
        "structuredContent": data,
        "isError": False,
    }


def write_jsonrpc(payload: dict[str, Any]) -> None:
    line = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


def main() -> int:
    while True:
        raw_line = sys.stdin.readline()
        if not raw_line:
            break
        raw_line = raw_line.strip()
        if not raw_line:
            continue

        req_id: Any = None
        try:
            msg = json.loads(raw_line)
        except Exception as exc:
            write_jsonrpc(
                {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"Parse error: {exc}"},
                }
            )
            continue

        if not isinstance(msg, dict):
            continue

        req_id = msg.get("id")
        method = msg.get("method")
        params = msg.get("params") or {}

        if req_id is None:
            continue

        try:
            if method == "initialize":
                proto = params.get("protocolVersion") or DEFAULT_PROTOCOL_VERSION
                write_jsonrpc(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "protocolVersion": proto,
                            "capabilities": {
                                "tools": {"listChanged": False},
                                "resources": {"subscribe": False, "listChanged": False},
                            },
                            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                        },
                    }
                )
            elif method == "ping":
                write_jsonrpc({"jsonrpc": "2.0", "id": req_id, "result": {}})
            elif method == "resources/list":
                res_list = []
                if APP_HTML_PATH.is_file():
                    res_list.append(
                        {
                            "uri": APP_URI,
                            "name": "ARIS · 科研工作流",
                            "description": "ARIS 科研工作流命令组装与复制工作台",
                            "mimeType": "text/html;profile=mcp-app",
                            "_meta": {"ui": {"prefersBorder": False}},
                        }
                    )
                write_jsonrpc({"jsonrpc": "2.0", "id": req_id, "result": {"resources": res_list}})
            elif method == "resources/read":
                req_uri = str(params.get("uri") or "").strip()
                if req_uri != APP_URI:
                    write_jsonrpc(
                        {
                            "jsonrpc": "2.0",
                            "id": req_id,
                            "error": {"code": -32602, "message": f"Unknown resource URI: {req_uri}"},
                        }
                    )
                elif not APP_HTML_PATH.is_file():
                    write_jsonrpc(
                        {
                            "jsonrpc": "2.0",
                            "id": req_id,
                            "error": {"code": -32603, "message": f"UI HTML not built: {APP_HTML_PATH}"},
                        }
                    )
                else:
                    html_text = APP_HTML_PATH.read_text(encoding="utf-8", errors="replace")
                    write_jsonrpc(
                        {
                            "jsonrpc": "2.0",
                            "id": req_id,
                            "result": {
                                "contents": [
                                    {
                                        "uri": APP_URI,
                                        "mimeType": "text/html;profile=mcp-app",
                                        "text": html_text,
                                        "_meta": {"ui": {"prefersBorder": False}},
                                    }
                                ]
                            },
                        }
                    )
            elif method == "tools/list":
                write_jsonrpc(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {"tools": get_tool_definitions()},
                    }
                )
            elif method == "tools/call":
                tname = str(params.get("name") or "")
                targs = params.get("arguments") or {}
                if not isinstance(targs, dict):
                    targs = {}
                try:
                    tool_res = handle_tool_call_result(tname, targs)
                    write_jsonrpc({"jsonrpc": "2.0", "id": req_id, "result": tool_res})
                except Exception as exc:
                    log_err(f"Tool '{tname}' failed: {exc}\n{traceback.format_exc()}")
                    write_jsonrpc(
                        {
                            "jsonrpc": "2.0",
                            "id": req_id,
                            "result": {
                                "content": [{"type": "text", "text": f"Error in {tname}: {exc}"}],
                                "isError": True,
                            },
                        }
                    )
            else:
                write_jsonrpc(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "error": {"code": -32601, "message": f"Method not found: {method}"},
                    }
                )
        except Exception as exc:
            log_err(f"Request '{method}' error: {exc}\n{traceback.format_exc()}")
            write_jsonrpc(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32603, "message": str(exc)},
                }
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
