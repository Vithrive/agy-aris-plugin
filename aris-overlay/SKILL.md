---
name: aris
description: "ARIS 科研自动化工具集入口（87 个子技能）：文献检索与综述、idea 发现/查新/打磨、研究方案评审、公式推导与证明、实验计划/队列/监控/分析、跨模型自动评审、论文写作/编译/配图/海报/幻灯、rebuttal 与重投、专利撰写、基金申请。用户说“用 ARIS”“走科研全流程”“从找 idea 到投稿”“文献综述”“查新”“写论文”“跑实验”“自动 review”“回复审稿意见”“做海报/幻灯”“专利”“proof”等，或任务明显属于科研工作流时使用。也可显式调用 /aris <skill> <参数>；/aris list 查看全部技能。"
argument-hint: "[list|show <skill>|resolve <query>|doctor|<skill> <args>|自然语言任务]"
---

# ARIS 工具集入口

本技能把上游 [ARIS](https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep)（Auto-Research-In-Sleep）的 87 个 Markdown 子技能收敛为一个可调用入口。入口本身**只做三件事**：路由到正确子技能、准备运行环境、约束执行协议。真正的流程写在各子技能的 `SKILL.md` 里。

- **安装根目录（ARIS_HOME）**：`~/.agents/skills/aris`（备选：`~/.claude/skills/aris`）
- **子技能**：`$ARIS_HOME/skills/<name>/SKILL.md`
- **完整目录**：`$ARIS_HOME/CATALOG.md`
- **共享参考**：`$ARIS_HOME/skills/shared-references/`
- **工具脚本**：`$ARIS_HOME/tools/`（论文校验、实验队列、run state、watchdog 等）
- **路由助手**：`$ARIS_HOME/scripts/aris.py`

## 调用形式

```text
/aris list                          # 按 10 个功能组列出全部技能
/aris show paper-writing            # 查看某个技能的元数据与文件路径
/aris resolve "写论文"              # 模糊匹配，拿候选技能
/aris doctor                        # 检查 Python/codex/LaTeX/路径等依赖
/aris research-pipeline "方向"      # 指定子技能
/aris 帮我做一篇扩散模型离散化的文献综述   # 自然语言，由入口路由
```

也可以不写 `/aris`：当任务明显属于科研工作流时，本技能应当自动触发。

**与已有技能的边界**：全局技能里的 `idea`、`baseline`、`verify-manager`、`academic-research-suite` 属于另一套 quest/ARS 框架，规则和产物布局不同。用户明确提到 ARIS、`/aris`、上游工作流，或需要 ARIS 的 pipeline 时用本技能；否则沿用用户已在用的那套，不要把两套阶段名和目录混用。

## 执行协议（必须遵守）

### 0. 环境准备

`Bash` 每次调用都是新 shell，**每条**要跑 ARIS 脚本的命令前都先执行：

```bash
export ARIS_HOME="${ARIS_HOME:-$HOME/.agents/skills/aris}"
[ -d "$ARIS_HOME/skills" ] || ARIS_HOME="$HOME/.claude/skills/aris"
export ARIS_REPO="$ARIS_HOME"
export PATH="$ARIS_HOME/bin:$PATH"
```

Windows 上 `python3` 被应用商店别名占位，`$ARIS_HOME/bin/python3` 是兼容层；若仍失败，直接把命令里的 `python3` 换成 `python`。路由助手统一用 `python "$ARIS_HOME/scripts/aris.py" ...`。

### 1. 解析参数

按顺序判断 `$ARGUMENTS`：

1. **控制命令**：`list`、`show <skill>`、`resolve <query>`、`doctor`、`env` —— 调用
   `python "$ARIS_HOME/scripts/aris.py" <命令>`，把结果如实转述给用户后结束；不要继续跑研究流程。
2. **显式技能**：首个词（去掉前导 `/`）与 `skills/` 下某个技能名匹配 → 该技能为目标，其余为参数。
3. **别名**：用户写 `/paper-writing` 之类（已用 `aris.py alias` 建立）→ 目标相同。
4. **自然语言**：读 `$ARIS_HOME/CATALOG.md` 的「分组总览 + 技能明细」，或先跑
   `resolve`，选出**一个**最匹配的主技能。跨阶段任务选 pipeline 类技能，而不是自己拼接多个子技能。

歧义很大且代价高时（例如分不清 `research-lit` 与 `comm-lit-review`），用一句话确认；否则按最贴近的路线直接执行。

### 2. 读取子技能全文

用 Read 读取目标 `skills/<name>/SKILL.md` **全文**（不要只读开头，不要用摘要代替执行）。子技能里的相对链接（如 `../shared-references/reviewer-backends.md`）以该技能目录为基准解析。

### 3. 当作直接调用该技能来执行

- 把子技能的 `$ARGUMENTS` 替换为剩余参数；为空时用用户原始请求。
- 遵守子技能 frontmatter 的 `allowed-tools` 约束与正文里的 Constants / 覆盖参数（如 `— venue: NeurIPS`）。
- 子技能说 “Invoke `/x`” 或 “call Skill(x)” 时：**不要**调用 Skill 工具，而是读 `$ARIS_HOME/skills/x/SKILL.md` 并继续按本协议执行。子技能没有单独注册为顶层技能。
- 跨模型评审槽（`mcp__codex__codex` 等）不可用时：改用当前会话内的严格自评审，产物中记录 `REVIEW_UNAVAILABLE`，并在最终报告中说明哪些评审门没有真正跨模型执行。不要伪造评审结果或模型身份。
- 子技能要求联网时优先用当前环境已有的 WebSearch/WebFetch；需要登录态页面时用 `web-access`。

### 4. 产物与边界

- 所有研究产物写到**用户当前项目目录**，绝不写进 `$ARIS_HOME`。安装目录视为只读。
- 不臆造实验结果、引用、数字或证明；ARIS 的诚信规则见 `skills/shared-references/`。
- 长流程按子技能定义的阶段推进，阶段性产物落盘后再进入下一阶段。

### 5. 收尾

报告：使用的子技能、关键产物路径、验证/评审状态（哪些门通过、哪些降级）、剩余风险与下一步。不要复述子技能全文。

## 主线选择表

| 用户意图 | 首选技能 |
|---|---|
| 从方向到投稿的全自动流程 | `research-pipeline` |
| 只做文献综述/相关工作 | `research-lit`（通信领域用 `comm-lit-review`） |
| 搜论文/下载/入库 | `arxiv`、`semantic-scholar`、`openalex`、`deepxiv`、`alphaxiv` |
| 找 idea / 查新 / 方向打磨 | `idea-discovery`、`idea-creator`、`novelty-check`、`research-refine` |
| 研究方案或结果的批判性评审 | `research-review`、`auto-review-loop`、`kill-argument` |
| 公式推导 / 证明 | `formula-derivation`、`proof-writer`、`proof-checker`、`proof-orchestrator`、`lean-formalize` |
| 实验计划 → 跑通 → 监控 → 分析 | `experiment-plan`、`experiment-bridge`、`run-experiment`、`experiment-queue`、`monitor-experiment`、`analyze-results`、`result-to-claim` |
| 从报告到投稿级 PDF | `paper-writing`（内部串 `paper-plan`→`paper-figure`→`paper-write`→`paper-compile`→`auto-paper-improvement-loop`） |
| 图表 / 海报 / 幻灯 / 演讲 | `paper-figure`、`figure-spec`、`paper-illustration`、`paper-poster-html`、`paper-slides`、`paper-talk` |
| 审稿意见回复 / 被拒重投 / 基金 | `rebuttal`、`resubmit-pipeline`、`grant-proposal` |
| 专利撰写全流程 | `patent-pipeline` |
| 跨生命周期研究知识库 | `research-wiki` |

完整 87 项见 `CATALOG.md`；不要凭记忆猜技能名。分组：`lit-search`、`ideation`、`review-loop`、`theory`、`experiments`、`paper-core`、`paper-visuals`、`submission`、`patent`、`meta-utils`。

## 配套的人在环路技能

这两个技能独立注册，不占 ARIS 子技能名，产物分别放在 `_refine/` 与 `_verify-*` 平行目录：

| 技能 | 用途 | 与 ARIS 的关系 |
|---|---|---|
| `human-in-loop-refine` | ARIS 产出初稿后，把用户的评价、要求、参考论文和奇思妙想综合成修订方案；改动分流为 `[依据]` / `[验证]` / `[否决]`，确认后才落地 | 需要验证的改动交给 `verify-manager`；落地时经本入口调用 `research-refine`、`experiment-plan`、`paper-write` 等 |
| `verify-manager` | 在 `_verify-` 平行目录里做隔离验证：假设与预注册判据 → 方案 → 任务 → 运行（含基线复现）→ 对照分析 → 下一轮思路 | 需要主线正式实验时经本入口调用 `experiment-plan` / `experiment-bridge` / `run-experiment`；查新用 `novelty-check` |

调用方式：`Skill(skill="human-in-loop-refine", args=...)` / `Skill(skill="verify-manager", args=...)`。它们内部的 `ARIS(<skill>, <args>)` 在 Claude 下等于 `Skill(skill="aris", args="<skill> <args>")`，即回到本入口；在 DeepSeek Harness 下则用原生 `/skill <args>`。顺序上先修订（`_refine/`）后验证（`_verify-*`）再落地；转正前主线目录保持只读。

这两个技能的共享源文件在 `~/.agents/skills/`，同时被 `dsh-aris-panel` 使用；DSH 中同名用户级技能优先于插件内置副本，且 `ARIS_REPO` 由插件指向自己的包根，不要覆盖。

## 平台约束（Windows 11 + Git Bash）

- **Python**：`python` 3.14 可用，`python3` 是应用商店占位符 → 用本技能自带的 `bin/python3` 兼容层，或直接写 `python`。
- **POSIX 工具**：`git`、`bash`、`awk`、`ssh` 可用；`screen`/`tmux` 通常不可用，远程实验优先走 SSH + `nohup`/`setsid`，或子技能自带的队列脚本。
- **LaTeX**：`latexmk`/`pdfinfo` 未安装时，论文编译类技能会降级为只产出 `.tex` 与编译诊断；用 `doctor` 确认。
- **Codex 评审**：`codex` CLI 已安装，但 `codex` MCP 未注册时，所有评审槽按第 3 步降级。需要真正跨模型评审时，先注册 `$ARIS_HOME/mcp-servers/codex-exec/server.py`（需要可用的 `claude` CLI 或等价 MCP 配置），重启后 `claude mcp list` 应显示 `codex: ... Connected`。
- **路径**：脚本里出现 `~` 时按 `$HOME` 解析；跨盘符（V: 项目、C: 技能）不要用相对路径。

## 维护

```bash
python "$ARIS_HOME/scripts/aris.py" doctor        # 环境自检
python "$ARIS_HOME/scripts/aris.py" catalog --write   # 重建 CATALOG.md
python "$ARIS_HOME/scripts/aris.py" update        # git pull + 重建目录
python "$ARIS_HOME/scripts/aris.py" pointer       # 把 ~/.aris/repo 指向本安装
python "$ARIS_HOME/scripts/aris.py" alias paper-writing research-lit  # 建顶层别名
python "$ARIS_HOME/scripts/aris.py" unalias paper-writing            # 删除别名
```

`$ARIS_HOME` 是上游仓库的 git clone（当前浅克隆）。升级用 `update`；不要在安装目录里手工改上游文件，本地新增文件（本 `SKILL.md`、`CATALOG.md`、`scripts/`、`bin/`）保持独立。
