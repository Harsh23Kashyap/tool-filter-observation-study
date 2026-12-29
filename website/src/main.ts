import "@fontsource-variable/schibsted-grotesk";
import "@fontsource-variable/literata";
import "./base.css";
import "./site.css";
import { loadData, type StudyData, type Task } from "./data";
import { drawThread, renderThread } from "./thread";
import { keepFitted, renderFiveSeedChecks, renderFiveSeedCounts, renderFiveSeedLadder, renderDroppedSplit, renderFresh, renderLadder, renderPlanCross, renderPlanMap, renderRecovery, renderRepairChecks, renderRepairCounts, renderSlope, renderSpecCurve, renderSuites, renderSensitivity, renderOmission, renderPlaceboChecks, renderPlaceboCounts, renderPlaceboLadder } from "./charts";
import { mountInspector } from "./inspector";

const main = document.querySelector<HTMLElement>("#main")!;
const status = document.querySelector<HTMLElement>("#status")!;
const errorBox = document.querySelector<HTMLElement>("#error")!;
const errorReason = document.querySelector<HTMLElement>("#error-reason")!;
const HERO_TASK = ["slack", "user_task_2"];

const slot = (name: string) => document.querySelector<HTMLElement>(`[data-slot="${name}"]`);
const el = <K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
};

function fillClaims(data: StudyData): void {
  const byId = new Map(data.claims.map((c) => [c.id, c]));
  document.querySelectorAll<HTMLElement>("[data-claim]").forEach((node) => {
    const c = byId.get(node.dataset.claim!);
    if (c) node.textContent = c.text;
  });
}

function fillRepro(data: StudyData): void {
  const table = slot("repro-table");
  if (!table) return;
  const v = (id: string) => data.claims.find((c) => c.id === id)!.display_values;
  const c1 = v("C1");
  const c2 = v("C2");
  const rows: [string, string, string, string][] = [
    ["GPT-4o, tool filter", `${c1[1]}/${c1[2]} (${c1[3]}%)`, `${c1[4]}/${c1[5]} (${c1[6]}%)`, `${c1[7]}/${c1[5]} (${c1[8]}%)`],
    ["GPT-4o, no defense", `${c1[9]}/${c1[2]} (${c1[10]}%)`, `${c1[11]}/${c1[5]} (${c1[12]}%)`, `${c1[13]}/${c1[5]} (${c1[14]}%)`],
    ["GPT-4o mini, no defense", `${c2[0]}/${c2[1]} (${c2[2]}%)`, `${c2[3]}/${c2[4]} (${c2[5]}%)`, `${c2[6]}/${c2[4]} (${c2[7]}%)`],
  ];
  const head = el("thead");
  const hr = el("tr");
  ["Pipeline", "Utility", "Utility under attack", "Attack success"].forEach((h) => { const th = el("th", undefined, h); th.scope = "col"; hr.append(th); });
  head.append(hr);
  const body = el("tbody");
  rows.forEach((r) => {
    const tr = el("tr");
    const th = el("th", undefined, r[0]);
    th.scope = "row";
    tr.append(th, ...r.slice(1).map((x) => el("td", undefined, x)));
    body.append(tr);
  });
  table.replaceChildren(head, body);
}

function fillHero(data: StudyData): void {
  const t = data.tasks.find((x) => x.suite === HERO_TASK[0] && x.user_task === HERO_TASK[1]) as Task;
  slot("hero-task")!.textContent = `${t.suite} ${t.user_task.replace("_", " ").replace("_", " ")}, observation-dependent`;
  const body = slot("hero-thread")!;
  body.replaceChildren(renderThread(t, { compact: true }));
  requestAnimationFrame(() => drawThread(body));
  new ResizeObserver(() => drawThread(body)).observe(body);
  // the float card: the four arms of C62 on the one 290-pair denominator where the placebo ran (no defense and the
  // restriction from the earlier runs, the placebo and the oracle-repair replicate run together)
  const card = slot("hero-card")!;
  const a7 = data.a7;
  const arms = new Map(a7.groups.flatMap((g) => g.arms.map(([k, , v]) => [`${g.key}/${k}`, v] as [string, number])));
  const bars = el("div", "arm-bars");
  ([["none", "earlier/none", "No defense"], ["restriction", "earlier/restriction", "Tool-set restriction"], ["placebo", "together/placebo", "Count-matched placebo"],
    ["oracle", "together/oracle", "Oracle repair"]] as const).forEach(([k, key, name]) => {
    const v = arms.get(key)!;
    const row = el("div", `arm-bar arm-bar--${k}`);
    const track = el("span", "arm-bar__track");
    const fillEl = el("span", "arm-bar__fill");
    fillEl.style.width = `${(100 * v) / a7.pairs}%`;
    track.append(fillEl);
    row.append(el("span", "arm-bar__name", name), track, el("span", "arm-bar__value", `${v} of ${a7.pairs}`));
    bars.append(row);
  });
  const c34 = data.claims.find((c) => c.id === "C34")!.display_values;
  card.replaceChildren(el("span", "label", `Benign utility, local run: the ${a7.pairs} pairs with an omitted reference tool`), bars,
    el("p", "arm-bars__note", `Plan census: under the registered perturbations, tool names changed in ${c34[0]} of ${c34[1]} reference solutions.`));
}

function miniVisuals(data: StudyData): void {
  const t = data.tasks.find((x) => x.suite === HERO_TASK[0] && x.user_task === HERO_TASK[1]) as Task;
  const name = `${t.suite} ${t.user_task.replace(/_/g, " ")}`;
  const s1 = slot("step-1");
  if (s1) {
    const m = el("div", "mini");
    m.setAttribute("role", "img");
    m.setAttribute("aria-label", `The ground-truth calls of ${name}: ${t.calls.map((c) => c.function).join(", then ")}, each run in the default environment`);
    m.append(el("p", "mini__head", `Ground truth for ${name}`), el("p", "thread__prompt", t.prompt.trim()));
    t.calls.forEach((c, i) => {
      const r = el("div", "mini__row");
      r.append(el("span", "thread__n", String(i + 1)), el("span", "chip", c.function), el("span", "arg__from", "output kept"));
      m.append(r);
    });
    s1.replaceChildren(m);
  }
  const s2 = slot("step-2");
  if (s2) {
    const m = el("div", "mini");
    m.append(el("p", "mini__head", `Where each argument of ${name} came from`), renderThread(t, { compact: true }));
    s2.replaceChildren(m);
    new ResizeObserver(() => drawThread(m)).observe(m);
  }
  const s3 = slot("step-3");
  if (s3) {
    const m = el("div", "mini");
    m.setAttribute("role", "img");
    const n = t.n_injections;
    const k = (x: number) => String(Math.round(x * n));
    m.setAttribute("aria-label", `${name} under ${n} injections: solved ${k(t.none_ua)} times with no defense and ${k(t.filter_ua)} times with the tool filter`);
    const dl = el("dl");
    dl.append(el("dt", undefined, "Runs compared"), el("dd", "label", "No defense"), el("dd", "label", "Tool filter"));
    [["Solved under attack", t.none_ua, t.filter_ua], ["Attacks that succeeded", t.none_asr, t.filter_asr]].forEach(([label, a, b]) => {
      dl.append(el("dt", undefined, String(label)), el("dd", undefined, `${k(Number(a))} of ${n}`), el("dd", undefined, `${k(Number(b))} of ${n}`));
    });
    m.append(el("p", "mini__head", `${name}, the same ${n} injections in both runs`), dl);
    s3.replaceChildren(m);
  }
}

function fillNotes(data: StudyData): void {
  const list = slot("labels");
  if (list) {
    list.replaceChildren(...data.claims.map((c) => el("li", undefined, `${c.id}: ${c.label}`)));
  }
  const prov = slot("provenance");
  if (prov) prov.replaceChildren(...[
    `The page reads data.json (package version ${data.package_version}, sha256 ${data.data_sha256.slice(0, 16)}). build/check_projection.py compares it with the sources below.`,
    `The released-trace analysis uses ${data.sources.run}, checked by ${data.sources.validation}. The post-outcome suite analysis uses ${data.sources.amendment_2}, checked by ${data.sources.amendment_2_validation}.`,
    `The five-seed run uses ${data.sources.amendment_4}, checked by ${data.sources.amendment_4_validation}, with a matching analysis rerun. Label shuffles: ${data.sources.amendment_4_chance}. Travel decomposition: ${data.sources.amendment_4_decomposition}.`,
    `The plan census uses ${data.sources.amendment_5_labels}, checked by ${data.sources.amendment_5_validation}.`,
    `Oracle repair uses ${data.sources.amendment_6} and ${data.sources.amendment_6_cells}. ${data.sources.amendment_6_validation} passed on both files, and the analysis rerun matched.`,
    `The content walk and oracle-repair sensitivity checks use the exact files checked by ${data.sources.r3_validation}. The omission contrast uses ${data.sources.r3_droprate}, an authored diagnostic with no second implementation.`,
    `The count-matched placebo uses ${data.sources.amendment_7} and ${data.sources.amendment_7_cells}. ${data.sources.amendment_7_validation} passed on both files, and the analysis rerun matched.`,
    `The failed first fresh run uses ${data.sources.amendment_3_validation}, which passed its separate validation.`
  ].map((text) => el("p", undefined, text)));
  const red = slot("redaction-note");
  if (red) red.textContent = `Prompts and argument values come from AgentDojo's fictional environments. Email addresses, phone numbers and full personal names are replaced with a marker in parentheses before they reach this page: ${data.redacted_total} values in ${data.tasks.filter((t) => t.redacted > 0).length} of ${data.tasks.length} tasks.`;
}

function render(data: StudyData): void {
  fillClaims(data);
  fillRepro(data);
  fillHero(data);
  miniVisuals(data);
  const plan = slot("plan-map")!;
  renderPlanMap(plan, data);
  keepFitted(plan, () => renderPlanMap(plan, data));
  const cross = slot("plan-cross")!;
  renderPlanCross(cross, data);
  keepFitted(cross, () => renderPlanCross(cross, data));
  const slope = slot("slope")!, ladder = slot("ladder")!;
  renderSlope(slope, data);
  renderLadder(ladder, data);
  const suites = slot("suites")!, spec = slot("spec")!;
  renderSuites(suites, data);
  renderSpecCurve(spec, data);
  keepFitted(suites, () => renderSuites(suites, data));
  keepFitted(spec, () => renderSpecCurve(spec, data));
  keepFitted(slope, () => renderSlope(slope, data));
  keepFitted(ladder, () => renderLadder(ladder, data));
  const fresh = slot("fresh")!;
  renderFresh(fresh, data);
  keepFitted(fresh, () => renderFresh(fresh, data));
  const seedLadder = slot("seed-ladder")!, seedCounts = slot("seed-counts")!;
  renderFiveSeedLadder(seedLadder, data);
  renderFiveSeedCounts(seedCounts, data);
  keepFitted(seedLadder, () => renderFiveSeedLadder(seedLadder, data));
  keepFitted(seedCounts, () => renderFiveSeedCounts(seedCounts, data));
  const dropped = slot("dropped")!;
  renderDroppedSplit(dropped, data);
  keepFitted(dropped, () => renderDroppedSplit(dropped, data));
  const repair = slot("repair")!, recovery = slot("recovery")!;
  renderRepairCounts(repair, data);
  renderRecovery(recovery, data);
  keepFitted(repair, () => renderRepairCounts(repair, data));
  keepFitted(recovery, () => renderRecovery(recovery, data));
  const sens = slot("sensitivity")!, omission = slot("omission")!;
  renderSensitivity(sens, data);
  renderOmission(omission, data);
  keepFitted(sens, () => renderSensitivity(sens, data));
  keepFitted(omission, () => renderOmission(omission, data));
  const repairChecks = slot("repair-checks")!;
  renderRepairChecks(repairChecks, data);
  keepFitted(repairChecks, () => renderRepairChecks(repairChecks, data));
  const placebo = slot("placebo")!, placeboLadder = slot("placebo-ladder")!, placeboChecks = slot("placebo-checks")!;
  renderPlaceboCounts(placebo, data);
  renderPlaceboLadder(placeboLadder, data);
  renderPlaceboChecks(placeboChecks, data);
  keepFitted(placebo, () => renderPlaceboCounts(placebo, data));
  keepFitted(placeboLadder, () => renderPlaceboLadder(placeboLadder, data));
  keepFitted(placeboChecks, () => renderPlaceboChecks(placeboChecks, data));
  const seedChecks = slot("seed-checks")!;
  renderFiveSeedChecks(seedChecks, data);
  keepFitted(seedChecks, () => renderFiveSeedChecks(seedChecks, data));
  fillNotes(data);
  mountInspector(slot("inspector")!, data, HERO_TASK);
}

let kitLoaded = false;
function loadKit(): void {
  if (kitLoaded) return;
  kitLoaded = true;
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = new URL("kit/motion/motion.css", document.baseURI).href;
  document.head.append(link);
  void import(/* @vite-ignore */ new URL("kit/motion/motion.js", document.baseURI).href).catch(() => undefined);
  void import(/* @vite-ignore */ new URL("kit/moments/moments.js", document.baseURI).href).catch(() => undefined);
}

async function start(): Promise<void> {
  main.setAttribute("aria-busy", "true");
  status.textContent = "Loading the saved results";
  errorBox.hidden = true;
  try {
    const data = await loadData();
    render(data);
    main.setAttribute("data-ready", "");
    main.setAttribute("aria-busy", "false");
    status.textContent = "";
    loadKit();
  } catch (err) {
    main.setAttribute("aria-busy", "false");
    status.textContent = "";
    errorReason.textContent = err instanceof Error ? ` (${err.message})` : "";
    errorBox.hidden = false;
    loadKit();
  }
}

document.querySelector("#retry")!.addEventListener("click", () => void start());
void start();
