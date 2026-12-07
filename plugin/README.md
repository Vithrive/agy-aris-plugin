# ARIS — Auto-Research-In-Sleep for Antigravity

ARIS 是一个覆盖科研全生命周期的自动化工作流与技能系统（87 个上游子技能 + `human-in-loop-refine` + `verify-manager`），并在 Antigravity 侧边栏与辅助面板提供与 Codex 工作台对齐的交互式命令组装器。

## 包含内容

### 交互式工作台（Sidebar / Aux Pane）
- **工具入口**：`aris_workbench_panel`（侧边栏与辅助面板 `+` 菜单均显示为 **ARIS**）
- **功能全景卡片**：
  - 工作流入口：`W1 想法发现`、`W1.5 实验桥接`、`W2 自动科研循环`、`W3 论文写作`、`W4 回复审稿意见`、`W5 改投`、`W6 会议报告`、`W7 理论证明`
  - 特色集合与目录：`审计链`、`研究记忆`、`人在环路修订`、`隔离想法验证`、`M 工作流优化`、`全部技能`
- **完整参数 Schema 与约束校验**：与 Codex Workbench (`picker.jsx-source`) 保持一致，支持一键复制命令或直接发送到当前对话。

### 捆绑技能
- `aris`：87 个 ARIS 子技能统一入口与路由
- `human-in-loop-refine`：人在环路方案修订（`_refine/` 隔离目录）
- `verify-manager`：隔离想法验证空间（`_verify-` 平行目录）
