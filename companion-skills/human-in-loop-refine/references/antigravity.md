# Antigravity 与 ARIS 插件专用适配

本文件面向 **Antigravity 宿主及侧边栏 `ARIS` 插件**（共 89 个工作台技能：87 个上游 ARIS 子技能 + `human-in-loop-refine` + `verify-manager`）。

## 入口与环境解析

- **主技能与脚本定位**：
  - `SKILL_HOME` 按 `$ARIS_REPO/skills/human-in-loop-refine` → `~/.gemini/config/plugins/aris/skills/human-in-loop-refine` → `~/.agents/skills/human-in-loop-refine` 解析；
  - `ARIS_REPO` 优先取环境变量或 `~/.aris/repo`（当前指向 `~/.agents/skills/aris`，并同步在 `~/.gemini/config/plugins/aris/skills/aris` 与 `~/.claude/skills/aris` 保持一致）。
- **ARIS 子技能路由（87 个上游内置技能）**：
  - 读取 `$ARIS_REPO/skills/<name>/SKILL.md`（或 Codex 镜像 `$ARIS_REPO/skills/skills-codex/<name>/SKILL.md`），同级目录及 `$ARIS_REPO/skills/shared-references/` 保持完整联动。
  - **文献与网页检索扩展**：读论文与背景补证时，除 `alphaxiv`、`deepxiv`、`arxiv`、`semantic-scholar`、`openalex` 外，可直接调用上游新增的免 Key 检索技能 **`keenable-search`**（`$ARIS_REPO/tools/keenable_search.py`）与全文抓取技能 **`firecrawl-search`**（`$ARIS_REPO/tools/firecrawl_search.py`），并将转换/摘要文本写入 `_refine/<round>/papers/`。
  - **精炼无机械配额原则**：调用 `research-refine`、`research-refine-pipeline` 或 `idea-creator` 时，按上游 PR #504 规范由“实质性方法局限与可落地审稿意见”驱动修订条目，不强制固定配额凑数。
- **Windows Python 与 GPU 环境**：
  - 所有 ARIS / `refine_round.py` 辅助脚本统一用 `python` 执行（`$ARIS_REPO/bin/python3.cmd` 已代理到 `C:\Python314\python.exe`）。
  - 本机 GPU 试验默认环境：`$ARIS_GPU_PYTHON（默认 python）`；远程/云端按用户选定后端执行。

## 隔离上下文与跨家族审稿路由传递

1. **准备隔离 `cwd`**：运行 `RR new` 后、需要隔离调用任何 ARIS 子技能（如 `novelty-check`、`research-review`、`research-refine`、`research-refine-pipeline`）前，执行：
   ```powershell
   python "~/.gemini/config/plugins/aris/bin/skill_context.py" --project "<研究项目根>" --mode refine --id r01 --skill research-review --host claude-code --reviewer codex
   ```
   （若从 Codex CLI 执行则传入 `--host codex`；也兼容 `~/.codex/workbench/aris/skill_context.py`。）
2. **严格主线只读边界**：所有子技能产出的 `idea-stage/`、`refine-logs/`、`review-stage/`、`.aris/traces/` 均落在返回的隔离目录 `_refine/<round>/aris/` 下，调用 `RR check <round>` 确认主线零意外改动。
3. **审稿路由与模型传递**：Antigravity ARIS 工作台面板中选定的 `reviewer`（`codex` / `claude-code` / `antigravity` / `grok`）与动态下拉选中的 `reviewer-model`（例如 `codex-agy-bridge` 下的 `ccs-codekey-codex/gpt-6.2-astra`、`antigravity` 下的 `gemini-4-argon-high`、`claude-code`、`grok-4.7`）会由 `skill_context.py` 写入隔离目录的 `.aris/reviewer.json`，并沿 `verify-manager` 子任务及落地确认后的主线 `ARIS` 工作流一路透传；与当前执行模型保持跨家族独立性，不可自评代审。
4. **落地门槛**：`RR check`、`RR queue`、`RR approve --stage triage|landing`、`RR backup` 与 `RR land` 规则完全不变；未经用户明确确认落地，严禁写入主线目录。
