import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from "@modelcontextprotocol/ext-apps";

declare const __ARIS_CATALOG__: CatalogItem[];
declare const __ARIS_ROOT__: string;
declare const __ARIS_REPO_PATH__: string;
declare const __GPU_PYTHON_PATH__: string;
declare const __ARIS_PLUGIN_BIN__: string;
declare const __ARIS_REVIEWER_MODELS__: Record<string, ModelOption[]>;

interface CatalogItem {
  name: string;
  description: string;
  stage: string;
  entry?: string;
}

interface ModelOption {
  id: string;
  label?: string;
}

interface ServerSnapshot {
  catalog?: CatalogItem[];
  aris_root?: string;
  aris_skills_root?: string;
  aris_repo_path?: string;
  gpu_python_path?: string;
  plugin_bin?: string;
  reviewer_models?: Record<string, ModelOption[]>;
  initial_skill?: string;
  initial_task?: string;
}

interface VNode {
  tag: string;
  key: string | number | null;
  props: Record<string, any>;
  children: VChild[];
}

type VChild = VNode | string;

interface DomSlot {
  vnode: VNode | string;
  dom: Node;
  childSlots?: DomSlot[];
}

// ---------------------------------------------------------------------------
// Minimal keyed DOM reconciler + hooks (preserves input focus & caret)
// ---------------------------------------------------------------------------

const HOOK_STATES: any[] = [];
const HOOK_REFS: Array<{ current: any }> = [];
let hookStateCursor = 0;
let hookRefCursor = 0;
let renderScheduled = false;
let currentSlot: DomSlot | null = null;
const rootEl = document.getElementById("app") as HTMLElement;

function scheduleRender(): void {
  if (renderScheduled) return;
  renderScheduled = true;
  queueMicrotask(() => {
    renderScheduled = false;
    renderApp();
  });
}

const an = {
  useState<T>(initial: T): [T, (next: T | ((prev: T) => T)) => void] {
    const idx = hookStateCursor++;
    if (!(idx in HOOK_STATES)) {
      HOOK_STATES[idx] = initial;
    }
    const setState = (next: T | ((prev: T) => T)) => {
      const prev = HOOK_STATES[idx] as T;
      const resolved = typeof next === "function" ? (next as (p: T) => T)(prev) : next;
      if (!Object.is(prev, resolved)) {
        HOOK_STATES[idx] = resolved;
        scheduleRender();
      }
    };
    return [HOOK_STATES[idx] as T, setState];
  },
  useRef<T>(initial: T): { current: T } {
    const idx = hookRefCursor++;
    if (!(idx in HOOK_REFS)) {
      HOOK_REFS[idx] = { current: initial };
    }
    return HOOK_REFS[idx];
  },
};

function flattenChildren(raw: any, out: VChild[]): void {
  if (raw === null || raw === undefined || typeof raw === "boolean") return;
  if (Array.isArray(raw)) {
    for (const item of raw) flattenChildren(item, out);
    return;
  }
  if (typeof raw === "object" && "tag" in raw) {
    out.push(raw as VNode);
    return;
  }
  out.push(String(raw));
}

function createVNode(
  tag: string,
  props: Record<string, any> | null,
  key?: string | number
): VNode {
  const p = props ? { ...props } : {};
  const rawChildren = p.children;
  delete p.children;
  const resolvedKey = key !== undefined ? key : p.key !== undefined ? p.key : null;
  delete p.key;
  const children: VChild[] = [];
  flattenChildren(rawChildren, children);
  for (let i = 0; i < children.length; i++) {
    const c = children[i];
    if (typeof c !== "string" && c.key === null) {
      c.key = `__pos_${i}`;
    }
  }
  return { tag, key: resolvedKey, props: p, children };
}

const Z = {
  jsx: createVNode,
  jsxs: createVNode,
};

function applyProps(el: HTMLElement, prevProps: Record<string, any>, nextProps: Record<string, any>): void {
  const listenerMap: Record<string, any> = (el as any).__arisListeners || ((el as any).__arisListeners = {});
  const allKeys = new Set([...Object.keys(prevProps), ...Object.keys(nextProps)]);

  for (const k of allKeys) {
    const prev = prevProps[k];
    const next = nextProps[k];
    if (prev === next && k !== "value") continue;

    if (k === "ref") {
      if (next && typeof next === "object") next.current = el;
      continue;
    }

    if (k === "className") {
      el.className = next || "";
      continue;
    }

    if (k === "style") {
      const prevStyle = typeof prev === "object" && prev ? prev : {};
      const nextStyle = typeof next === "object" && next ? next : {};
      for (const sk of Object.keys(prevStyle)) {
        if (!(sk in nextStyle)) {
          (el.style as any)[sk] = "";
        }
      }
      if (typeof next === "string") {
        el.setAttribute("style", next);
      } else {
        for (const [sk, sv] of Object.entries(nextStyle)) {
          (el.style as any)[sk] = sv === undefined || sv === null ? "" : typeof sv === "number" ? `${sv}px` : sv;
        }
      }
      continue;
    }

    if (k === "onClick") {
      if (listenerMap.click) el.removeEventListener("click", listenerMap.click);
      if (typeof next === "function") {
        listenerMap.click = next;
        el.addEventListener("click", next);
      } else {
        delete listenerMap.click;
      }
      continue;
    }

    if (k === "onChange") {
      const evName = el.tagName === "INPUT" || el.tagName === "TEXTAREA" ? "input" : "change";
      if (listenerMap[evName]) el.removeEventListener(evName, listenerMap[evName]);
      if (typeof next === "function") {
        listenerMap[evName] = next;
        el.addEventListener(evName, next);
      } else {
        delete listenerMap[evName];
      }
      continue;
    }

    if (k === "value") {
      const strVal = next === undefined || next === null ? "" : String(next);
      if (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.tagName === "SELECT" || el.tagName === "OPTION") {
        if ((el as HTMLInputElement).value !== strVal) {
          (el as HTMLInputElement).value = strVal;
        }
      } else {
        el.setAttribute("value", strVal);
      }
      continue;
    }

    if (k === "disabled" || k === "readOnly" || k === "open") {
      (el as any)[k] = Boolean(next);
      if (next) el.setAttribute(k.toLowerCase(), "");
      else el.removeAttribute(k.toLowerCase());
      continue;
    }

    if (next === undefined || next === null || next === false) {
      el.removeAttribute(k);
    } else {
      el.setAttribute(k, String(next));
    }
  }
}

function mountSlot(vnode: VChild): DomSlot {
  if (typeof vnode === "string") {
    return { vnode, dom: document.createTextNode(vnode) };
  }
  const el = document.createElement(vnode.tag);
  applyProps(el, {}, vnode.props);
  const childSlots: DomSlot[] = [];
  for (const child of vnode.children) {
    const slot = mountSlot(child);
    childSlots.push(slot);
    el.appendChild(slot.dom);
  }
  if (vnode.tag === "select" && vnode.props.value !== undefined) {
    (el as HTMLSelectElement).value = String(vnode.props.value);
  }
  if (vnode.props.ref && typeof vnode.props.ref === "object") {
    vnode.props.ref.current = el;
  }
  return { vnode, dom: el, childSlots };
}

function patchSlot(prevSlot: DomSlot, nextVNode: VChild): DomSlot {
  if (typeof prevSlot.vnode === "string" && typeof nextVNode === "string") {
    if (prevSlot.vnode !== nextVNode) {
      prevSlot.dom.textContent = nextVNode;
      prevSlot.vnode = nextVNode;
    }
    return prevSlot;
  }

  if (
    typeof prevSlot.vnode === "string" ||
    typeof nextVNode === "string" ||
    prevSlot.vnode.tag !== nextVNode.tag ||
    prevSlot.vnode.key !== nextVNode.key
  ) {
    const fresh = mountSlot(nextVNode);
    prevSlot.dom.parentNode?.replaceChild(fresh.dom, prevSlot.dom);
    return fresh;
  }

  const el = prevSlot.dom as HTMLElement;
  const oldChildren = prevSlot.childSlots || [];
  const nextChildren = nextVNode.children;

  const newChildSlots: DomSlot[] = [];
  const keyedOld = new Map<string | number, DomSlot>();
  let hasKeyed = false;
  for (const cs of oldChildren) {
    if (typeof cs.vnode !== "string" && cs.vnode.key !== null) {
      hasKeyed = true;
      keyedOld.set(cs.vnode.key, cs);
    }
  }

  if (hasKeyed) {
    const used = new Set<DomSlot>();
    let textCursor = 0;
    for (let i = 0; i < nextChildren.length; i++) {
      const nc = nextChildren[i];
      let matched: DomSlot | undefined;
      if (typeof nc !== "string" && nc.key !== null) {
        matched = keyedOld.get(nc.key);
      } else if (typeof nc === "string") {
        while (textCursor < oldChildren.length && typeof oldChildren[textCursor].vnode !== "string") {
          textCursor++;
        }
        if (textCursor < oldChildren.length && !used.has(oldChildren[textCursor])) {
          matched = oldChildren[textCursor++];
        }
      }
      if (matched && !used.has(matched)) {
        used.add(matched);
        newChildSlots.push(patchSlot(matched, nc));
      } else {
        newChildSlots.push(mountSlot(nc));
      }
    }
    for (const cs of oldChildren) {
      if (!used.has(cs)) {
        cs.dom.parentNode?.removeChild(cs.dom);
      }
    }
    for (let i = 0; i < newChildSlots.length; i++) {
      const targetDom = newChildSlots[i].dom;
      const curAtIdx = el.childNodes[i] || null;
      if (curAtIdx !== targetDom) {
        el.insertBefore(targetDom, curAtIdx);
      }
    }
  } else {
    const maxLen = Math.max(oldChildren.length, nextChildren.length);
    for (let i = 0; i < maxLen; i++) {
      if (i >= nextChildren.length) {
        oldChildren[i].dom.parentNode?.removeChild(oldChildren[i].dom);
      } else if (i >= oldChildren.length) {
        const mounted = mountSlot(nextChildren[i]);
        el.appendChild(mounted.dom);
        newChildSlots.push(mounted);
      } else {
        newChildSlots.push(patchSlot(oldChildren[i], nextChildren[i]));
      }
    }
  }

  applyProps(el, prevSlot.vnode.props, nextVNode.props);
  if (nextVNode.tag === "select" && nextVNode.props.value !== undefined) {
    (el as HTMLSelectElement).value = String(nextVNode.props.value);
  }
  prevSlot.vnode = nextVNode;
  prevSlot.childSlots = newChildSlots;
  return prevSlot;
}

// ---------------------------------------------------------------------------
// Runtime state & MCP App Bridge
// ---------------------------------------------------------------------------

let ARIS_CATALOG: CatalogItem[] = __ARIS_CATALOG__;
let ARIS_ROOT = __ARIS_ROOT__;
let ARIS_REPO_PATH = __ARIS_REPO_PATH__;
let GPU_PYTHON_PATH = __GPU_PYTHON_PATH__;
let ARIS_PLUGIN_BIN = __ARIS_PLUGIN_BIN__;
let REVIEWER_MODELS: Record<string, ModelOption[]> = __ARIS_REVIEWER_MODELS__;
let canSendMessage = false;
let initialOverrideSkill = "";
let initialOverrideTask = "";

const app = new App({ name: "ARIS", version: "1.1.0" }, {});

function applyThemeFromContext(ctx: any): void {
  if (!ctx) return;
  if (ctx.theme) applyDocumentTheme(ctx.theme);
  if (ctx.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
}

// ---------------------------------------------------------------------------
// Codex-Aligned ArisCommandPicker Component (from picker.jsx-source)
// ---------------------------------------------------------------------------

function ArisCommandPicker(): VNode {
  const catalog = ARIS_CATALOG;
  const cards: Array<[string, string, ...string[]]> = [
    ["W1 想法发现", "只有研究方向时，从最近工作中找差异，筛选候选想法并形成实验计划。", "idea-discovery"],
    ["W1.5 实验桥接", "已有实验计划时，实现代码、做最小验证，再运行实验并整理结果。", "experiment-bridge"],
    ["W2 自动科研循环", "已有结果或初稿时，通过多轮评审找出薄弱点，修改后再评估。", "auto-review-loop"],
    ["W3 论文写作", "研究结果齐备时，把证据排成论证主线，起草各节、配图并编译 PDF。", "paper-writing"],
    ["W4 回复审稿意见", "收到评审意见后，逐条拆解关切，组织证据，起草并检查回复。", "rebuttal"],
    ["W5 改投", "目标会议或期刊变化时，保留原投稿，按新要求调整文本和匿名格式。", "resubmit-pipeline"],
    ["W6 会议报告", "论文录用后，从报告提纲生成幻灯片、讲稿和问答，再逐页检查。", "paper-talk"],
    ["W7 理论证明", "遇到需要持续攻坚的定理时，固定假设，记录证明尝试，审查引理并接续未解步骤。", "proof-orchestrator"],
    ["审计链", "从实验可信度到投稿前压力测试。按当前材料选择一个检查环节。", "experiment-audit", "result-to-claim", "paper-claim-audit", "citation-audit", "kill-argument", "integrity-forensics"],
    ["研究记忆", "跨会话积累论文、想法、实验和结论，或补全已导入的论文页。", "research-wiki", "wiki-enrich"],
    ["人在环路修订", "结合你的意见和参考论文修订初稿，需验证的改动转入隔离实验，确认后交回主线。", "human-in-loop-refine"],
    ["隔离想法验证", "从假设、基线对照到结论，在隔离目录试验，形成交接说明后再决定是否进入主线。", "verify-manager"],
    ["M 工作流优化", "积累运行记录后，分析重复失败和参数调整，审阅建议后再应用修改。", "meta-optimize", "meta-apply"],
    ["全部技能", "按研究阶段浏览完整目录，也可单独调用某个子技能。"]
  ];
  const stages = [...new Set(catalog.map(item => item.stage))];
  const [cardIndex, setCardIndex] = an.useState<number>(0);
  const [stage, setStage] = an.useState<string>(stages[0] || "");
  const [name, setName] = an.useState<string>(cards[0][2] || "");
  const [input, setInput] = an.useState<string>("");
  const [notice, setNotice] = an.useState<string>("");
  const [sending, setSending] = an.useState<boolean>(false);
  const preview = an.useRef<HTMLTextAreaElement | null>(null);
  const [settings, setSettings] = an.useState<Record<string, Record<string, string>>>({});
  const [appliedInitial, setAppliedInitial] = an.useState<string>("");

  const sig = `${initialOverrideSkill}::${initialOverrideTask}`;
  if (sig !== "::" && sig !== appliedInitial) {
    setAppliedInitial(sig);
    if (initialOverrideSkill) {
      const idx = cards.findIndex((c) => c.slice(2).includes(initialOverrideSkill));
      if (idx >= 0) {
        setCardIndex(idx);
        setName(initialOverrideSkill);
      } else {
        const found = catalog.find((c) => c.name === initialOverrideSkill);
        if (found) {
          setCardIndex(cards.length - 1);
          setStage(found.stage);
          setName(found.name);
        }
      }
    }
    if (initialOverrideTask) {
      setInput(initialOverrideTask);
    }
  }

  const card = cards[cardIndex];
  const allSkills = card.length === 2;
  const workflows = (st: string): CatalogItem[] =>
    allSkills
      ? catalog.filter(item => item.stage === st)
      : card.slice(2).map(id => catalog.find(item => item.name === id)).filter((x): x is CatalogItem => Boolean(x));

  const currentList = workflows(stage);
  const item = currentList.find(entry => entry.name === name) || currentList[0] || catalog[0];
  const activeName = item?.name || name;

  const computeOptions = ["仅用本机 GPU（local）", "仅用远程 GPU（SSH）", "仅用 Vast.ai GPU", "仅用 Modal GPU", "仅用 CPU"];
  const localExtension = ["human-in-loop-refine", "verify-manager"].includes(activeName);
  const defaults: Record<string, string> =
    activeName === "idea-discovery" || localExtension
      ? { compute: computeOptions[0] }
      : activeName === "experiment-bridge"
      ? { BACKENDS: "local" }
      : {};
  const values: Record<string, string> = { ...defaults, ...(settings[activeName] || {}) };

  interface FieldDef {
    key: string;
    title: string;
    options?: string[] | "positiveInteger";
  }

  const fieldDef = (key: string, title: string, options?: string[] | "positiveInteger"): FieldDef => ({ key, title, options });
  const toggle = (key: string, title: string) => fieldDef(key, title, ["true", "false"]);
  const effort = fieldDef("effort", "工作深度", ["lite", "balanced", "max", "beast"]);
  const proceed = toggle("AUTO_PROCEED", "阶段选择后自动继续");
  const checkpoint = toggle("human checkpoint", "每轮评审后暂停");
  const assurance = fieldDef("assurance", "验收级别", ["draft", "submission"]);
  const reviewer = fieldDef("reviewer", "审稿路由", ["codex", "claude-code", "antigravity", "grok", "oracle-pro", "manual"]);

  // Dynamically retrieve available reviewer models for the selected route
  const activeReviewerRoute = values.reviewer || "codex";
  const routeModels = REVIEWER_MODELS[activeReviewerRoute] || [];
  const reviewerModelOptions = [...routeModels.map(m => m.id), "自定义模型"];
  const review = [
    reviewer,
    ...(["manual", "oracle-pro"].includes(values.reviewer)
      ? []
      : [fieldDef("reviewer-model", "审稿模型（可选）", reviewerModelOptions)]),
  ];

  const venues = [
    "ICLR", "NeurIPS", "ICML", "CVPR", "ICCV", "ECCV", "AAAI", "ACL", "ICASSP", "ICIP",
    "CLEO", "Optica", "Optics Express", "Photonics Research", "IEEE TIP", "IEEE TPAMI", "自定义名称",
  ];
  const venue = fieldDef("venue", "目标会议或期刊", venues);
  const compact = toggle("compact", "生成或使用精简记录");
  const html = toggle("render html", "生成 HTML 报告");
  const rounds = (key: string, title: string) => fieldDef(key, title, "positiveInteger");
  const constraints: FieldDef[] = [];
  const constraint = (key: string, title: string) => constraints.push(fieldDef(key, title));
  if (activeName === "idea-discovery") {
    constraints.push(
      fieldDef("venueGoal", "目标会议或期刊", venues),
      fieldDef("compute", "试验算力限制", computeOptions)
    );
  }
  if (localExtension) constraints.push(fieldDef("compute", "试验算力限制", computeOptions));
  if (activeName === "proof-orchestrator") {
    constraint("hypotheses", "假设、量词与允许引用的来源");
    constraint("priorRun", "接续上次证明的文件或目录");
  }
  const fullReply = values["quick mode"] !== "true";
  const schemas: Record<string, FieldDef[]> = {
    "idea-discovery": [
      proceed, effort, ...review, fieldDef("ref paper", "参考论文路径或网址"),
      toggle("arxiv download", "文献阶段下载 PDF"), compact, html,
    ],
    "experiment-bridge": [
      effort, toggle("AUTO_DEPLOY", "实现后自动部署"), toggle("CODE_REVIEW", "部署前审代码"),
      ...(values.CODE_REVIEW === "false" ? [] : review), toggle("SANITY_FIRST", "先跑最小验证"),
      rounds("MAX_PARALLEL_RUNS", "最多并行实验数"), fieldDef("BACKENDS", "部署后端", ["local", "ssh", "vast", "modal"]),
      fieldDef("base repo", "基础代码仓库"), compact,
    ],
    "auto-review-loop": [
      effort, checkpoint, fieldDef("difficulty", "审稿强度", ["medium", "hard", "nightmare"]),
      ...review, rounds("MAX_ROUNDS", "最多评审轮数"), compact, html,
    ],
    "paper-writing": [
      effort, proceed, toggle("human checkpoint", "仅在阶段 5 每轮改稿评审后暂停"),
      assurance, ...review, fieldDef("venue", "投稿格式", ["ICLR", "NeurIPS", "ICML", "CVPR", "ACL", "AAAI", "ACM", "IEEE_JOURNAL", "IEEE_CONF"]),
      fieldDef("illustration", "方法示意图", ["figurespec", "gemini", "mermaid", "false"]),
      rounds("MAX_IMPROVEMENT_ROUNDS", "最多改稿轮数"),
    ],
    "rebuttal": [
      effort, venue, toggle("quick mode", "只解析意见并制定回复策略"),
      ...(fullReply ? [toggle("auto experiment", "需要时自动补实验"), ...review, rounds("MAX_STRESS_TEST_ROUNDS", "压力测试轮数"), html] : []),
    ],
    "resubmit-pipeline": [
      effort, assurance, fieldDef("target-venue", "改投目标", ["iclr", "icml", "neurips", "aaai", "ijcai", "colm", "tmlr", "uai", "other"]),
      ...(values["target-venue"] === "other" ? [fieldDef("target-style-dir", "目标模板目录（必填）")] : []),
      fieldDef("review-corpus", "原审稿意见目录"), rounds("rounds", "改稿轮数"), ...review,
    ],
    "paper-talk": [
      effort, proceed, venue, fieldDef("assurance", "报告验收级别", ["draft", "polished", "conference-ready", "submission"]),
      fieldDef("talk_type", "报告类型"), rounds("minutes", "报告时长（分钟）"), fieldDef("style", "幻灯片风格"),
      fieldDef("reference", "视觉参考 PDF"),
    ],
    "proof-orchestrator": [],
    "human-in-loop-refine": review,
    "verify-manager": review,
  };
  const fields = schemas[activeName] ?? [effort];
  const customVenue = fields.concat(constraints).find(f => f.options === venues && values[f.key] === "自定义名称");
  const customReviewerModel = fields.find(f => f.key === "reviewer-model" && values[f.key] === "自定义模型");
  const valueOf = (f: FieldDef) => {
    if (f === customVenue) return values.customVenue?.trim() || "";
    if (f === customReviewerModel) return values.customReviewerModel?.trim() || "";
    return values[f.key]?.trim() || "";
  };
  const args = fields.filter(f => valueOf(f)).map(f => `${f.key}: ${valueOf(f)}`);
  const limits = constraints.filter(f => valueOf(f)).map(f => `${f.title}：${valueOf(f)}`);
  if (activeName === "proof-orchestrator" && values.deepseek === "true") {
    limits.push("本轮本地证明后，请进行可选的 DeepSeek 独立复核。");
  }
  const invalid =
    customVenue && !valueOf(customVenue)
      ? "请填写自定义会议或期刊名称。"
      : customReviewerModel && !valueOf(customReviewerModel)
      ? "请填写自定义审稿模型名称。"
      : fields.some(f => f.options === "positiveInteger" && values[f.key] && !/^[1-9]\d*$/.test(values[f.key]))
      ? "轮数、并行数和时长须为正整数。"
      : activeName === "resubmit-pipeline" && values["target-venue"] === "other" && !values["target-style-dir"]?.trim()
      ? "选择 other 后请填写目标模板目录。"
      : "";

  function update(key: string, value: string): void {
    setSettings(previous => {
      const next = { ...(previous[activeName] || {}), [key]: value };
      if (key === "reviewer") {
        delete next["reviewer-model"];
        delete next["customReviewerModel"];
      }
      if (key === "reviewer-model" && value !== "自定义模型") {
        delete next["customReviewerModel"];
      }
      return { ...previous, [activeName]: next };
    });
    setNotice("");
  }

  const command =
    "请在当前项目执行 ARIS 工作流 " +
    item.name +
    "。读取并遵循 " +
    (item.entry || ARIS_ROOT + "/" + item.name + "/SKILL.md") +
    (localExtension
      ? "。Antigravity 宿主先读取该技能的 references/antigravity.md（Codex 宿主读取 references/codex.md）；ARIS 子技能从当前 ARIS_REPO 加载（主包 87 个技能，含 skills-codex 镜像）。"
      : "，同包子工作流从该技能目录的同级目录加载。") +
    (input.trim() ? "\n任务与材料：" + input.trim() : "\n结合当前会话中的任务和材料执行，缺少必要输入时先询问我。") +
    (args.length ? "\n工作流参数（用于对应阶段）：\n" + args.join("\n") : "") +
    (limits.length ? "\n研究约束与本轮要求：\n" + limits.join("\n") : "") +
    "\n运行环境：\nARIS_REPO = " +
    ARIS_REPO_PATH +
    "\n运行 ARIS 辅助脚本前，在所用 shell 中设置 ARIS_REPO，并从该仓库解析 tools/ 与共享参考。" +
    (localExtension ||
    ["idea-discovery", "experiment-bridge", "auto-review-loop"].includes(activeName) ||
    (activeName === "rebuttal" && fullReply && values["auto experiment"] === "true")
      ? "\nGPU 实验的 Python = " +
        GPU_PYTHON_PATH +
        "\n本机 GPU 试验使用上述 Python；其他部署后端使用对应后端的环境。"
      : "") +
    (localExtension
      ? "\n隔离 ARIS 子技能调用前使用 " + ARIS_PLUGIN_BIN + "/skill_context.py准备隔离 cwd。" +
        "\n本轮审稿选择、运行环境和算力约束须继续传给验证子任务及获准后的主线交接。" +
        "\n隔离阶段主线只读，ARIS 子技能、审稿和实验产物均写入隔离 cwd。按该技能规则取得落地授权后再交主线执行。"
      : "");

  async function copy(): Promise<void> {
    try {
      await navigator.clipboard.writeText(command);
      setNotice("已复制，粘贴到目标会话后发送。");
      return;
    } catch {
      // Fallback for restricted clipboard contexts inside iframe
    }
    const ta = preview.current;
    if (ta) {
      ta.focus();
      ta.select();
      try {
        if (document.execCommand("copy")) {
          setNotice("已复制，粘贴到目标会话后发送。");
          return;
        }
      } catch {
        // ignore
      }
    }
    setNotice("请按 Ctrl+C 复制已选中的命令。");
  }

  async function sendToConversation(): Promise<void> {
    if (invalid || sending) return;
    setSending(true);
    setNotice("");
    try {
      const res = await app.sendMessage({
        role: "user",
        content: [{ type: "text", text: command }],
      });
      if (res?.isError) {
        setNotice("未能发送到对话，请点击「复制命令」手动粘贴。");
      } else {
        setNotice("已发送到当前对话。");
      }
    } catch {
      setNotice("当前视图不支持直接发送，请点击「复制命令」粘贴到会话。");
    } finally {
      setSending(false);
    }
  }

  const field = "w-full rounded-md border border-default bg-surface p-2";
  const label = (title: string, control: VNode) =>
    Z.jsxs("label", { className: "flex flex-col gap-1", children: [Z.jsx("span", { className: "field-label", children: title }), control] });
  const rowStyle = { display: "flex", flexWrap: "wrap", alignItems: "center", gap: "8px 12px" };
  const shortLabels: Record<string, string> = {
    AUTO_PROCEED: "无人值守",
    effort: "深度",
    assurance: "保证级",
    difficulty: "审稿强度",
    "human checkpoint": "人工确认",
    venue: "会议 / 期刊",
    venueGoal: "目标会议 / 期刊",
    compute: "试验算力",
    BACKENDS: "GPU 后端",
    reviewer: "审稿路由",
    "reviewer-model": "审稿模型",
    illustration: "示意图",
  };
  const captions: Record<string, string> = {
    true: "true（是）",
    false: "false（否）",
    local: "local（本机 GPU）",
    ssh: "ssh（远程）",
    lite: "lite（轻量）",
    balanced: "balanced（均衡）",
    max: "max（深入）",
    beast: "beast（极限）",
    figurespec: "figurespec → figure-spec",
    gemini: "gemini → paper-illustration",
    mermaid: "mermaid → mermaid-diagram",
    "claude-code": "claude-code（默认模型）",
    "自定义模型": "自定义模型 ID…",
  };
  for (const m of routeModels) {
    captions[m.id] = m.label && m.label !== m.id ? `${m.id} · ${m.label}` : m.id;
  }

  function renderField({ key, title, options }: FieldDef): VNode {
    const props = {
      className: "rounded-md border border-default bg-surface px-2 py-1",
      style: { maxWidth: "100%", minWidth: 0, width: options === "positiveInteger" ? 85 : Array.isArray(options) ? "auto" : 210 },
      value: values[key] || "",
      onChange: (e: Event) => update(key, (e.target as HTMLInputElement | HTMLSelectElement).value),
    };
    return Z.jsxs(
      "label",
      {
        title,
        style: { ...rowStyle, gap: 6, maxWidth: "100%" },
        children: [
          Z.jsx("span", { className: "param-label", children: shortLabels[key] || title }),
          Array.isArray(options)
            ? Z.jsx("select", {
                ...props,
                "aria-label": title,
                children: [
                  !defaults[key] && Z.jsx("option", { value: "", children: "技能默认" }, "__default__"),
                  ...options.map(v => Z.jsx("option", { value: v, children: captions[v] || v }, v)),
                ],
              })
            : Z.jsx("input", { ...props, "aria-label": title, type: options === "positiveInteger" ? "number" : "text", min: 1, step: 1 }),
        ],
      },
      key
    );
  }

  const rowGroups = [
    ["AUTO_PROCEED", "effort", "assurance", "difficulty", "human checkpoint"],
    ["illustration", "ref paper", "arxiv download", "compact", "render html"],
    ["venue", "target-venue", "BACKENDS", "reviewer", "reviewer-model"],
  ];
  const groupedKeys = new Set(rowGroups.flat());

  return Z.jsxs("details", {
    open: true,
    className: "rounded-lg border border-default px-3 py-2 workbench-shell",
    children: [
      Z.jsx("summary", { className: "cursor-pointer", children: "ARIS · 科研工作流" }),
      Z.jsxs("div", {
        className: "mt-3 flex flex-col gap-3 text-sm",
        children: [
          Z.jsx("strong", { children: "功能全景" }),
          ...["工作流入口", "特色集合与目录"].map((title, group) =>
            Z.jsxs(
              "section",
              {
                children: [
                  Z.jsx("h4", { className: "mb-2 text-sm font-medium", children: title }),
                  Z.jsx("div", {
                    style: { display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(min(100%,190px),1fr))", gap: 8 },
                    children: cards.map(([heading, desc, id], i) =>
                      (i < 8) !== (group === 0)
                        ? null
                        : Z.jsxs(
                            "button",
                            {
                              type: "button",
                              "aria-pressed": String(cardIndex === i),
                              className: field + " text-left card-btn" + (cardIndex === i ? " is-active" : ""),
                              style: cardIndex === i ? { boxShadow: "inset 0 0 0 2px currentColor" } : undefined,
                              onClick: () => {
                                setCardIndex(i);
                                setName(id || (catalog.find(entry => entry.stage === stage)?.name ?? ""));
                                setNotice("");
                              },
                              children: [
                                Z.jsx("strong", { children: heading }),
                                Z.jsx("div", { className: "my-1 text-secondary", children: desc }),
                                i < 8 && Z.jsx("code", { children: id }),
                              ],
                            },
                            heading
                          )
                    ),
                  }),
                ],
              },
              title
            )
          ),
          allSkills &&
            label(
              "研究阶段",
              Z.jsx("select", {
                className: field,
                value: stage,
                onChange: (e: Event) => {
                  const next = (e.target as HTMLSelectElement).value;
                  setStage(next);
                  const first = workflows(next)[0];
                  if (first) setName(first.name);
                  setNotice("");
                },
                children: stages.map(value => Z.jsx("option", { value, children: value }, value)),
              })
            ),
          Z.jsx("strong", { children: "技能触发" }),
          Z.jsxs("div", {
            style: { ...rowStyle, alignItems: "stretch" },
            children: [
              Z.jsx("select", {
                className: field,
                style: { flex: "1 1 240px", minWidth: 0 },
                "aria-label": "选择技能",
                value: activeName,
                onChange: (e: Event) => {
                  setName((e.target as HTMLSelectElement).value);
                  setNotice("");
                },
                children: currentList.map(entry =>
                  Z.jsx("option", { value: entry.name, children: `${entry.name} · ${entry.description}` }, entry.name)
                ),
              }),
              Z.jsx("input", {
                className: field,
                style: { flex: "1 1 240px", minWidth: 0 },
                "aria-label": "任务与材料（可选）",
                value: input,
                placeholder: "研究方向、论文路径或实验结果目录",
                onChange: (e: Event) => {
                  setInput((e.target as HTMLInputElement).value);
                  setNotice("");
                },
              }),
            ],
          }),
          ...rowGroups.map((keys, i) => {
            const selected = fields.filter(f => keys.includes(f.key));
            return selected.length > 0 && Z.jsx("div", { style: rowStyle, children: selected.map(renderField) }, `params-${i}`);
          }),
          (() => {
            const rest = fields.filter(f => !groupedKeys.has(f.key));
            return rest.length > 0 && Z.jsx("div", { style: rowStyle, children: rest.map(renderField) }, "params-rest");
          })(),
          constraints.length > 0 && Z.jsx("strong", { children: "研究约束与本轮要求" }),
          constraints.length > 0 && Z.jsx("div", { style: rowStyle, children: constraints.map(renderField) }, "constraints-row"),
          customVenue && renderField(fieldDef("customVenue", "自定义会议或期刊名称")),
          customReviewerModel && renderField(fieldDef("customReviewerModel", "自定义审稿模型 ID")),
          activeName === "proof-orchestrator" && renderField(toggle("deepseek", "本轮请求 DeepSeek 独立复核")),
          invalid && Z.jsx("div", { role: "alert", className: "alert-text", children: invalid }),
          label(
            "待复制命令",
            Z.jsx("textarea", {
              className: field,
              ref: preview,
              rows: 4,
              readOnly: true,
              value: command,
            })
          ),
          Z.jsxs("div", {
            style: { ...rowStyle, gap: 8 },
            children: [
              Z.jsx("button", {
                type: "button",
                disabled: Boolean(invalid),
                className: field + " action-btn primary-btn",
                style: { flex: "1 1 160px" },
                onClick: copy,
                children: "复制命令",
              }),
              canSendMessage &&
                Z.jsx("button", {
                  type: "button",
                  disabled: Boolean(invalid) || sending,
                  className: field + " action-btn",
                  style: { flex: "1 1 160px" },
                  onClick: sendToConversation,
                  children: sending ? "发送中…" : "发送到当前对话",
                }),
            ],
          }),
          notice && Z.jsx("div", { role: "status", className: "status-text", children: notice }),
        ],
      }),
    ],
  });
}

function renderApp(): void {
  hookStateCursor = 0;
  hookRefCursor = 0;
  const vtree = ArisCommandPicker();
  if (!currentSlot) {
    currentSlot = mountSlot(vtree);
    rootEl.replaceChildren(currentSlot.dom);
  } else {
    currentSlot = patchSlot(currentSlot, vtree);
  }
}

function applySnapshot(data?: ServerSnapshot): void {
  if (!data) return;
  if (Array.isArray(data.catalog) && data.catalog.length > 0) {
    ARIS_CATALOG = data.catalog;
  }
  if (data.aris_root) ARIS_ROOT = data.aris_root;
  if (data.aris_repo_path) ARIS_REPO_PATH = data.aris_repo_path;
  if (data.gpu_python_path) GPU_PYTHON_PATH = data.gpu_python_path;
  if (data.plugin_bin) ARIS_PLUGIN_BIN = data.plugin_bin;
  if (data.reviewer_models && typeof data.reviewer_models === "object") {
    REVIEWER_MODELS = data.reviewer_models;
  }
  if (data.initial_skill) initialOverrideSkill = data.initial_skill;
  if (data.initial_task) initialOverrideTask = data.initial_task;
  renderApp();
}

app.ontoolinput = ({ arguments: args }: any) => {
  if (args && (args.skill || args.task)) {
    applySnapshot({
      initial_skill: typeof args.skill === "string" ? args.skill : undefined,
      initial_task: typeof args.task === "string" ? args.task : undefined,
    });
  }
};

app.ontoolresult = (result: any) => {
  applySnapshot(result?.structuredContent as ServerSnapshot | undefined);
};

app.onhostcontextchanged = (ctx: any) => {
  applyThemeFromContext(ctx);
};

async function boot(): Promise<void> {
  renderApp();
  try {
    await app.connect();
    applyThemeFromContext(app.getHostContext());
    const caps = app.getHostCapabilities();
    canSendMessage = Boolean(caps?.message);
    renderApp();
    if (caps?.serverTools) {
      const res = await app.callServerTool({ name: "app_aris_catalog", arguments: {} });
      applySnapshot(res?.structuredContent as ServerSnapshot | undefined);
    }
  } catch {
    // Embedded catalog already renders standalone
  }
}

void boot();
