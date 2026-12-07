import fs from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { pathToFileURL } from "node:url";

const uiSrcDir = path.dirname(new URL(import.meta.url).pathname).replace(/^\/([A-Za-z]:)/, "$1");
const homeDir = process.env.USERPROFILE || process.env.HOME || "~";
const localModules = path.join(uiSrcDir, "node_modules");
const bridgeModules = path.join(homeDir, ".gemini", "config", "mcp-servers", "codex-agy-bridge", "ui_src", "node_modules");
const sharedNodeModules = fs.existsSync(path.join(localModules, "esbuild")) ? localModules : bridgeModules;
const { build } = await import(pathToFileURL(path.join(sharedNodeModules, "esbuild", "lib", "main.js")).href);

const pluginRoot = path.dirname(uiSrcDir);
const outDir = path.join(pluginRoot, "ui");
fs.mkdirSync(outDir, { recursive: true });

const portableBuild = process.env.ARIS_PORTABLE_BUILD === "1";
const arisCandidates = [
  path.join(homeDir, ".agents", "skills", "aris"),
  path.join(homeDir, ".claude", "skills", "aris"),
];
const arisRepo = arisCandidates.find((p) => fs.existsSync(path.join(p, "CATALOG.md"))) || arisCandidates[0];
const catalogPath = path.join(arisRepo, "CATALOG.md");
const catalogLines = fs.readFileSync(catalogPath, "utf8").split(/\r?\n/);

const catalog = [];
let stage = "其他";
for (const line of catalogLines) {
  const group = line.match(/^### (.+?) \(`[\w-]+`\)/);
  if (group) {
    stage = group[1];
    continue;
  }
  const row = line.match(/^\| \[`([\w-]+)`\]\(skills\/[^)]+\) \| ([^|]+)/);
  if (row) {
    catalog.push({ name: row[1], description: row[2].trim(), stage });
  }
}

for (const [name, description] of [
  ["human-in-loop-refine", "融入用户意见和参考论文，验证改动后交接主线"],
  ["verify-manager", "隔离验证想法，完成基线对照、结论与转正交接"],
]) {
  const entry = [
    path.join(homeDir, ".agents", "skills", name, "SKILL.md"),
    path.join(homeDir, ".claude", "skills", name, "SKILL.md"),
  ].find((p) => fs.existsSync(p)) || path.join(homeDir, ".agents", "skills", name, "SKILL.md");
  catalog.push({
    name,
    description,
    stage: "本地扩展",
    entry: (portableBuild ? `~/.agents/skills/${name}/SKILL.md` : entry.replace(/\\/g, "/")),
  });
}

// Discover reviewer models per route via aris_server.py so build-time & runtime stay identical
let reviewerModels = {
  codex: [{ id: "gpt-6-astra", label: "GPT-6-Astra（默认）" }],
  "claude-code": [{ id: "claude-opus-5-5", label: "Claude Opus 5.5（默认）" }],
  antigravity: [{ id: "gemini-4-argon-high", label: "Gemini 4 Argon (High)" }],
  grok: [{ id: "grok-4.7", label: "Grok 4.7（默认）" }],
};
if (!portableBuild)
try {
  const pyOut = execFileSync(
    "python",
    [
      "-c",
      `import json, importlib.util; s=importlib.util.spec_from_file_location('s', r'${path.join(pluginRoot, "bin", "aris_server.py")}'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); print(json.dumps(m.discover_reviewer_models(), ensure_ascii=False))`,
    ],
    { encoding: "utf8", timeout: 10000 }
  );
  reviewerModels = JSON.parse(pyOut.trim());
} catch (err) {
  console.warn("Warning: failed to load reviewerModels from aris_server.py:", err?.message || err);
}

const arisRepoPosix = portableBuild ? "~/.agents/skills/aris" : arisRepo.replace(/\\/g, "/");
const arisRootPosix = `${arisRepoPosix}/skills/skills-codex`;
const gpuPythonPosix = portableBuild ? "python" : (process.env.ARIS_GPU_PYTHON || (process.platform === "win32" ? "python" : "python3")).replace(/\\/g, "/");
const pluginBinPosix = portableBuild ? "~/.gemini/config/plugins/aris/bin" : path.join(pluginRoot, "bin").replace(/\\/g, "/");

const res = await build({
  entryPoints: [path.join(uiSrcDir, "aris.ts")],
  bundle: true,
  minify: true,
  format: "iife",
  write: false,
  target: ["es2022"],
  nodePaths: [sharedNodeModules],
  define: {
    __ARIS_CATALOG__: JSON.stringify(catalog),
    __ARIS_ROOT__: JSON.stringify(arisRootPosix),
    __ARIS_REPO_PATH__: JSON.stringify(arisRepoPosix),
    __GPU_PYTHON_PATH__: JSON.stringify(gpuPythonPosix),
    __ARIS_PLUGIN_BIN__: JSON.stringify(pluginBinPosix),
    __ARIS_REVIEWER_MODELS__: JSON.stringify(reviewerModels),
  },
});

const bundledJs = res.outputFiles[0].text.replace(/<\/script/gi, "<\\/script");

const html = `<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>ARIS · 科研工作流</title>
<style>
  :root { color-scheme: light dark; }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    padding: 12px;
    background: var(--color-background-primary, #ffffff);
    color: var(--color-text-primary, #1f2328);
    font-family: var(--font-sans, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif);
    font-size: 13.5px;
    line-height: 1.45;
  }
  #app {
    max-width: 960px;
    margin: 0 auto;
  }
  .rounded-lg { border-radius: 10px; }
  .rounded-md { border-radius: 7px; }
  .border { border-width: 1px; border-style: solid; }
  .border-default { border-color: var(--color-border-primary, rgba(127, 127, 127, 0.28)); }
  .bg-surface {
    background: var(--color-background-secondary, rgba(127, 127, 127, 0.05));
    color: var(--color-text-primary, inherit);
  }
  .px-3 { padding-left: 12px; padding-right: 12px; }
  .py-2 { padding-top: 10px; padding-bottom: 10px; }
  .px-2 { padding-left: 8px; padding-right: 8px; }
  .py-1 { padding-top: 5px; padding-bottom: 5px; }
  .p-2 { padding: 8px 10px; }
  .mt-3 { margin-top: 12px; }
  .my-1 { margin-top: 4px; margin-bottom: 4px; }
  .mb-2 { margin-top: 0; margin-bottom: 8px; }
  .flex { display: flex; }
  .flex-col { flex-direction: column; }
  .gap-1 { gap: 4px; }
  .gap-3 { gap: 12px; }
  .text-sm { font-size: 13px; }
  .text-left { text-align: left; }
  .font-medium { font-weight: 600; }
  .cursor-pointer { cursor: pointer; }
  .w-full { width: 100%; }
  .text-secondary {
    color: var(--color-text-secondary, #656d76);
    font-size: 12px;
    line-height: 1.4;
  }
  details.workbench-shell {
    background: var(--color-background-primary, #ffffff);
  }
  details.workbench-shell > summary {
    font-weight: 600;
    font-size: 14px;
    user-select: none;
    list-style-position: inside;
  }
  h4 {
    font-size: 12.5px;
    color: var(--color-text-secondary, #656d76);
    margin: 0 0 8px 0;
  }
  code {
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 11.5px;
    padding: 1px 5px;
    border-radius: 4px;
    background: var(--color-background-tertiary, rgba(127, 127, 127, 0.14));
  }
  input, select, textarea, button {
    font: inherit;
    color: inherit;
  }
  input, select, textarea {
    background: var(--color-background-primary, #ffffff);
  }
  input:focus, select:focus, textarea:focus, button:focus-visible {
    outline: 2px solid var(--color-ring-primary, #3b82f6);
    outline-offset: 1px;
  }
  textarea {
    resize: vertical;
    min-height: 92px;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 12px;
    line-height: 1.45;
  }
  .card-btn {
    cursor: pointer;
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    justify-content: flex-start;
    transition: background-color 0.12s ease, border-color 0.12s ease;
  }
  .card-btn:hover {
    background: var(--color-background-tertiary, rgba(127, 127, 127, 0.1));
  }
  .card-btn.is-active {
    background: var(--color-background-tertiary, rgba(59, 130, 246, 0.08));
  }
  .param-label, .field-label {
    font-size: 12.5px;
    color: var(--color-text-primary, inherit);
    white-space: nowrap;
  }
  .action-btn {
    cursor: pointer;
    font-weight: 600;
    text-align: center;
    transition: opacity 0.12s ease, background-color 0.12s ease;
  }
  .action-btn:hover:not(:disabled) {
    opacity: 0.9;
  }
  .action-btn:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
  .primary-btn {
    background: var(--color-background-inverse, #1f2328);
    color: var(--color-text-inverse, #ffffff);
    border-color: transparent;
  }
  .alert-text {
    padding: 7px 10px;
    border-radius: 7px;
    background: var(--color-background-danger, rgba(220, 38, 38, 0.12));
    color: var(--color-text-danger, #b91c1c);
    font-size: 12.5px;
  }
  .status-text {
    font-size: 12.5px;
    color: var(--color-text-success, #16803c);
  }
</style>
</head>
<body>
  <div id="app"></div>
  <script>${bundledJs}</script>
</body>
</html>
`;

fs.writeFileSync(path.join(outDir, "aris_app.html"), html, "utf8");
console.log(
  "Built ui/aris_app.html:",
  Buffer.byteLength(html, "utf8"),
  "bytes, skills:",
  catalog.length,
  "reviewer_routes:",
  Object.fromEntries(Object.entries(reviewerModels).map(([k, v]) => [k, v.length]))
);
