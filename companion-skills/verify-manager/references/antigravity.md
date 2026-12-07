# Antigravity 与 ARIS 插件专用适配

本文件面向 **Antigravity 宿主及侧边栏 `ARIS` 插件**（共 89 个工作台技能：87 个上游 ARIS 子技能 + `human-in-loop-refine` + `verify-manager`）。

## 入口与环境解析

- **主技能与脚本定位**：
  - `SKILL_HOME` 按 `$ARIS_REPO/skills/verify-manager` → `~/.gemini/config/plugins/aris/skills/verify-manager` → `~/.agents/skills/verify-manager` 解析；
  - `ARIS_REPO` 优先取环境变量或 `~/.aris/repo`（当前指向 `~/.agents/skills/aris`，与 `~/.gemini/config/plugins/aris/skills/aris` 及 `~/.claude/skills/aris` 保持同步）。
- **ARIS 子技能与工具联动（87 个上游内置技能）**：
  - 在需要引用 `novelty-check`、`research-review`、`experiment-plan`、`experiment-bridge`、`analyze-results` 或新增检索技能 `keenable-search` / `firecrawl-search` 时，统一从 `$ARIS_REPO/skills/<name>/SKILL.md`（或 `skills-codex/<name>/SKILL.md`）读取并继承 `$ARIS_REPO/tools/`；
  - 若 `verify_space` 需调用 `render-html`、`verify_papers.py` 或 `run_state.py`，全部在隔离目录 `_verify-pilot/<slug>/aris/` 中执行。
- **Windows Python 与 GPU 环境**：
  - `verify_space.py` 等辅助脚本统一用 `python`（Python 3.14）运行；`$ARIS_REPO/bin/python3.cmd` 保证 `python3` 调用兼容。
  - 本机 GPU 验证默认使用 `$ARIS_GPU_PYTHON（默认 python）`；需远程 GPU、单次预计超过 30 分钟或下载大文件时仍触发阶段 2 预算确认闸。

## 隔离上下文与跨家族审稿传递

1. **准备隔离 `cwd`**：运行 `VS new` 建好 `_verify-idea-stage/<slug>/STATUS.json` 后，凡在验证流程中调用 ARIS 子技能（例如用 `research-review` 对 `RESULT.md` 做独立复核），先运行：
   ```powershell
   python "~/.gemini/config/plugins/aris/bin/skill_context.py" --project "<研究项目根>" --mode verify --id "<slug>" --skill research-review --host claude-code --reviewer codex
   ```
   子技能输出、traces 与缓存一律落在 `_verify-pilot/<slug>/aris/` 下，主线始终只读，每次调用前后以 `VS check <slug>` 校验主线快照。
2. **审稿路由透传与转正门槛**：
   - 从 Antigravity ARIS 工作台或 `human-in-loop-refine` 传入的 `reviewer`、`reviewer-model` 与 `compute` 约束须写入隔离 `.aris/reviewer.json` 并传递到转正阶段；
   - `VS conclude` 的 `assurance: self-assessed` 定位不变；`VS promote <slug> --to <idea-discovery|research-refine|research-refine-pipeline|experiment-plan>` 仅生成 `PROMOTION.md` 骨架，用户确认并交回真实主线根目录后，再按主线 ARIS 门禁（如 `idea_discovery_gate.py` / `auto-review-loop`）重新验收。
