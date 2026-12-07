# ARIS for Antigravity (`agy-aris-plugin`)

将上游科研全流程工作流系统 [ARIS (`Auto-claude-code-research-in-sleep`)](https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep) 与伴生技能 [`human-in-loop-refine`](companion-skills/human-in-loop-refine/SKILL.md)、[`verify-manager`](companion-skills/verify-manager/SKILL.md) 完整集成至 **Google Antigravity**，并在侧边栏与辅助面板提供对齐 Codex Workbench 设计的 **交互式 ARIS 命令组装工作台**（共 **89 个技能**：87 个上游内置技能 + 2 个本地扩展技能）。

---

## 核心特性

1. **侧边栏 & 辅助面板原生 MCP App 工作台（`aris_workbench_panel`）**
   - 完整对齐 Codex Workbench `picker.jsx-source` 的 **14 张功能全景卡片**（`W1`–`W7` 主线、`审计链`、`研究记忆`、`人在环路修订`、`隔离想法验证`、`M 工作流优化`、`全部技能`）。
   - **审稿路由 × 审稿模型动态下拉联动**：切换 `审稿路由`（`codex` / `claude-code` / `antigravity` / `grok`）时，自动从本机配置、模型缓存及 Antigravity Language Server Live RPC（`GetUserStatus`）检索可用模型，填充为可选择下拉框并支持自定义模型 ID。
   - **Keyed VNode DOM 调和器**：避免状态更新时重建 `<input>` / `<select>` / `<textarea>` 导致输入焦点丢失。
   - **一键复制与直发对话**：生成规范化工作流提示词、`ARIS_REPO` 环境变量与隔离上下文指引。

2. **完整科研全生命周期技能体系（87 + 2 = 89）**
   - 同步上游 PR `#507` 全部 **87 个内置子技能**（含免 Key 检索 `keenable-search`、全文抓取 `firecrawl-search`、去机械配额精炼规范等）。
   - 内置 `bin/python3.cmd`（解决 Windows Store `python3.exe` 占位符拦截）与修补后的 `scripts/aris.py`（通过 `shutil.which` 解析 `HOME/bin` 兼容层）。

3. **双伴生隔离技能无缝适配（`human-in-loop-refine` & `verify-manager`）**
   - 保留 `.compat-baseline.json` 兼容基线，同时提供 `references/antigravity.md`、`references/codex.md` 与内置 `bin/skill_context.py`，确保文献借鉴、小规模验证、跨家族审稿透传全过程 **主线只读**。

---

## 快速复刻安装（新设备一键部署）

### Windows（PowerShell 7 / Windows PowerShell）

```powershell
git clone https://github.com/Vithrive/agy-aris-plugin.git
cd agy-aris-plugin
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

> 若新设备处于代理环境导致 `git clone` 上游仓库 TLS 握手中断，`install.ps1` 会自动启用 **GitHub REST API + `raw.githubusercontent.com` Keep-Alive 增量同步（逐文件 Git Blob SHA-1 校验）**，无需手动干预。

### macOS / Linux（Bash）

```bash
git clone https://github.com/Vithrive/agy-aris-plugin.git
cd agy-aris-plugin
chmod +x install.sh
./install.sh
```

安装脚本支持的参数（可选）：
- `-GpuPython <path>` / `--gpu-python <path>`：指定用于实验阶段的 GPU Python 解释器路径（默认自动继承当前 `python`）。
- `-SkipUpstreamPull` / `--skip-upstream-pull`：仅刷新本地插件与覆盖层，不联网拉取上游更新。

---

## 目录结构

```text
agy-aris-plugin/
├── README.md                         # 总览与快速复刻指南
├── install.ps1                       # Windows 一键安装与同步脚本
├── install.sh                        # macOS / Linux 一键安装与同步脚本
├── docs/
│   ├── ARCHITECTURE.md               # 架构设计、UI/MCP 机制与 Windows 踩坑解析
│   └── MANUAL_INSTALL.md             # 分步手工安装与逐项验收手册
├── plugin/                           # Antigravity 插件主体 (~/.gemini/config/plugins/aris)
│   ├── plugin.json
│   ├── mcp_config.template.json
│   ├── README.md
│   ├── assets/logo.svg
│   ├── bin/
│   │   ├── aris_server.py            # stdio JSON-RPC 2.0 MCP Server + 动态模型发现
│   │   └── skill_context.py          # 隔离上下文与 reviewer.json 制备器
│   ├── ui_src/
│   │   ├── package.json
│   │   ├── aris.ts                   # 对齐 Codex 的 MCP App 工作台前端源码
│   │   └── build.mjs                 # esbuild 打包脚本（嵌入目录与默认模型列表）
│   └── ui/
│       └── aris_app.html             # 预编译单文件兜底视图（无 Node 环境也可直接运行）
├── aris-overlay/                     # 覆盖/增强上游 ARIS 根目录的文件
│   ├── SKILL.md                      # 87 子技能统一入口与平台约束
│   ├── bin/python3.cmd.template      # Windows python3 占位绕过 shim
│   └── scripts/aris.py               # 修补 _probe/PATH 的路由与 doctor 工具
└── companion-skills/                 # 已适配 Antigravity 与 Codex 的伴生隔离技能
    ├── human-in-loop-refine/         # _refine/ 人在环路修订（含 antigravity.md / codex.md）
    └── verify-manager/               # _verify- 隔离实验空间（含 antigravity.md / codex.md）
```

---

## 安装后验证清单

1. **命令行环境自检**：
   ```bash
   python ~/.agents/skills/aris/scripts/aris.py doctor
   # 预期输出：子技能数量 — 87 个 / 10 组，结果：0 个失败，0 个警告。
   ```
2. **重启或重载 Antigravity**：
   - 在插件管理器 / 侧边栏可以看到 **ARIS** 插件（含 `aris`、`human-in-loop-refine`、`verify-manager` 3 个顶级技能单元）；
   - 点击辅助面板 `+` 或工具入口 **ARIS**，打开交互式工作台：确认共显示 **89 个技能**，切换 `审稿路由` 时 `审稿模型` 下拉框自动刷新，点击「复制命令」可完整复制。
3. **测试隔离联动脚本**：
   ```bash
   python ~/.agents/skills/human-in-loop-refine/scripts/test_refine_round.py
   python ~/.agents/skills/verify-manager/scripts/test_verify_space.py
   ```
