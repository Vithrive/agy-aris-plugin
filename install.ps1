[CmdletBinding()]
param(
    [string]$GpuPython = "",
    [switch]$SkipUpstreamPull
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$HomeDir = $HOME
$AgentsSkills = Join-Path $HomeDir ".agents\skills"
$AgentsAris = Join-Path $AgentsSkills "aris"
$ClaudeSkills = Join-Path $HomeDir ".claude\skills"
$GeminiSkills = Join-Path $HomeDir ".gemini\config\skills"
$PluginRoot = Join-Path $HomeDir ".gemini\config\plugins\aris"
$UpstreamRepoUrl = "https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep.git"

function Resolve-PythonExe {
    foreach ($cand in @("python", "py")) {
        $cmd = Get-Command $cand -ErrorAction SilentlyContinue
        if ($cmd) {
            if ($cand -eq "py") {
                $p = (& py -3 -c "import sys; print(sys.executable)" 2>$null)
            } else {
                $p = (& $cmd.Source -c "import sys; assert sys.version_info >= (3,10); print(sys.executable)" 2>$null)
            }
            if ($LASTEXITCODE -eq 0 -and $p) { return $p.Trim() }
        }
    }
    throw "未找到 Python 3.10+，请先安装 Python 3.10 及以上版本并确保 python 在 PATH 中。"
}

function Ensure-Junction([string]$LinkPath, [string]$TargetPath) {
    $parent = Split-Path -Parent $LinkPath
    New-Item -ItemType Directory -Force -Path $parent | Out-Null
    if (Test-Path $LinkPath) {
        $item = Get-Item $LinkPath -Force
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            Remove-Item -Force $LinkPath
        } else {
            Write-Host "[WARN] $LinkPath 已存在真实目录，保留现状（跳过覆盖为联接）。" -ForegroundColor Yellow
            return
        }
    }
    New-Item -ItemType Junction -Path $LinkPath -Target $TargetPath | Out-Null
}

function Sync-UpstreamViaApi([string]$TargetDir, [string]$BaseSha = "") {
    Write-Host "[INFO] 使用 GitHub REST API + raw.githubusercontent.com 同步上游（含 Git Blob SHA-1 校验）..." -ForegroundColor Cyan
    $pyCode = @'
import hashlib, http.client, json, ssl, sys, time, urllib.parse, urllib.request
from pathlib import Path

target_dir = Path(sys.argv[1])
base_sha = sys.argv[2] if len(sys.argv) > 2 else ""
headers = {"User-Agent": "ARIS-Installer/1.0"}

def gh_json(url):
    req = urllib.request.Request(url, headers={**headers, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))

def blob_sha(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest()

repo_info = gh_json("https://api.github.com/repos/wanshuiyin/auto-claude-code-research-in-sleep")
branch = repo_info.get("default_branch", "main")
head_info = gh_json(f"https://api.github.com/repos/wanshuiyin/auto-claude-code-research-in-sleep/commits/{branch}")
target_sha = head_info["sha"]

if base_sha and base_sha != target_sha:
    cmp_data = gh_json(f"https://api.github.com/repos/wanshuiyin/auto-claude-code-research-in-sleep/compare/{base_sha}...{target_sha}")
    items = [(f["filename"], f.get("sha"), f["status"], f.get("previous_filename")) for f in cmp_data.get("files", [])]
else:
    tree_data = gh_json(f"https://api.github.com/repos/wanshuiyin/auto-claude-code-research-in-sleep/git/trees/{target_sha}?recursive=1")
    items = [(t["path"], t["sha"], "added", None) for t in tree_data.get("tree", []) if t.get("type") == "blob"]

for fn, _, st, prev in items:
    if st == "removed" or (st == "renamed" and prev):
        p = target_dir / (prev if st == "renamed" else fn)
        if p.exists():
            p.unlink()

ctx = ssl.create_default_context()
conn = None
def get_conn():
    global conn
    if conn is None:
        conn = http.client.HTTPSConnection("raw.githubusercontent.com", timeout=25, context=ctx)
    return conn

synced = 0
for fn, exp_sha, st, _ in items:
    if st == "removed":
        continue
    dest = target_dir / fn
    if dest.is_file() and exp_sha and blob_sha(dest.read_bytes()) == exp_sha:
        continue
    quoted = "/".join(urllib.parse.quote(s) for s in fn.split("/"))
    path = f"/wanshuiyin/Auto-claude-code-research-in-sleep/{target_sha}/{quoted}"
    data = None
    for attempt in range(5):
        try:
            c = get_conn()
            c.request("GET", path, headers={**headers, "Connection": "keep-alive"})
            resp = c.getresponse()
            body = resp.read()
            if resp.status == 200 and (not exp_sha or blob_sha(body) == exp_sha):
                data = body
                break
            conn.close(); conn = None
        except Exception:
            if conn:
                try: conn.close()
                except Exception: pass
            conn = None
            time.sleep(0.8 * (attempt + 1))
    if data is None:
        raise RuntimeError(f"Failed downloading {fn}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    synced += 1
if conn:
    conn.close()
print(f"Synced {synced} files at upstream commit {target_sha[:8]}")
'@
    $pyCode | & $script:PythonExe - $TargetDir $BaseSha
    if ($LASTEXITCODE -ne 0) { throw "GitHub API 回退同步失败。" }
}

Write-Host "=== 1/6 检查运行环境 ===" -ForegroundColor Green
$script:PythonExe = Resolve-PythonExe
Write-Host "Python: $script:PythonExe"
if (-not $GpuPython) { $GpuPython = $script:PythonExe }

New-Item -ItemType Directory -Force -Path $AgentsSkills, $GeminiSkills, $PluginRoot | Out-Null

Write-Host "=== 2/6 安装 / 更新上游 ARIS ($AgentsAris) ===" -ForegroundColor Green
if (-not $SkipUpstreamPull) {
    if (-not (Test-Path (Join-Path $AgentsAris ".git"))) {
        if (-not (Test-Path (Join-Path $AgentsAris "skills"))) {
            $cloned = $false
            if (Get-Command git -ErrorAction SilentlyContinue) {
                & git clone --depth 1 $UpstreamRepoUrl $AgentsAris 2>$null
                if ($LASTEXITCODE -eq 0) { $cloned = $true }
            }
            if (-not $cloned) {
                New-Item -ItemType Directory -Force -Path $AgentsAris | Out-Null
                Sync-UpstreamViaApi -TargetDir $AgentsAris
            }
        }
    } else {
        $dotPlugin = Join-Path $AgentsAris ".claude-plugin"
        if (Test-Path $dotPlugin) {
            & git -C $AgentsAris checkout -- .claude-plugin 2>$null | Out-Null
        }
        $headSha = (& git -C $AgentsAris rev-parse HEAD 2>$null).Trim()
        & git -C $AgentsAris fetch origin main 2>$null
        if ($LASTEXITCODE -eq 0) {
            & git -C $AgentsAris merge --ff-only origin/main
        } else {
            Sync-UpstreamViaApi -TargetDir $AgentsAris -BaseSha $headSha
        }
    }
}

# 禁用 .claude-plugin 以防被宿主误识为未注册插件
$cpDir = Join-Path $AgentsAris ".claude-plugin"
$cpDisabled = Join-Path $AgentsAris ".claude-plugin.disabled"
if (Test-Path $cpDir) {
    if (-not (Test-Path $cpDisabled)) { New-Item -ItemType Directory -Force -Path $cpDisabled | Out-Null }
    Get-ChildItem $cpDir -File -ErrorAction SilentlyContinue | ForEach-Object {
        Move-Item -Force $_.FullName (Join-Path $cpDisabled $_.Name)
    }
    if (-not (Get-ChildItem $cpDir -ErrorAction SilentlyContinue)) { Remove-Item -Force $cpDir }
}

Write-Host "=== 3/6 应用覆盖层与 Windows python3 兼容层 ===" -ForegroundColor Green
$OverlayRoot = Join-Path $RepoRoot "aris-overlay"
Copy-Item -Force (Join-Path $OverlayRoot "SKILL.md") (Join-Path $AgentsAris "SKILL.md")
New-Item -ItemType Directory -Force -Path (Join-Path $AgentsAris "scripts"), (Join-Path $AgentsAris "bin") | Out-Null
Copy-Item -Force (Join-Path $OverlayRoot "scripts\aris.py") (Join-Path $AgentsAris "scripts\aris.py")
$shimTpl = Get-Content -Raw -Encoding UTF8 (Join-Path $OverlayRoot "bin\python3.cmd.template")
$shimContent = $shimTpl.Replace("{{PYTHON_EXE}}", $script:PythonExe)
[IO.File]::WriteAllText((Join-Path $AgentsAris "bin\python3.cmd"), $shimContent, [Text.Encoding]::ASCII)

& $script:PythonExe (Join-Path $AgentsAris "scripts\aris.py") pointer
& $script:PythonExe (Join-Path $AgentsAris "scripts\aris.py") catalog --write

Write-Host "=== 4/6 安装并适配伴生技能 ===" -ForegroundColor Green
$CompRoot = Join-Path $RepoRoot "companion-skills"
foreach ($sk in @("human-in-loop-refine", "verify-manager")) {
    $src = Join-Path $CompRoot $sk
    $dst = Join-Path $AgentsSkills $sk
    & robocopy $src $dst /MIR /XD __pycache__ .pytest_cache /NFL /NDL /NJH /NJS /NC /NS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "复制 $sk 失败 ($LASTEXITCODE)" }
}

Write-Host "=== 5/6 部署 Antigravity ARIS 插件 ===" -ForegroundColor Green
foreach ($sub in @("assets", "bin", "ui_src", "ui")) {
    $src = Join-Path $RepoRoot "plugin\$sub"
    $dst = Join-Path $PluginRoot $sub
    & robocopy $src $dst /MIR /XD __pycache__ node_modules /NFL /NDL /NJH /NJS /NC /NS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "复制 plugin/$sub 失败 ($LASTEXITCODE)" }
}
Copy-Item -Force (Join-Path $RepoRoot "plugin\plugin.json") (Join-Path $PluginRoot "plugin.json")
Copy-Item -Force (Join-Path $RepoRoot "plugin\README.md") (Join-Path $PluginRoot "README.md")

$mcpTpl = Get-Content -Raw -Encoding UTF8 (Join-Path $RepoRoot "plugin\mcp_config.template.json")
$mcpOut = $mcpTpl.Replace("{{PYTHON_EXE}}", $script:PythonExe.Replace("\", "\\")).Replace("{{GPU_PYTHON}}", $GpuPython.Replace("\", "/"))
[IO.File]::WriteAllText((Join-Path $PluginRoot "mcp_config.json"), $mcpOut, [Text.UTF8Encoding]::new($false))

# 复制真实目录副本到插件 skills/（Antigravity GetAllPlugins 不索引 Junction）
$PluginSkills = Join-Path $PluginRoot "skills"
New-Item -ItemType Directory -Force -Path $PluginSkills | Out-Null
foreach ($sk in @("aris", "human-in-loop-refine", "verify-manager")) {
    & robocopy (Join-Path $AgentsSkills $sk) (Join-Path $PluginSkills $sk) /MIR /XD .git __pycache__ .pytest_cache /NFL /NDL /NJH /NJS /NC /NS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "镜像 plugin/skills/$sk 失败 ($LASTEXITCODE)" }
}

# 构建或刷新 UI
$NodeCmd = Get-Command node -ErrorAction SilentlyContinue
$NpmCmd = Get-Command npm -ErrorAction SilentlyContinue
$UiSrc = Join-Path $PluginRoot "ui_src"
$BridgeModules = Join-Path $HomeDir ".gemini\config\mcp-servers\codex-agy-bridge\ui_src\node_modules"
if ($NodeCmd -and ((Test-Path (Join-Path $UiSrc "node_modules\esbuild")) -or (Test-Path (Join-Path $BridgeModules "esbuild")) -or $NpmCmd)) {
    if (-not (Test-Path (Join-Path $UiSrc "node_modules\esbuild")) -and -not (Test-Path (Join-Path $BridgeModules "esbuild")) -and $NpmCmd) {
        Push-Location $UiSrc
        try { & npm install --no-audit --no-fund } finally { Pop-Location }
    }
    $env:ARIS_GPU_PYTHON = $GpuPython
    & node (Join-Path $UiSrc "build.mjs")
    if ($LASTEXITCODE -ne 0) { Write-Host "[WARN] 前端构建失败，回退使用预编译 ui/aris_app.html。" -ForegroundColor Yellow }
} else {
    Write-Host "[INFO] 未检测到 Node.js / esbuild，已使用仓库预编译 ui/aris_app.html（运行时将通过 MCP 自动注入本机路径）。" -ForegroundColor Cyan
}

Write-Host "=== 6/6 建立全局技能联接与自检 ===" -ForegroundColor Green
foreach ($sk in @("aris", "human-in-loop-refine", "verify-manager")) {
    Ensure-Junction -LinkPath (Join-Path $GeminiSkills $sk) -TargetPath (Join-Path $AgentsSkills $sk)
    if (Test-Path (Join-Path $HomeDir ".claude")) {
        Ensure-Junction -LinkPath (Join-Path $ClaudeSkills $sk) -TargetPath (Join-Path $AgentsSkills $sk)
    }
}

& $script:PythonExe (Join-Path $AgentsAris "scripts\aris.py") doctor
Write-Host "`n安装完成！请重启或刷新 Antigravity 插件列表，即可在侧边栏使用 ARIS 工作台（89 个技能）。" -ForegroundColor Green
