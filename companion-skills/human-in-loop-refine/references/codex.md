# Codex 专用适配

本文件仅用于 Codex。Claude Code 和 DeepSeek Harness 沿用 SKILL.md 原有调用协议、脚本和目录规则。

## 入口与环境

- 两个本地技能通过 Codex 的技能调用或读取其 SKILL.md 执行；不调用不存在的 Claude Skill 工具。
- ARIS 子技能统一读取 `$ARIS_REPO/skills/skills-codex/<name>/SKILL.md`（若仅在主包存在则回退 `$ARIS_REPO/skills/<name>/SKILL.md`）。优先使用调用中指定的 ARIS_REPO，其次使用现有环境变量与 `~/.aris/repo`（当前指向 `~/.agents/skills/aris`），再回退 `~/.claude/skills/aris`。子技能继续使用同级目录和该包的 shared-references，并支持上游新增的 `keenable-search`、`firecrawl-search` 检索技能及无固定配额精炼规范。
- RR、VS 脚本定位到当前所读本地技能目录下的 scripts。给 RR 和 VS 的 --root 始终是研究项目根。
- Windows 的辅助脚本使用 python。本机 GPU 实验使用 `$ARIS_GPU_PYTHON（默认 python）`，远程或云端使用对应后端环境。传给子任务的环境变量必须在每个新 shell 中重新设置。
- 工作台的 reviewer、reviewer-model、算力限制必须随修订、验证和最终主线交接继续传递。未显式指定审稿路由时遵循项目 .aris/reviewer.json 与上游默认值。无显式模型选择时不增加模型参数。
- 需要 Claude 路由时使用 claude-review MCP。规划咨询遵循全局 Claude CLI 默认模型与 Max 约定，写作咨询遵循 Gemini High 约定；调用失败如实记录，不能以咨询代替正式审稿。

## 隔离子技能

RR new / VS new 建好状态后，每次调用 ARIS 子技能先运行：

```powershell
python '~/.codex/workbench/aris/skill_context.py' --project '<研究项目根>' --mode refine --id r01 --skill research-review --reviewer claude-code
# 独立验证使用 --mode verify --id <slug>，不要使用 r01 代替验证 slug。
# --reviewer 仅在本轮有明确选择时传；--model 同理。
```

该脚本只准备上下文，不执行研究、不批准落地。结果必须成功返回后才执行子技能：
- 子技能、实验进程和审稿工具的 cwd 都取返回的 cwd。RR/VS 自己仍使用真实项目根。
- refine 的子技能目录在 `_refine/<round>/aris/`；verify 的子技能目录在 `_verify-pilot/<slug>/aris/`。ARIS 默认产生的 idea-stage、refine-logs、review-stage、paper、research-wiki、.aris/traces 等均落在这个隔离 cwd 下。
- 论文下载、转换、图表、代码、环境缓存与日志全部指定在隔离目录。主线材料只读引用绝对路径，或复制到隔离目录后再修改。
- 脚本在隔离 cwd 内写入本轮选中的 .aris/reviewer.json，后续嵌套子技能从该 cwd 解析，保留真实 reviewer/model/effort。设置 env 中的 ARIS_REPO，实验使用给定 GPU Python。
- 调用前核对每个绝对输出路径位于返回的 output_root 下；发现指向主线的输出配置，先改成隔离路径。拒绝通过符号链接或 junction 把隔离目录指向主线。
- 若子技能要求写死的主线绝对路径且无法重定向，停止该子调用并报告冲突，不放宽主线只读规则。
- 每个子调用前后用 RR check / VS check 检查主线变动；若发现变动，停止后续实验和落地，报告具体路径。辅助脚本提供路径校验和状态检查，不构成操作系统写入沙箱。

## 文献方法借鉴的路由

- 没有论文稿或正式 ARIS 产物时，用用户原话与当前研究记录建立 INPUTS.md 中的研究基准，再按 SKILL.md 提炼和适配方法，不要求先创建主线论文文件。
- 选定方法需要精炼用 research-refine；方法与实验计划一并调整用 research-refine-pipeline；多个候选的生成和排序才按需用 idea-creator 的相应阶段。先通过本适配准备 refine 隔离 cwd，传入主线、论文笔记、研究约束和停止阶段。
- 候选生成不授权 idea-creator 内置 pilot 或其他实验；需验证的迁移效果仍通过 RR 队列交给 verify-manager。用户只要借鉴方法时不自动调用 idea-discovery 或论文写作技能。
- 真正落地仍需已获得的用户确认，再用真实项目 cwd 交回对应 ARIS 主线；Claude 咨询和正式审稿路由沿用上文约定。

## 结论回流与交接

- 新建或续做时先按 SKILL.md 回顾 INPUTS.md 中的本轮主线。委派外部 CLI、verify-manager 或 ARIS 子技能时，显式传入主线摘要、对应实验的对齐条目、用户原话及材料路径；必要时把 INPUTS.md、REVISION.md 加入统一 CLI 封装的 RequiredFile，不能假定自动继承 Codex 对话。涉及研究思路或方法调整时按全局约定优先咨询 Claude，主题回顾本身不强制每次另起模型咨询。
- refine 调 verify-manager 前必须通过 RR queue <round> --change <C编号>，仅使用 execution_queue；deferred（暂存）、unscheduled（未安排）及仅在 waiting 中跟踪的已有验证不能新建任务。安排变化后按 SKILL.md 重新审阅，不用无人值守参数绕过。
- refine 调 verify-manager 时原样传入本轮 reviewer、可选 model、GPU 环境和算力约束；VS new 的 --source 为 refine <round> <C编号>。REVISION.md 保留 ｜安排：待执行 并记录 ｜验证：<slug>，RR check 读取真实 VS STATUS.json。
- VS conclude、VS promote 和 RR land 继续沿用现有门槛。supported、自评结论或只创建 PROMOTION.md 都不会自动批准主线落地。
- 只有用户已授权落地后，主线 ARIS 子技能才改用真实项目 cwd；传入批准的 REVISION.md / PROMOTION.md 以及本轮审稿与算力约束，重新执行主线的实验与审稿门。不得把隔离目录中的阶段状态直接当作主线验收。
- 无人值守参数不替代尚未获得的落地或预算批准；会话已有的明确授权仍按 SKILL.md 规则沿用。
