# 手动安装与逐项故障排查指南

如果目标设备无法运行 `install.ps1` / `install.sh`（或需要定制某个路径），请按以下步骤手动完成复刻。

---

## 第一步：获取并配置上游 ARIS 仓库

```bash
git clone https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep.git ~/.agents/skills/aris
```

1. **应用覆盖层**：将本仓库 `aris-overlay/SKILL.md` 与 `aris-overlay/scripts/aris.py` 复制到 `~/.agents/skills/aris/` 对应位置。
2. **（仅 Windows）创建 `python3.cmd` 兼容垫片**：在 `~/.agents/skills/aris/bin/python3.cmd` 写入：
   ```bat
   @echo off
   @"C:\Path\To\Your\python.exe" %*
   ```
3. **禁用 `.claude-plugin`（避免被 Claude 误识别）**：将 `~/.agents/skills/aris/.claude-plugin` 重命名为 `.claude-plugin.disabled`。
4. **写入全局指针并生成目录**：
   ```bash
   python ~/.agents/skills/aris/scripts/aris.py pointer
   python ~/.agents/skills/aris/scripts/aris.py catalog --write
   python ~/.agents/skills/aris/scripts/aris.py doctor
   ```

---

## 第二步：安装伴生技能 `human-in-loop-refine` 与 `verify-manager`

1. 将本仓库 `companion-skills/human-in-loop-refine` 与 `companion-skills/verify-manager` 复制到 `~/.agents/skills/`。
2. 创建全局技能链接（确保 Antigravity 与 Claude Code 都能发现）：
   - **Windows PowerShell**：
     ```powershell
     New-Item -ItemType Junction -Path "$HOME\.gemini\config\skills\aris" -Target "$HOME\.agents\skills\aris" -Force
     New-Item -ItemType Junction -Path "$HOME\.gemini\config\skills\human-in-loop-refine" -Target "$HOME\.agents\skills\human-in-loop-refine" -Force
     New-Item -ItemType Junction -Path "$HOME\.gemini\config\skills\verify-manager" -Target "$HOME\.agents\skills\verify-manager" -Force
     ```
   - **macOS / Linux**：
     ```bash
     ln -sfn ~/.agents/skills/aris ~/.gemini/config/skills/aris
     ln -sfn ~/.agents/skills/human-in-loop-refine ~/.gemini/config/skills/human-in-loop-refine
     ln -sfn ~/.agents/skills/verify-manager ~/.gemini/config/skills/verify-manager
     ```

---

## 第三步：安装并配置 Antigravity `ARIS` 插件

1. 复制 `plugin/` 全部内容至 `~/.gemini/config/plugins/aris/`。
2. 生成 `~/.gemini/config/plugins/aris/mcp_config.json`：
   ```json
   {
     "mcpServers": {
       "workbench": {
         "command": "<你的 python 3.10+ 绝对路径>",
         "args": ["-u", "${PLUGIN_ROOT}/bin/aris_server.py"],
         "env": {
           "PYTHONUTF8": "1",
           "ARIS_GPU_PYTHON": "<可选：GPU 训练所用 Python 路径>"
         }
       }
     }
   }
   ```
3. **复制真实技能目录到插件 `skills/` 子目录**（**切勿使用符号链接/Junction**）：
   - 将 `~/.agents/skills/aris`、`~/.agents/skills/human-in-loop-refine`、`~/.agents/skills/verify-manager` 完整复制到 `~/.gemini/config/plugins/aris/skills/`。
4. **编译前端工作台 UI**：
   ```bash
   cd ~/.gemini/config/plugins/aris/ui_src
   npm install
   node build.mjs
   ```
   > 若目标机未安装 Node.js / npm，仓库内 `plugin/ui/aris_app.html` 已预编译并可直接使用；面板初始化完成 `app.connect()` 后会自动通过 `app_aris_catalog` 刷新当前机器的真实路径与模型列表。

---

## 常见问题排查

- **插件列表显示已安装但内部 `skills` 为空**：检查 `~/.gemini/config/plugins/aris/skills/` 下面是否为真实实体文件夹而非 Junction/Symlink。
- **侧边栏 MCP 无法启动**：检查 `mcp_config.json` 中的 Python 路径是否存在且版本 ≥ 3.10；在终端手工执行 `python -u ~/.gemini/config/plugins/aris/bin/aris_server.py` 后输入 `{"jsonrpc":"2.0","id":1,"method":"tools/list"}` 验证输出。
- **GitHub 克隆/拉取报 `TLS connect error: unexpected eof`**：可使用本仓库 `install.ps1`（内置 GitHub API + `raw.githubusercontent.com` 逐文件 SHA-1 校验下载回退）。
