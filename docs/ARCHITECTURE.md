# 架构设计与关键工程细节说明

本文档记录在 Google Antigravity 中复刻 ARIS（Auto-Research-In-Sleep）与 Codex Workbench 交互式插件时踩过的关键约束与最终工程方案，便于后续维护与二次定制。

---

## 1. 系统整体拓扑

```text
~/.agents/skills/aris/                 <── 全局权威 ARIS 仓库（~/.aris/repo 指向此处）
├── skills/<87 skills>/SKILL.md
├── skills/skills-codex/<87 skills>/SKILL.md
├── bin/python3.cmd                    <── Windows python3 兼容垫片
└── scripts/aris.py                    <── 统一路由、目录生成、doctor 自检

~/.agents/skills/human-in-loop-refine/ <── 伴生修订技能（含 references/antigravity.md & codex.md）
~/.agents/skills/verify-manager/       <── 伴生验证技能（含 references/antigravity.md & codex.md）

~/.gemini/config/skills/               <── Antigravity 全局技能目录
├── aris               ──(Junction/Symlink)──> ~/.agents/skills/aris
├── human-in-loop-refine ─(Junction/Symlink)─> ~/.agents/skills/human-in-loop-refine
└── verify-manager     ──(Junction/Symlink)──> ~/.agents/skills/verify-manager

~/.gemini/config/plugins/aris/         <── Antigravity 侧边栏插件目录
├── plugin.json                        <── 插件元信息与图标
├── mcp_config.json                    <── 启动 bin/aris_server.py（MCP 服务命名空间 aris_workbench）
├── bin/aris_server.py                 <── MCP App 服务（ui://aris/workbench.html + 模型发现）
├── bin/skill_context.py               <── 隔离子技能 cwd 与 .aris/reviewer.json 制备器
├── ui/aris_app.html                   <── esbuild 打包的单文件交互式 UI
└── skills/                            <── ⚠️ 必须为真实目录副本（不可用 Junction/Symlink！）
    ├── aris/
    ├── human-in-loop-refine/
    └── verify-manager/
```

---

## 2. 六个关键设计细节与避坑解析

### 2.1 Antigravity `GetAllPlugins` 不追踪插件内部的符号链接 / Junction
- **现象**：将 `~/.gemini/config/plugins/aris/skills/*` 设为目录联接（Junction）时，插件虽加载成功，但 Antigravity Language Server 返回的 `skills` 列表为空 `[]`。
- **方案**：`~/.gemini/config/skills/*` 可以使用 Junction 保持单一事实源，而 **`plugins/aris/skills/*` 必须保留真实目录副本**（在 `install.ps1` 中通过 `robocopy /MIR` 同步，在 `install.sh` 中通过 `rsync` / `cp -a` 同步）。

### 2.2 Windows Store `python3.exe` 占位符拦截
- **现象**：Windows 默认 `PATH` 中 `%LOCALAPPDATA%\Microsoft\WindowsApps\python3.exe` 会截获所有 `python3` 调用并返回退出码 `9009`，导致 ARIS 内嵌的 bash 文档块及 `aris.py doctor` 失败。
- **方案**：
  1. 在 `$ARIS_HOME/bin/python3.cmd` 写入 `@"<实际 python.exe 路径>" %*`；
  2. 修补 `scripts/aris.py` 中的 `_probe()` 与 `cmd_doctor()`：优先按 `env["PATH"]` 中的 `shutil.which` 探测，并将 `HOME/bin` 置于 `PATH` 最前方。

### 2.3 Claude Code 目录下的 `.claude-plugin` 冲突
- **现象**：上游仓库自带 `.claude-plugin/marketplace.json` 与 `plugin.json`。若原样保存在 `~/.claude/skills/aris/` 或 `~/.agents/skills/aris/` 中，部分宿主会将其误判为未注册的独立插件市场，导致 `/aris` 技能加载异常。
- **方案**：安装脚本在同步后自动将其移至 `.claude-plugin.disabled/`（保留文件备份但取消 `.claude-plugin/` 激活），同时支持后续合并上游更新前临时恢复。

### 2.4 审稿路由与审稿模型的四路动态发现（`aris_server.py`）
面板中选中 `审稿路由` 时，右侧 `审稿模型（可选）` 会联动刷新：
- **`codex`**：依次扫描 `~/.codex/models_cache.json`、`models_cache.codex_work_desktop.json`、`cc-switch-model-catalog.json` 并叠加 `gpt-6-astra` 等默认回退列表。
- **`claude-code`**：扫描 `~/.claude/settings.json`、`~/.codex/workbench/claude-review/routing.json`、`model-compat.json`、`cc-switch-model-catalog.json` 与 CLI 别名。
- **`antigravity`**：优先通过环境变量 `ANTIGRAVITY_LS_ADDRESS` + `ANTIGRAVITY_CSRF_TOKEN` 请求本机 Antigravity Language Server 的 `GetUserStatus` RPC，提取 `cascadeModelConfigData.clientModelConfigs` 实时可用模型，再叠加 `agy models` 与内置回退表。
- **`grok`**：扫描 `~/.grok/models_cache.json` 与 `~/.grok/config.toml`（注意：**绝不交互式执行**无参数的 `grok models` 以免进程挂起）。

### 2.5 轻量 Keyed DOM 调和器焦点保持（`aris.ts`）
- **现象**：早期 `createVNode` 未对无显式 `key` 的子节点赋位置键，`patchSlot` 在包含带 `key` 兄弟节点的父容器中会回退为重建节点，导致在 `<input>` 搜索/输入任务或切换 `<select>` 时失去键盘焦点。
- **方案**：在 `createVNode` 中为无 `key` 子节点统一分配位置键 `__pos_${i}`，确保全量重绘下 `<input>` / `<select>` / `<textarea>` DOM 实例稳定复用。

### 2.6 伴生技能兼容性基线（`.compat-baseline.json`）
- **`human-in-loop-refine`** 与 **`verify-manager`** 在 `SKILL.md` 中严格隔离了 `## Codex 与工作台适配` 与 `## 在 Claude Code 与 DeepSeek Harness 中使用` 之间的适配段落，使得新增 Antigravity 适配后依然保持原有宿主协议区块 SHA-256 哈希零变化，并共享插件 `bin/skill_context.py` 制备 `_refine/<round>/aris/` 或 `_verify-pilot/<slug>/aris/` 隔离目录。
