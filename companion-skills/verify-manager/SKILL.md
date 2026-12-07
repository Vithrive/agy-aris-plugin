---
name: verify-manager
description: "ARIS 想法验证一条龙：在主线目录旁的 `_verify-` 同名平行目录里，从想法→可证伪假设与预注册判据→实验方案与任务→运行（含基线复现）→对照基线分析结果→提出下一轮新思路，一次调用走完全程，主线不受影响，结论成立才交接转正。用户说“验证一下这个想法”“我有个个人的想法需要验证”“做/进行一个简单的验证实验”“先小规模试一下”“跑个 pilot 看看行不行”“verify this idea”“quick sanity check”，或主线工作中冒出需要单独试的子想法时使用；也用于续做、列出、查看、转正、归档已有验证。用户提到全量、主线、正式实验、基线实验（跑基线、全量基线）时不用本 skill，那是主线正式实验：走 ARIS 的 experiment-plan → experiment-bridge → run-experiment。查新用 ARIS 的 novelty-check；核对论文数字、引用、证明用对应 audit 或 ARIS 的 proof-checker。"
argument-hint: "[要验证的想法 | 继续 <slug> | list | show <slug> | promote <slug> | archive <slug>]"
allowed-tools: Bash(*), Read, Write, Edit, Grep, Glob, WebSearch, WebFetch, Skill
---

# 验证空间（`_verify-`）

一个想法从提出到出结论，再到提出下一轮新思路，全部在这个 skill 里完成。每一步的产物都写进与主线同名、带 `_verify-` 前缀的平行目录，主线目录始终只读。

## Codex 与工作台适配

仅在当前执行者为 **Antigravity（含侧边栏 `ARIS` 插件）** 时，先读取 [Antigravity 适配](references/antigravity.md)，按其中规则解析 `~/.agents/skills/aris`（`87` 个 ARIS 子技能）、使用 `~/.gemini/config/plugins/aris/bin/skill_context.py` 准备隔离目录并透传跨家族审稿路由与算力约束。
仅在当前执行者为 **Codex** 时，先完整读取 [Codex 适配](references/codex.md)，按其中规则定位 ARIS 子技能、继承审稿路由与运行环境、准备隔离工作目录。下文 Claude Code / DeepSeek Harness 的调用说明仍用于原来的两个宿主；Codex 与 Antigravity 不使用这些宿主的 Skill 工具或命令语法。

## 在 Claude Code 与 DeepSeek Harness 中使用

两个 harness 装载 ARIS 的方式不同；本文用 `ARIS(<skill>, <args>)` 表示“按当前 harness 的原生方式调用该 ARIS 子技能”：

| harness | 调用方式 |
|---|---|
| Claude Code（本机单入口安装） | `Skill(skill="aris", args="<skill> <args>")`；入口再读取 `$ARIS_HOME/skills/<skill>/SKILL.md` |
| DeepSeek Harness（`dsh-aris-panel`） | 直接 `/skill <args>`，例如 `/novelty-check "问题"`；83 个 ARIS 技能已作为独立技能加载 |
| 原生技能机制不可用 | Read `$ARIS_HOME/skills/<skill>/SKILL.md`，按入口或该技能的协议执行 |

不要混用：在 DSH 里不要写 `Skill(skill="aris", ...)`；在 Claude 单入口里不要假设 `/research-refine` 存在。
`verify-manager` 与 `human-in-loop-refine` 自身在两个 harness 中都是独立技能，按各自的原生方式调用。

**定位 ARIS**（DSH 的插件可能已设置 `$ARIS_REPO`；有值时不要覆盖）：

```bash
if [ -z "${ARIS_REPO:-}" ]; then
  claude_aris="$HOME/.claude/skills/aris"
  dsh_installed="$HOME/.dsh/profiles/web/node_modules/dsh-aris-panel"
  dsh_dev="$HOME/.dsh/plugins/dsh-aris-panel"
  for d in "$claude_aris" "$dsh_installed" "$dsh_dev"; do
    if [ -d "$d/skills" ]; then export ARIS_REPO="$d"; break; fi
  done
fi
export ARIS_HOME="${ARIS_REPO:-$HOME/.claude/skills/aris}"
[ -d "$ARIS_HOME/bin" ] && export PATH="$ARIS_HOME/bin:$PATH"
```

Claude 下 `ARIS_REPO` 通常未设置，循环会落到单入口安装；DSH 下它指向插件的技能/工具根。
非 ARIS 的全局技能按当前 harness 的原生方式调用：`markitdown`、`nature-polishing`、`horizon-aurora`、`web-access`。
评审类子技能在 codex MCP 不可用时按入口协议降级，并在产物中记 `REVIEW_UNAVAILABLE`。

## 阶段

| # | 阶段 | 产物 | 细则 |
|---|---|---|---|
| 1 | 定义假设 | `_verify-idea-stage/<slug>/HYPOTHESIS.md` | `phases/1-specify.md` |
| 2 | 制定方案 | `_verify-refine-logs/<slug>/PILOT_PLAN.md` | `phases/2-plan.md` |
| 3 | 拆任务 | `_verify-refine-logs/<slug>/PILOT_TASKS.md` | `phases/3-tasks.md` |
| 4 | 运行实验 | `_verify-<实验目录>/<slug>/`，并勾选任务 | `phases/4-run.md` |
| 5 | 对照基线分析 | `_verify-idea-stage/<slug>/RESULT.md` | `phases/5-analyze.md` |
| 6 | 提出新思路 | `_verify-idea-stage/<slug>/NEXT_IDEAS.md` | `phases/6-next.md` |

细则文件位于本 skill 的 base directory 下；进入某个阶段时才读对应的文件。

## 硬规则

1. **主线只读。** 不写 `idea-stage/`、`refine-logs/`、`paper/`、`review-stage/`、`research-wiki/`、实验目录，以及项目根下的 ARIS 产物；要用主线代码时，只读引用或复制进镜像目录。
2. **先定判据再动手。** `HYPOTHESIS.md` 里的判据在任何实验或计算之前写定，之后不改；确需修改时，追加一条"判据变更"并写明原因。
3. **基线先过关。** 基线复现检查未通过，不跑处理组，结论只能是 inconclusive。
4. **结论只来自证据。** `RESULT.md` 里的每个数字都要能追到日志或输出文件；不事后放宽判据，不挑种子。
5. **转正不碰主线。** `promote` 只写交接说明；进主线须经用户确认，交给主线 skill，用它自己的流程和审稿门完成。
6. **预算闸。** 需要远程 GPU、单次运行预计超过 30 分钟、或要下载大文件时，先把 `PILOT_PLAN.md` 给用户看，等确认后再跑。

## 辅助脚本

`scripts/verify_space.py`（只依赖 Python 3 标准库）负责建目录、渲染模板、记录状态、判断当前阶段、检测主线是否被改动，输出均为 JSON。下文 `VS` 指（`SKILL_HOME` 按当前 harness 解析）：

```bash
SKILL_HOME="${ARIS_REPO:+$ARIS_REPO/skills/verify-manager}"
[ -d "$SKILL_HOME" ] || SKILL_HOME="$HOME/.agents/skills/verify-manager"
[ -d "$SKILL_HOME" ] || SKILL_HOME="$HOME/.claude/skills/verify-manager"
[ -d "$SKILL_HOME" ] || SKILL_HOME="$HOME/.dsh/plugins/dsh-aris-panel/skills/verify-manager"
python "$SKILL_HOME/scripts/verify_space.py"
```

Windows 上优先用 `python`（`python3` 是应用商店占位符）。各命令都接受 `--root <项目根>`，默认当前目录。

| 命令 | 作用 |
|---|---|
| `VS new --title "<标题>" [--slug <英文短名>] [--source "<出处>"] [--parent <slug>]` | 新建验证并渲染全部模板；`--parent` 记录派生关系 |
| `VS check <slug>` | 各产物的待办数、闸门、任务进度，以及当前阶段 `phase` 和下一步 `next` |
| `VS dir <slug> <实验目录名>` | 创建或获取实验镜像目录，如传 `pilot` 得到 `_verify-pilot/<slug>/` |
| `VS conclude <slug> --verdict supported\|refuted\|inconclusive --summary "<一句话>"` | 结项：检查各产物完整、任务处理完、闸门通过，并报告主线是否被改动 |
| `VS list [--all]` / `VS show <slug>` | 列出验证 / 查看单个验证 |
| `VS promote <slug> --to <主线 skill>` / `VS archive <slug> --reason "<原因>"` | 转正交接 / 归档 |

## 流程

**新验证**：先定位项目根（主线 `idea-stage/`、`refine-logs/` 所在的那一层）。`VS new` 报 "no ARIS mainline found" 且上下文看不出是哪个项目时，问用户一句。然后按阶段 1→6 推进；每个阶段做完，跑 `VS check <slug>`，确认 `phase` 已前进再进入下一阶段。

**续做**："继续 xxx""接着做那个验证"等：`VS check <slug>` 给出断点所在的 `phase` 和 `next`，读对应的细则接着做，已完成的产物不重做。

**停顿点**：默认一路做到结项，只在三处停下——阶段 1 有【待澄清】时，附建议默认值一次性提问；触发预算闸时；结项后请用户选下一步。用户说过"直接做""不用问我"时，阶段 1 采用建议默认值，并把它们记入"解读与假设"。

**汇报**：结项后用几行说明：假设、基线与处理组的关键数字、结论、主线是否未受影响、推荐的下一轮思路。然后给出选项：转正（supported 时）、开下一轮（`VS new --parent <slug>`）、归档。**不要自行转正或开下一轮**，除非用户事先要求连续迭代。

## 管理已有验证

| 用户意图 | 做法 |
|---|---|
| 有哪些验证、进展如何 | `VS list`（`--all` 含已归档） |
| 看某个验证 | `VS show <slug>`，再读其中的 `RESULT.md`、`NEXT_IDEAS.md` |
| 转正 | `VS promote <slug> --to <主线 skill>` |
| 放弃、归档 | `VS archive <slug> --reason "<原因>"` |

**转正**要求结论为 supported；否则需加 `--force --reason`。`--to` 按项目状态选：

- 还没有主线想法：`idea-discovery`；
- 已有主线方向，要把验证结果并入方案：`research-refine`；同时需要实验计划时用 `research-refine-pipeline`；
- 验证的是实验设计本身：`experiment-plan`。

命令会生成 `PROMOTION.md` 骨架。补全其中的交接摘要和建议的主线命令后展示给用户，用户确认后才运行主线 skill。

## 结论的可信度

结论由执行者自评，`STATUS.json` 记为 `assurance: self-assessed`，适合快速筛选，不等于独立审稿。用户需要独立判断时，对 `RESULT.md` 跑 `ARIS(research-review, ...)`；转正后，主线 skill 也会按自己的审稿门重新评估。

## 边界

| 用户要的是 | 走 |
|---|---|
| 隔离地试一个想法，从假设一直做到结论和下一轮思路 | **本 skill** |
| 有没有人做过（查新） | `ARIS(novelty-check, ...)` |
| 核对论文数字、引用、证明 | `ARIS(paper-claim-audit, ...)`、`ARIS(citation-audit, ...)`、`ARIS(proof-checker, ...)` |
| 全量、主线、正式实验、基线实验（跑基线、全量基线） | 主线：`ARIS(experiment-plan, ...)` 定计划 → `ARIS(experiment-bridge, ...)` 实现并部署 → `ARIS(run-experiment, ...)` 运行 |
| 已有完整实验计划，要部署执行 | `ARIS(experiment-bridge, ...)` |
| 从宽泛方向找 idea | `ARIS(idea-discovery, ...)` |
| 结合你的意见、参考论文修订 ARIS 初稿 | `human-in-loop-refine`（其中需验证的改动会再调用本 skill） |

## 双 harness 适配说明

- 适配日期：2026-10-21。Claude Code 安装：`~/.claude/skills/aris`（单入口 `/aris`）；
  DeepSeek Harness 安装：`dsh-aris-panel` 的技能语料（`$ARIS_REPO/skills`）。
- `ARIS(<skill>, <args>)` 按当前 harness 的原生方式调用；具体见上方表格。
- 辅助脚本按 `$ARIS_REPO/skills/<name>` → `$HOME/.agents/skills/<name>` →
  `$HOME/.claude/skills/<name>` → `$HOME/.dsh/plugins/dsh-aris-panel/skills/<name>` 依次解析。
- `_refine/`、`_verify-*` 目录始终位于研究项目根下，不写入 ARIS 安装目录。
