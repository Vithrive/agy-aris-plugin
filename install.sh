#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AGENTS_SKILLS="${HOME}/.agents/skills"
AGENTS_ARIS="${AGENTS_SKILLS}/aris"
GEMINI_SKILLS="${HOME}/.gemini/config/skills"
CLAUDE_SKILLS="${HOME}/.claude/skills"
PLUGIN_ROOT="${HOME}/.gemini/config/plugins/aris"
UPSTREAM_URL="https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep.git"

GPU_PYTHON=""
SKIP_UPSTREAM_PULL=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --gpu-python) GPU_PYTHON="$2"; shift 2 ;;
    --skip-upstream-pull) SKIP_UPSTREAM_PULL=1; shift ;;
    *) echo "Unknown argument: $1" >&2; exit 1 ;;
  esac
done

PYTHON_EXE=""
for cand in python3 python; do
  if command -v "$cand" >/dev/null 2>&1; then
    if "$cand" -c "import sys; assert sys.version_info >= (3, 10)" >/dev/null 2>&1; then
      PYTHON_EXE="$("$cand" -c "import sys; print(sys.executable)")"
      break
    fi
  fi
done
if [[ -z "$PYTHON_EXE" ]]; then
  echo "ERROR: Python 3.10+ is required." >&2
  exit 1
fi
[[ -z "$GPU_PYTHON" ]] && GPU_PYTHON="$PYTHON_EXE"

echo "=== 1/6 Installing / updating upstream ARIS ==="
mkdir -p "$AGENTS_SKILLS" "$GEMINI_SKILLS" "$PLUGIN_ROOT"
if [[ "$SKIP_UPSTREAM_PULL" -eq 0 ]]; then
  if [[ ! -d "$AGENTS_ARIS/.git" ]]; then
    if [[ ! -d "$AGENTS_ARIS/skills" ]]; then
      git clone --depth 1 "$UPSTREAM_URL" "$AGENTS_ARIS"
    fi
  else
    [[ -d "$AGENTS_ARIS/.claude-plugin" ]] && git -C "$AGENTS_ARIS" checkout -- .claude-plugin >/dev/null 2>&1 || true
    git -C "$AGENTS_ARIS" fetch origin main
    git -C "$AGENTS_ARIS" merge --ff-only origin/main
  fi
fi

if [[ -d "$AGENTS_ARIS/.claude-plugin" ]]; then
  mkdir -p "$AGENTS_ARIS/.claude-plugin.disabled"
  mv "$AGENTS_ARIS/.claude-plugin/"* "$AGENTS_ARIS/.claude-plugin.disabled/" 2>/dev/null || true
  rmdir "$AGENTS_ARIS/.claude-plugin" 2>/dev/null || true
fi

echo "=== 2/6 Applying overlay ==="
cp "$REPO_ROOT/aris-overlay/SKILL.md" "$AGENTS_ARIS/SKILL.md"
mkdir -p "$AGENTS_ARIS/scripts" "$AGENTS_ARIS/bin"
cp "$REPO_ROOT/aris-overlay/scripts/aris.py" "$AGENTS_ARIS/scripts/aris.py"
ln -sf "$PYTHON_EXE" "$AGENTS_ARIS/bin/python3"

"$PYTHON_EXE" "$AGENTS_ARIS/scripts/aris.py" pointer
"$PYTHON_EXE" "$AGENTS_ARIS/scripts/aris.py" catalog --write

echo "=== 3/6 Installing companion skills ==="
for sk in human-in-loop-refine verify-manager; do
  rm -rf "${AGENTS_SKILLS:?}/$sk"
  cp -R "$REPO_ROOT/companion-skills/$sk" "$AGENTS_SKILLS/$sk"
done

echo "=== 4/6 Installing Antigravity ARIS plugin ==="
for sub in assets bin ui_src ui; do
  rm -rf "${PLUGIN_ROOT:?}/$sub"
  cp -R "$REPO_ROOT/plugin/$sub" "$PLUGIN_ROOT/$sub"
done
cp "$REPO_ROOT/plugin/plugin.json" "$PLUGIN_ROOT/plugin.json"
cp "$REPO_ROOT/plugin/README.md" "$PLUGIN_ROOT/README.md"

"$PYTHON_EXE" - "$REPO_ROOT/plugin/mcp_config.template.json" "$PLUGIN_ROOT/mcp_config.json" "$PYTHON_EXE" "$GPU_PYTHON" <<'PY'
import sys
from pathlib import Path
tpl = Path(sys.argv[1]).read_text(encoding="utf-8")
out = tpl.replace("{{PYTHON_EXE}}", sys.argv[3]).replace("{{GPU_PYTHON}}", sys.argv[4])
Path(sys.argv[2]).write_text(out, encoding="utf-8")
PY

mkdir -p "$PLUGIN_ROOT/skills"
for sk in aris human-in-loop-refine verify-manager; do
  rm -rf "${PLUGIN_ROOT}/skills/${sk:?}"
  cp -R "$AGENTS_SKILLS/$sk" "$PLUGIN_ROOT/skills/$sk"
done
rm -rf "$PLUGIN_ROOT/skills/aris/.git"

echo "=== 5/6 Building UI (if Node.js available) ==="
if command -v node >/dev/null 2>&1; then
  UI_SRC="$PLUGIN_ROOT/ui_src"
  if [[ ! -d "$UI_SRC/node_modules/esbuild" ]] && command -v npm >/dev/null 2>&1; then
    (cd "$UI_SRC" && npm install --no-audit --no-fund)
  fi
  if [[ -d "$UI_SRC/node_modules/esbuild" ]]; then
    ARIS_GPU_PYTHON="$GPU_PYTHON" node "$UI_SRC/build.mjs" || echo "WARN: UI build failed; using prebuilt html."
  fi
fi

echo "=== 6/6 Linking global skills and running doctor ==="
for sk in aris human-in-loop-refine verify-manager; do
  ln -sfn "$AGENTS_SKILLS/$sk" "$GEMINI_SKILLS/$sk"
  if [[ -d "$HOME/.claude" ]]; then
    mkdir -p "$CLAUDE_SKILLS"
    ln -sfn "$AGENTS_SKILLS/$sk" "$CLAUDE_SKILLS/$sk"
  fi
done

"$PYTHON_EXE" "$AGENTS_ARIS/scripts/aris.py" doctor
echo "Done! Restart or reload Antigravity plugins to activate ARIS."
