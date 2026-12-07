---
name: human-in-loop-refine
description: "围绕已有主线研究，结合用户意见、方法想法或一/多篇参考论文，提炼可借鉴的思路、方法与实验设计，形成有出处的适配方案；不要求已有论文稿或正式 ARIS 方案。用于“参考这些论文改进当前方法”“借鉴这篇论文解决主线瓶颈”等请求。保持主题对齐，候选按依据、验证、否决分流，已选验证隔离执行、暂存项不启动，确认后交回 ARIS 主线。只读论文不做方法借鉴走阅读技能；只试独立想法走 verify-manager。"
argument-hint: "[主线问题、方法瓶颈或意见] [论文路径或 arXiv ID ...] | 继续 <round> | list"
allowed-tools: Bash(*), Read, Write, Edit, Grep, Glob, WebSearch, WebFetch, Skill
---

# 人在环路方案修订（`_refine/`）

在主线研究中，你带着意见、参考论文和方法想法介入。本 skill 从论文中提炼可用于当前问题的思路与方法，形成适配方案；也支持修订已有 ARIS 产物。只要已有研究问题、方法设想或实验目标即可开始，不要求已有论文稿或正式方案文件。没有参考论文时仍可按用户意见修订，不强制补找文献。下文“当前方案”包括在本轮 INPUTS.md 中记录的研究现状。

- 先回顾研究主题，再核对新增实验与主线的关系；
- 把论文的方法原理对应到主线瓶颈，写清可借鉴之处、适用条件与必要改造；
- 每条改动都标明出处和依据，区分论文结论与本项目的新假设；
- 拿不准的改动先区分待执行与暂存，仅将执行清单中的条目交给 `verify-manager` 做实证；
- 你确认后，再交给主线 skill 落地。

落地之前，主线只读。

## 从参考论文提炼思路与方法

按“主线问题与瓶颈 → 论文原方法及证据 → 本项目适配方案 → 必要验证 → 交回主线”推进。参考论文是解决当前问题的材料；提供论文不意味着进入写作阶段、认定迁移有效或重开研究方向。

1. 先记录当前问题、方法、已有结果与约束，再带着具体瓶颈阅读；有多篇论文时比较互补点和条件冲突，不把方法机械拼接。
2. 论文笔记写原文支持的方法、机制、实现与实验依据；在借鉴部分另写本项目的改造、待验证效果和失败条件，注明 P 编号及原文位置。
3. 在 REVISION.md 对照当前方案提出候选改动：解决哪个主线问题、怎样实现、与现有方法的差异、需要补什么证据。每项对应 C 编号；未证实的迁移效果只记为候选或假设，不写成已采纳结论。

按实际需要选择 ARIS 子技能，不为每次文献借鉴自动串起全流程：

| 本轮需要 | 路由与边界 |
|---|---|
| 提炼并适配少量论文方法 | 本 skill 综合；需要进一步精炼选定方法时，隔离调用 `ARIS(research-refine, ...)` |
| 方法与实验计划一起调整 | 隔离调用 `ARIS(research-refine-pipeline, ...)`，只做已授权的方案与计划工作 |
| 比较多个候选方法 | 按需隔离调用 `ARIS(idea-creator, ...)` 的候选生成与排序阶段，传入主线和论文笔记；不能因此启动其后续查新、pilot 或完整科研流程，也不宣称完整工作流已完成 |
| 核对创新性或独立意见 | 按需调用 `novelty-check` 或 `research-review`，不把候选模型的自评当查新或正式审稿 |
| 小规模检验借鉴方案 | 仅将 `RR queue` 允许的条目交给 `verify-manager`，保持隔离、预算与确认门槛 |
| 用户明确要求重开方向或完整探索 | 才使用 `idea-discovery`；普通方法借鉴不默认触发 |

落地前的子技能全部写入本轮隔离目录，使用各宿主原有调用协议；Codex 还须按下节适配先准备隔离上下文。任何子技能内置的自动实验、继续执行选项均不扩大本轮授权，不能绕过 RR 队列与落地确认。论文正文相关技能仅在用户明确提出写作任务时使用。

## Codex 与工作台适配

仅在当前执行者为 **Antigravity（含侧边栏 `ARIS` 插件）** 时，先读取 [Antigravity 适配](references/antigravity.md)，按其中规则解析 `~/.agents/skills/aris`（`87` 个 ARIS 子技能，含 `keenable-search`、`firecrawl-search` 及无固定配额精炼规则）、使用 `~/.gemini/config/plugins/aris/bin/skill_context.py` 准备隔离目录并透传跨家族审稿路由与算力约束。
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

## 一轮修订的产物

都在项目根下的 `_refine/<round>/`（round 依次为 `r01`、`r02`…）：

| 文件 | 内容 |
|---|---|
| `INPUTS.md` | 当前研究问题、方法与瓶颈；读到的主线材料（有 ARIS 产物则引用）；你的每条输入，逐字记为 F1、F2…；参考论文清单 P1、P2… |
| `papers/<slug>.md` | 每篇论文一份笔记：问题、核心创新点、实现思路、实验设计、局限、与本项目的关系；论文全文转换后放在 `papers/raw/` |
| `REVISION.md` | 主线对齐检查、修订后的方案、改动清单（C01…）、对每条输入的回应、落地计划 |
| `STATUS.json`、`backup/` | 本轮状态；直接改主线前的原文备份 |

## 硬规则

1. **落地前主线只读。** 不写 `idea-stage/`、`refine-logs/`、`paper/` 等主线目录；论文下载和转换文本也放在本轮目录下。
2. **逐字保留你的输入。** `INPUTS.md` 照录原话，不改写、不概括；每条改动都要能追到某个 F 或 P 编号。
3. **每条改动必须分流**，在改动清单里标为以下三类之一：
   - `[依据]`：有适用于当前项目的论文结论、已有结果或明确的逻辑依据，可写入修订方案；合理的设计或实验安排不代表效果已证实，论文原任务有效也不等于迁移到本项目有效；
   - `[验证]`：效果要做实验才知道（多数奇思妙想属于此类），交给 `verify-manager`，结论回来前不写入方案。你的输入里提到"验证实验""测试一下""验证思路""跑个实验看看"等要求的条目，一律归入 `[验证]`，即使看起来已有依据。但提到全量、主线、正式实验、基线实验（跑基线、全量基线）的条目不归入 `[验证]`：它们是主线正式实验，归入 `[依据]`，目标写 `refine-logs/EXPERIMENT_PLAN.md`，落地时交给 `ARIS(experiment-plan, ...)` → `ARIS(experiment-bridge, ...)`；
   - `[否决]`：与证据或约束冲突，写明理由。你明确要求的改动，不擅自否决：有顾虑就归入 `[验证]`，或在回应里说明风险，由你决定。
4. **论文笔记只写原文支持的内容。** 创新点和数字都注明出处（章节、图表、页码）；读不到全文时，写明只依据了摘要。
5. **落地要你确认。** 没有你在对话中的明确同意，不运行 `approve --stage landing`，也不改主线。直接改主线文件前，先用 `backup` 备份原文。
6. **验证类别不等于启动许可。** 每条 `[验证]` 在改动清单中另写且只写一个 `｜安排：待执行` 或 `｜安排：暂存`。只有 `RR queue` 返回的 `execution_queue` 可以新建验证；不按全部 `[验证]`、`waiting` 或自由文字自行启动。该规则由所有宿主共用。

## 主题回顾与实验对齐

每次新建或续做修订时，先读用户最新要求和当前研究记录；有 ARIS 产物时一并读取，用几句话回顾研究核心问题、当前阶段、主要证据缺口和本轮边界，写入 `INPUTS.md` 的“本轮主线”。不能从最近一次调参或报错反推总目标；缺失内容注明未知，只对会影响实验取舍的歧义提问。旧轮没有该节时增补，不覆盖原话和既有结论。

新增实验、独立验证和正式主线实验，都先在 `REVISION.md` 的对齐表回答：对应哪个 C 编号、服务哪个研究问题、补什么证据或解除哪个障碍、结果会影响什么决定、做到什么程度即可回到主线。每个实验分别判断，不能只对整轮笼统写“与主题相关”。

- **主线补证：** 直接检验核心假设、对照解释、方法有效性或论文主张，按原有分流与验证流程推进。
- **必要前置：** 环境、代码或数据问题确实阻碍主线实验，写清最小完成条件；解除障碍后回到主线，不自行扩展成泛化优化。
- **探索支线：** 暂时说不清如何影响主线判断，或引入新的研究问题。保留想法，说明偏离和建议，默认暂存；先由用户决定本轮探索、另开轮次或更新主题，不直接排入实验队列，也不擅自否决。已有明确授权探索或转向时沿用，不重复确认。

这三类描述与主题的关系，与 `[依据]`、`[验证]`、`[否决]` 独立。用户要求“验证一下”的条目仍标 `[验证]`；若是尚未决定的探索支线，先解决方向选择，再启动验证。“直接做”沿用已有任务授权，不自动扩大到未经指定的新研究方向。

对齐表的安排还须同步写入对应改动行：本轮已选验证标 `｜安排：待执行`，未决定的探索支线标 `｜安排：暂存`。暂存项单独列入 `deferred`，不会进入 `waiting` 或执行清单，也不阻塞其他已选工作完成。旧轮无安排且未链接验证的条目列入 `unscheduled`，补齐安排前不启动；已链接 slug 的旧条目继续跟踪结果，不自动重启。将暂存改为待执行、增删条目或改变分流后，旧分流认可不再覆盖新安排，须重新按原有授权规则审阅；正常追加 slug 和勾选结论不需重审。

验证链接支持纯 slug 或单对反引号；重复、残缺或非法字段不会按合法前缀截取。分流认可保留已知关联，脚本还核对验证 STATUS.json 的 `source: refine <round> <C编号>`，因此正常“先批准、后创建验证”也能去重。已有验证的链接丢失或换成无关 slug 时先恢复关联，不重新入队；再次 approve 不能清掉已有验证记录。后续新实验使用新的 C 编号并按原授权规则分流，不能通过删除原 slug 重新启动旧条目。check / queue 只读取这些记录，不新增验证或改写状态。

链接缺失属于轮次记录不一致，采用保守门控：暂时暂停本轮新增派发；恢复原关联后其他已批准条目自动恢复，无需额外分流确认。因此 VS new 拿到 slug 后应立即写回改动清单，再继续下一条。正常暂存不会触发这一暂停。

交给 `verify-manager` 或主线 ARIS 时，一并传入本轮主线、对应对齐条目和用户原话；验证提出新实验时再次对齐。回流时说明结果改变了哪个主线判断，或仅完成了工程前置，不能把运行成功直接当成研究结论。用户明确转向时，在 `INPUTS.md` 记录新旧主题、原因及对应 F 编号，并重新检查待运行实验。常规主线补证不新增独立确认步骤，沿用原有分流、预算和落地门槛。

## 辅助脚本

`scripts/refine_round.py` 位于本 skill 的 base directory 下，只依赖 Python 3 标准库，输出均为 JSON。它负责：

- 建目录、渲染模板；
- 解析改动清单，读取各验证的结论；
- 判断当前阶段；
- 检测主线是否被提前改动。

下文 `RR` 指（`SKILL_HOME` 按当前 harness 解析）：

```bash
SKILL_HOME="${ARIS_REPO:+$ARIS_REPO/skills/human-in-loop-refine}"
[ -d "$SKILL_HOME" ] || SKILL_HOME="$HOME/.agents/skills/human-in-loop-refine"
[ -d "$SKILL_HOME" ] || SKILL_HOME="$HOME/.claude/skills/human-in-loop-refine"
[ -d "$SKILL_HOME" ] || SKILL_HOME="$HOME/.dsh/plugins/dsh-aris-panel/skills/human-in-loop-refine"
python "$SKILL_HOME/scripts/refine_round.py"
```

Windows 上优先用 `python`（`python3` 是应用商店占位符）。各命令都接受 `--root <项目根>`，默认为当前目录。

| 命令 | 作用 |
|---|---|
| `RR new [--title "<标题>"]` | 新建一轮，渲染 `INPUTS.md`、`REVISION.md` |
| `RR paper <round> --slug <英文短名> --source "<路径或 arXiv ID>"` | 为一篇论文建笔记 |
| `RR check <round>` | 报告待办、改动统计、各验证的结论、待处理条目、主线是否被改动，以及当前阶段 `phase` 和下一步 `next` |
| `RR queue <round> [--change C02]` | 只读返回当前允许新建验证的 `execution_queue`，另列 `deferred`、`unscheduled` 和阻塞原因；点名不可执行条目时返回失败 |
| `RR approve <round> --stage triage\|landing` | 记录你认可了分流 / 同意落地 |
| `RR backup <round> <主线文件>...` | 直接改主线前备份原文；已备份的不覆盖 |
| `RR land <round> --to <主线 skill 或 direct>...` | 记录落地去向，本轮结束 |
| `RR list [--all]` / `RR close <round> --reason "<原因>"` | 列出各轮 / 放弃一轮 |

## 流程

每一步做完，跑 `RR check <round>` 确认 `phase` 已推进。续做时（如"继续 r01"），先回顾本轮主线与最新要求，再从断点继续，不重做已完成工作。主题相关性由执行者依据材料判断，`RR check` 只检查模板待办和既有状态，不会自动判断实验是否偏题。

1. **收集**（`collect`）：运行 `RR new`。
   - 先读用户指定的当前研究问题、方法、代码说明、实验记录或 ARIS 产物；未指定时按当前阶段选择 `idea-stage/IDEA_REPORT.md`、`refine-logs/FINAL_PROPOSAL.md`、`EXPERIMENT_PLAN.md` 等相关材料，不因存在论文文件就优先转入写作；
   - 没有正式 ARIS 产物或论文稿时，在 INPUTS.md 记录已有研究设想与证据作为本轮基准，注明来源和未知项，继续提炼方法；只对影响取舍的关键缺口提问，不要求先补写论文或方案文件；
   - 按“主题回顾与实验对齐”填写本轮主线，向你简要回顾核心问题和本轮要补的证据；
   - 把你的输入逐字记为 F 编号，并标类型：评价、要求、实现想法、实验想法、奇思妙想、论文启发；
   - 看不出你要解决的主线问题或所指论文时，简短澄清，不把“没有论文稿”当作阻塞。
2. **读论文**（`collect`）：每篇论文用 `RR paper` 建笔记，并填满模板。
   - arXiv ID 或链接：用 `ARIS(alphaxiv, "<ID 或链接>")` 快速把握结构，需要逐节细读时用 `ARIS(deepxiv, "<ID 或链接>")`；
   - 本地 PDF：用 `/markitdown` 转成文本，存到 `papers/raw/`；
   - 只给了题目：用 `ARIS(semantic-scholar, "<题目>")` 或 `ARIS(arxiv, "<题目或 ID>")` 找原文；找不到全文就只依据摘要，并在笔记里写明。
   - 按上方“从参考论文提炼思路与方法”区分论文原结论、本项目的适配方案和待验证假设；不能只复述摘要或把整篇论文当作已可直接采用的方法。
3. **综合与分流**（`triage`）：写 `REVISION.md`。
   - 先完成主线对齐表，再对改动分流；尚待决定的探索支线暂存，不混入本轮已选实验；
   - 改动清单：每条一行，写明目标位置、出处、分流；
   - 修订后的方案：只写相对当前研究基准的变化和理由；没有正式方案文件时引用 INPUTS.md 中记录的现状。`[依据]` 的改动写进去并标 `[x]`；`[验证]` 的暂不写；`[否决]` 的标 `[-]`；
   - 按文献借鉴表把论文方法对应到主线瓶颈、适用条件和具体 C 编号；与当前方法冲突时说明取舍，不预设要改论文正文；
   - 你的评价指出的问题，要落到具体改动上，不能只回一句"已注意"；
   - 多条输入互相矛盾时，列出矛盾并给出建议，由你决定；
   - 最后写对每条 F 的回应，以及落地计划。
4. **你审阅分流**（`review`，停顿点）：用几行汇报本轮核心问题、主要改动、三类各几条、需验证的条目及估计成本，指出尚待决定的探索支线。你可以改分流、增删改动、选先验证哪几条。你认可后，运行 `RR approve <round> --stage triage`。如果你事先说过"直接做"，就不停顿，直接 approve；探索支线仍按上节的授权范围处理。
5. **验证**（`verify`）：先运行 `RR queue <round>`，仅对 `execution_queue` 中的改动加载 `verify-manager`，完整走它的六个阶段：定义假设与判据、制定方案、拆任务、运行（含基线复现）、对照基线分析、提出新思路。已有 slug 的验证只续做，不再次新建。
   - 每次 `VS new` 前再运行 `RR queue <round> --change <C编号>`，须成功且返回该条目；失败、空队列或有阻塞时不得启动。脚本提供调度检查，不是操作系统执行沙箱。
   - 只启动本轮已选且完成主题对齐的条目，将主线、对应研究问题、证据用途和返回点写入交接上下文；暂存项既不启动，也不自动采纳。已启动任务后来暂存不会自动终止进程，应另行处理已有任务；
   - 要验证的想法就是这条改动，你原话里对实验的具体要求（数据、基线、指标、约束）原样写进它的假设和方案；
   - 运行 `VS new` 时传 `--source "refine <round> <C 编号>"`；
   - 拿到 slug 后，在该行末尾追加 `｜验证：<slug>`；
   - 各验证依次进行。"分流不用问我"只跳过第 4 步，不跳过 `verify-manager` 自己的预算闸（远程 GPU、单次超过 30 分钟、大文件下载）；
   - 修订进行中你又说"验证一下 F2""这个也测一下"，就在本轮新增一条 `[验证]` 改动、完成主题对齐并明确安排，更新分流认可后重新读取队列，不另开独立验证。已有明确授权仍沿用，不机械重复询问。
6. **回流**（`reconcile`）：逐条处理 `RR check` 列出的待处理条目：
   - supported：标 `[x]`，写进修订方案；
   - refuted：标 `[-]`，在回应里写明原因；
   - inconclusive：交给你决定采纳、不采纳，还是开一轮后续验证；
   - 验证提出的新思路如果会改变整体方案，作为新改动加入本轮，或留到下一轮。
7. **你确认落地**（`confirm`，停顿点）：展示最终修订方案和改动清单，说明新增证据如何回答本轮核心问题、剩余缺口和返回主线的下一步。你同意后，运行 `RR approve <round> --stage landing`。
8. **落地**（`land`）：默认把 `REVISION.md` 作为输入，交给主线 skill，由它们用自己的流程和审稿门完成：
   - 方法或研究方案 → `ARIS(research-refine, ...)`；同时要改实验计划 → `ARIS(research-refine-pipeline, ...)`；
   - 只改实验计划 → `ARIS(experiment-plan, ...)`；要进入主线正式实验（全量、正式实验、基线实验）→ `ARIS(experiment-plan, ...)` 后接 `ARIS(experiment-bridge, ...)`；
   - 论文正文 → `ARIS(paper-write, ...)` 重写相关章节，或 `ARIS(auto-paper-improvement-loop, ...)`；
   - 用户已明确选择重开研究方向或完整重新探索 → `ARIS(idea-discovery, ...)`；候选方法生成本身不构成转向授权。

   先运行 `RR land <round> --to <skill>` 记录去向，再运行该 skill。

   小范围文字修改、且你同意直接改的，按以下顺序：
   1. 用 `RR backup` 备份改动涉及的主线文件；
   2. 运行 `RR land <round> --to direct`；
   3. 按改动清单逐处编辑。

## 可选

- 想要独立意见：对 `REVISION.md` 跑 `ARIS(research-review, ...)`；
- 关心某个思路有没有人做过：跑 `ARIS(novelty-check, "<问题>")`。

## 边界

| 你要的是 | 走 |
|---|---|
| 围绕当前研究问题，借鉴参考论文的方法，或融入意见改进现有方案；无论文稿也可用 | **本 skill** |
| 用户明确要求从零探索或重开方向，走完整找 idea 流程 | `ARIS(idea-discovery, ...)` |
| 只想试一个想法行不行 | `verify-manager` |
| 从模糊方向细化出研究方法 | `ARIS(research-refine, ...)` |
| 只润色论文文字 | `nature-polishing`、`horizon-aurora` |
| 只想读懂一篇论文 | `ARIS(alphaxiv, ...)`、`ARIS(research-lit, ...)` |

## 双 harness 适配说明

- 适配日期：2026-10-21。Claude Code 安装：`~/.claude/skills/aris`（单入口 `/aris`）；
  DeepSeek Harness 安装：`dsh-aris-panel` 的技能语料（`$ARIS_REPO/skills`）。
- `ARIS(<skill>, <args>)` 按当前 harness 的原生方式调用；具体见上方表格。
- 辅助脚本按 `$ARIS_REPO/skills/<name>` → `$HOME/.agents/skills/<name>` →
  `$HOME/.claude/skills/<name>` → `$HOME/.dsh/plugins/dsh-aris-panel/skills/<name>` 依次解析。
- `_refine/`、`_verify-*` 目录始终位于研究项目根下，不写入 ARIS 安装目录。
