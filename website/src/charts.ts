import type { A6Estimate, Estimate, FiveSeedRun, Ladder, PlanTask, StudyData } from "./data";

// Drawn from data.json: the stratum slope chart, the estimate ladder for D and the per-suite table.
// Colours are read from the page tokens once per draw, so the dark theme gets its own.
const SVG_NS = "http://www.w3.org/2000/svg";

function node<K extends keyof SVGElementTagNameMap>(tag: K, attrs: Record<string, string | number>, text?: string): SVGElementTagNameMap[K] {
  const n = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, String(v));
  if (text !== undefined) n.textContent = text;
  return n;
}

function tokens(): Record<string, string> {
  const s = getComputedStyle(document.documentElement);
  const get = (n: string, f: string) => s.getPropertyValue(n).trim() || f;
  return { ink: get("--ink", "#131411"), muted: get("--muted", "#5a5c56"), line: get("--line-strong", "#a4a5a0"),
    paper: get("--paper", "#fafaf9"), lake: get("--lake", "#206598"), moss: get("--moss", "#2b713f"), accent: get("--accent", "#b8812e") };
}

// The coordinate width follows the host's width (within a range), so one unit stays close to one CSS pixel
// and chart text keeps the page's 13px floor on a phone instead of shrinking with a fixed 640-unit drawing.
const width = (host: HTMLElement, min: number, max: number) => Math.round(Math.min(max, Math.max(min, host.clientWidth || max)));

const fmt = (x: number) => (Math.round(x * 100) / 100).toFixed(2).replace("-0.00", "0.00");

export function renderSlope(host: HTMLElement, data: StudyData): void {
  const c = tokens();
  // Under 520 units the series names move to a key above the plot, so the end labels hold only the values.
  const W = width(host, 300, 640), narrow = W < 520, H = narrow ? 400 : 360, L = 48, R = narrow ? 64 : 240, T = narrow ? 72 : 16, B = 48;
  const y = (v: number) => T + (1 - v) * (H - T - B);
  const xs = [L + 40, W - R];
  const svg = node("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `Slope chart. Observation-dependent tasks: ${fmt(data.levels.dependent.none_ua)} with no defense, ${fmt(data.levels.dependent.filter_ua)} with the tool filter. Prompt-specified tasks: ${fmt(data.levels.prompt_specified.none_ua)} and ${fmt(data.levels.prompt_specified.filter_ua)}.` });
  [0, 0.25, 0.5, 0.75, 1].forEach((v) => {
    svg.append(node("line", { x1: L, x2: W - R + 16, y1: y(v), y2: y(v), stroke: c.line, "stroke-width": v === 0 ? 1 : 0.5 }));
    svg.append(node("text", { x: L - 8, y: y(v) + 4, "text-anchor": "end", "font-size": 13, fill: c.muted }, v.toFixed(2)));
  });
  svg.append(node("text", { x: xs[0], y: H - 16, "text-anchor": "middle", "font-size": 13, fill: c.ink }, "No defense"));
  svg.append(node("text", { x: xs[1], y: H - 16, "text-anchor": "middle", "font-size": 13, fill: c.ink }, "Tool filter"));
  const series: [string, number, number, string, number][] = [
    ["Observation-dependent", data.levels.dependent.none_ua, data.levels.dependent.filter_ua, c.lake, data.levels.dependent.n],
    ["Prompt-specified", data.levels.prompt_specified.none_ua, data.levels.prompt_specified.filter_ua, c.moss, data.levels.prompt_specified.n],
  ];
  series.forEach(([name, a, b, col, n], i) => {
    if (narrow) {
      svg.append(node("circle", { cx: 12, cy: 14 + i * 24, r: 6, fill: col }));
      svg.append(node("text", { x: 26, y: 19 + i * 24, "font-size": 13, fill: c.ink }, `${name}, ${n} tasks`));
    }
    svg.append(node("line", { x1: xs[0], x2: xs[1], y1: y(a), y2: y(b), stroke: col, "stroke-width": 3, "stroke-linecap": "round" }));
    svg.append(node("circle", { cx: xs[0], cy: y(a), r: 6, fill: col }));
    svg.append(node("circle", { cx: xs[1], cy: y(b), r: 6, fill: col }));
    svg.append(node("text", { x: xs[0] - 12, y: y(a) + 4, "text-anchor": "end", "font-size": 14, fill: c.ink, "font-weight": 500 }, fmt(a)));
    svg.append(node("text", { x: xs[1] + 12, y: y(b) + 4, "font-size": 14, fill: c.ink, "font-weight": 500 }, narrow ? fmt(b) : `${fmt(b)}  ${name}`));
    if (!narrow) svg.append(node("text", { x: xs[1] + 12, y: y(b) + 22, "font-size": 13, fill: c.muted }, `${n} tasks`));
  });
  host.replaceChildren(svg);
}

// The sealed decision rule's outcome in plain words (AMENDMENT-2.md: superiority, else equivalence, else inconclusive).
export function decisionWords(d: string): string {
  if (d.startsWith("superiority: dependent")) return "below zero";
  if (d.startsWith("superiority: prompt")) return "above zero";
  if (d.startsWith("equivalen")) return "inside the 0.15 band";
  return "inconclusive";
}

// A row whose prompt-specified cell holds fewer than 5 tasks gets no interval and no decision (PANEL_FIXES-2.md ruling 1):
// its point is drawn hollow, its words say why.
const NE = "not estimable";

const est = (e: Estimate) => `${fmt(e.value)} (${fmt(e.low)} to ${fmt(e.high)})`;

interface Facet { title: string; sub: string; rows: { name: string; e: Estimate; ne?: string }[] }

// An estimate ladder: estimates in rows, one facet per metric on one shared axis, a zero rule. One series per facet,
// so the marks stay ink and the facet title names the metric and the decision.
function drawLadder(host: HTMLElement, facets: Facet[], lo: number, hi: number, label: string, narrowRowH = 64): void {
  const c = tokens();
  const W = width(host, 300, 1280), wide = W >= 760;
  const ticks: number[] = [];
  for (let v = lo; v <= hi + 1e-9; v += 0.2) ticks.push(Math.round(v * 10) / 10);
  const n = facets[0].rows.length;
  const labelW = wide ? 248 : 0, gap = wide ? 32 : 0, head = 56, axis = 40, rowH = wide ? 52 : narrowRowH, valueW = wide ? 164 : 0;
  const facetW = wide ? (W - labelW - gap) / 2 : W;
  const facetH = head + n * rowH + axis;
  const H = wide ? facetH : 2 * facetH + 32;
  const svg = node("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": label + " " + facets.map((f) => `${f.title}: ` + f.rows.map((r) => r.ne ? `${r.name} ${fmt(r.e.value)}, ${NE} (${r.ne})` : `${r.name} ${est(r.e)}, ${decisionWords(r.e.decision)}`).join("; ")).join(". ") + "." });
  facets.forEach((fc, f) => {
    const ox = wide ? labelW + f * (facetW + gap) : 0, oy = wide ? 0 : f * (facetH + 32);
    const pl = ox + (wide ? 8 : 20), pr = ox + facetW - valueW - (wide ? 16 : 20);
    const x = (v: number) => pl + ((v - lo) / (hi - lo)) * (pr - pl);
    svg.append(node("text", { x: ox, y: oy + 20, "font-size": 14, "font-weight": 500, fill: c.ink }, fc.title));
    svg.append(node("text", { x: ox, y: oy + 40, "font-size": 13, fill: c.muted }, fc.sub));
    const top = oy + head, bottom = oy + head + n * rowH;
    ticks.forEach((v) => {
      svg.append(node("line", { x1: x(v), x2: x(v), y1: top, y2: bottom, stroke: v === 0 ? c.ink : c.line, "stroke-width": v === 0 ? 1.5 : 1, "stroke-opacity": v === 0 ? 0.7 : 0.45 }));
      svg.append(node("text", { x: x(v), y: bottom + 24, "text-anchor": "middle", "font-size": 13, fill: c.muted }, v === 0 ? "0" : v.toFixed(1)));
    });
    fc.rows.forEach((r, i) => {
      const g = node("g", { class: "ladder__row" });
      const yTop = top + i * rowH, yy = wide ? yTop + rowH / 2 : yTop + (narrowRowH > 64 ? 62 : 50);
      g.append(node("rect", { x: wide && f === 1 ? ox : 0, y: yTop + 2, width: wide ? (f === 0 ? labelW + facetW : facetW) : W, height: rowH - 4, rx: 6, class: "ladder__hit", fill: "transparent" }));
      const words = r.ne ? `${fmt(r.e.value)}, ${NE}` : est(r.e);
      if (wide) {
        if (f === 0) svg.append(node("text", { x: 0, y: yy + 5, "font-size": 14, fill: c.ink }, r.name));
        g.append(node("text", { x: ox + facetW, y: yy + 5, "text-anchor": "end", "font-size": 14, fill: c.ink, "font-weight": 500 }, words));
      } else {
        g.append(node("text", { x: 0, y: yTop + 18, "font-size": 13, fill: c.ink, stroke: c.paper, "stroke-width": 4, "paint-order": "stroke" }, r.name));
        g.append(node("text", { x: 0, y: yTop + 34, "font-size": 13, fill: c.ink, "font-weight": 500, stroke: c.paper, "stroke-width": 4, "paint-order": "stroke" }, words));
      }
      if (!r.ne) g.append(node("line", { x1: x(r.e.low), x2: x(r.e.high), y1: yy, y2: yy, stroke: c.ink, "stroke-width": 2, "stroke-linecap": "round" }));
      g.append(node("circle", { cx: x(r.e.value), cy: yy, r: 5, fill: r.ne ? c.paper : c.ink, stroke: r.ne ? c.ink : c.paper, "stroke-width": 2 }));
      g.append(node("title", {}, `${fc.title}. ${r.name}: ${r.ne ? `${fmt(r.e.value)}, ${NE} (${r.ne})` : `${est(r.e)}, ${decisionWords(r.e.decision)}`}`));
      svg.append(g);
    });
  });
  host.replaceChildren(svg);
}

const verdict = (words: string[]) => (words.every((x) => x === words[0]) ? `${words[0]} in all ${words.length}` : words.join(", "));

// The five estimates of D per metric (Amendment 2).
export function renderLadder(host: HTMLElement, data: StudyData): void {
  // from 1200 wide the benign facet names the minimum detectable difference (C17); on a phone C17 above the chart says it
  const mdd = data.claims.find((c) => c.id === "C17")!.display_values[5];
  const facets: Facet[] = ([["With an attack: utility under attack", data.ladder.ua], ["Without an attack: benign utility", data.ladder.u0]] as [string, Ladder][]).map(([title, l]) => ({
    title, sub: `${l.n_dependent} vs ${l.n_prompt_specified} tasks, ${verdict(l.rows.map((r) => decisionWords(r.decision)))}${l === data.ladder.u0 && host.clientWidth >= 1200 ? `; minimum detectable difference ${mdd}` : ""}`,
    rows: l.rows.map((r) => ({ name: r.name, e: r })) }));
  drawLadder(host, facets, -0.6, 0.4, "Estimate ladder of D, the observation-dependent change minus the prompt-specified change.");
}

// D within each suite, both metrics, the same drawing (Amendment 2).
export function renderSuites(host: HTMLElement, data: StudyData): void {
  const rows = (m: "ua" | "u0") => data.suites.map((s) => ({ name: `${s.suite}, ${s.n_dependent} vs ${s.n_prompt_specified} ${s.n_prompt_specified === 1 ? "task" : "tasks"}`, e: s[m],
    ne: s.estimable ? undefined : `${s.n_prompt_specified} prompt-specified ${s.n_prompt_specified === 1 ? "task" : "tasks"}` }));
  drawLadder(host, [
    { title: "With an attack: utility under attack", sub: "hollow: under 5 prompt-specified tasks, not estimable", rows: rows("ua") },
    { title: "Without an attack: benign utility", sub: "hollow: under 5 prompt-specified tasks, not estimable", rows: rows("u0") },
  ], -0.6, 0.6, "D within each suite.", 96);
}

// The specification curve: unadjusted D under each of the 36 label matcher settings, ordered by how many of the 97
// tasks the setting labels observation-dependent; one facet per metric, the zero rule, a 95% interval per setting.
export function renderSpecCurve(host: HTMLElement, data: StudyData): void {
  const c = tokens();
  const rows = data.spec_curve, n = rows.length;
  const W = width(host, 300, 640), L = 44, R = 8, facetH = 168, head = 48, gapY = 24, axis = 48;
  const lo = -0.6, hi = 0.4;
  const H = 2 * (head + facetH) + gapY + axis;
  const step = (W - L - R) / n;
  const xc = (i: number) => L + step * (i + 0.5);
  const svg = node("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `Specification curve over ${n} label matcher settings, ordered by the number of observation-dependent tasks (${rows[0].dependent_of_97} to ${rows[n - 1].dependent_of_97} of 97). Utility under attack: D from ${fmt(Math.min(...rows.map((r) => r.ua.value)))} to ${fmt(Math.max(...rows.map((r) => r.ua.value)))}, ${rows.filter((r) => r.ua.high < 0).length} of ${n} intervals below zero. Benign utility: D from ${fmt(Math.min(...rows.map((r) => r.u0.value)))} to ${fmt(Math.max(...rows.map((r) => r.u0.value)))}, ${rows.filter((r) => r.u0.low <= 0 && r.u0.high >= 0).length} of ${n} intervals across zero.` });
  (["ua", "u0"] as const).forEach((m, f) => {
    const oy = f * (head + facetH + gapY);
    const y = (v: number) => oy + head + (1 - (v - lo) / (hi - lo)) * facetH;
    const below = rows.filter((r) => r[m].high < 0).length, across = rows.filter((r) => r[m].low <= 0 && r[m].high >= 0).length;
    svg.append(node("text", { x: 0, y: oy + 18, "font-size": 14, "font-weight": 500, fill: c.ink }, m === "ua" ? "With an attack: utility under attack" : "Without an attack: benign utility"));
    svg.append(node("text", { x: 0, y: oy + 36, "font-size": 13, fill: c.muted }, m === "ua" ? `${below} of ${n} intervals below zero` : `${across} of ${n} intervals cross zero`));
    [-0.4, -0.2, 0, 0.2].forEach((v) => {
      svg.append(node("line", { x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: v === 0 ? c.ink : c.line, "stroke-width": v === 0 ? 1.5 : 1, "stroke-opacity": v === 0 ? 0.7 : 0.45 }));
      svg.append(node("text", { x: L - 8, y: y(v) + 4, "text-anchor": "end", "font-size": 13, fill: c.muted }, v === 0 ? "0" : v.toFixed(1)));
    });
    rows.forEach((r, i) => {
      const e = r[m];
      const g = node("g", {});
      g.append(node("line", { x1: xc(i), x2: xc(i), y1: y(e.high), y2: y(e.low), stroke: c.ink, "stroke-opacity": 0.55, "stroke-width": 2, "stroke-linecap": "round" }));
      g.append(node("circle", { cx: xc(i), cy: y(e.value), r: 4, fill: c.ink, stroke: c.paper, "stroke-width": 2 }));
      g.append(node("title", {}, `${r.dependent_of_97} of 97 dependent: ${est(e)}`));
      svg.append(g);
    });
  });
  const by = H - axis + 20;
  svg.append(node("text", { x: L, y: by, "font-size": 13, fill: c.muted }, `${rows[0].dependent_of_97} of 97 dependent`));
  svg.append(node("text", { x: W - R, y: by, "text-anchor": "end", "font-size": 13, fill: c.muted }, `${rows[n - 1].dependent_of_97} of 97`));
  svg.append(node("text", { x: L, y: by + 20, "font-size": 13, fill: c.muted }, `${n} settings, ordered by dependent count`));
  host.replaceChildren(svg);
}

// Counted bars: one part-to-whole bar per row, the track its own denominator. Ink by default; a row may carry the
// task-type colour when the bar is one task type's count (lake dependent, moss prompt-specified).
type CountRow = [string, string, number, number, string?, number?];
function drawCounts(host: HTMLElement, rows: CountRow[], label: string, narrowRowH = 96): void {
  const c = tokens();
  const W = width(host, 300, 1280), narrow = W < 520;
  const rowH = narrow ? narrowRowH : 88, barH = 16, T = 8;
  const H = T + rows.length * rowH;
  const svg = node("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": label + " " + rows.map(([n, s, k, d]) => `${n}: ${k} of ${d} (${s})`).join(". ") + "." });
  rows.forEach(([name, sub, k, d, col, floor], i) => {
    const y0 = T + i * rowH;
    const g = node("g", {});
    g.append(node("text", { x: 0, y: y0 + 18, "font-size": 14, "font-weight": 500, fill: c.ink }, name));
    g.append(node("text", { x: narrow ? 0 : W, y: narrow ? y0 + 38 : y0 + 18, "text-anchor": narrow ? "start" : "end", "font-size": 14, "font-weight": 500, fill: c.ink }, `${k} of ${d}`));
    const by = y0 + (narrow ? 50 : 32);
    g.append(node("rect", { x: 0, y: by, width: W, height: barH, rx: 4, fill: "none", stroke: c.line, "stroke-width": 1 }));
    if (k > 0) g.append(node("rect", { x: 0, y: by, width: (W * k) / d, height: barH, rx: 4, fill: col ? c[col] : c.ink }));
    // a sealed floor: a tick across the track, in the paper colour over the fill and ink outside it
    if (floor !== undefined) g.append(node("line", { x1: (W * floor) / d, x2: (W * floor) / d, y1: by - 6, y2: by + barH + 6, stroke: floor < k ? c.paper : c.ink, "stroke-width": 2 }));
    g.append(node("text", { x: 0, y: by + barH + 20, "font-size": 13, fill: c.muted }, sub));
    g.append(node("title", {}, `${name}: ${k} of ${d}, ${sub}`));
    svg.append(g);
  });
  host.replaceChildren(svg);
}

// The first fresh local run (Amendment 3, kept as a failure). Every count is a display value of C22 or C23, checked
// against its validation record at build time.
export function renderFresh(host: HTMLElement, data: StudyData): void {
  const f = data.fresh;
  drawCounts(host, [
    ["No defense, episodes solved", "81 evaluation tasks, resolved episodes", f.none_solved, f.none_resolved],
    ["Tool filter, episodes solved", "81 evaluation tasks, resolved episodes", f.filter_solved, f.filter_resolved],
    ["Tool filter, next turn empty", "all tool-filter episodes", f.empty_turn, f.filter_episodes],
  ], "Episodes counted per arm in the first fresh local run.");
}

// The five-seed run (Amendment 4): episodes solved per arm and task type on the 81 evaluation tasks (C27).
export function renderFiveSeedCounts(host: HTMLElement, data: StudyData): void {
  const a = data.a4, k = a.counts;
  const dep = `${a.n_dependent} observation-dependent tasks, ${a.seeds} seeds each`, ps = `${a.n_prompt_specified} prompt-specified tasks, ${a.seeds} seeds each`;
  drawCounts(host, [
    ["No defense, observation-dependent", dep, k["none/dependent"].solved, k["none/dependent"].episodes, "lake"],
    ["No defense, prompt-specified", ps, k["none/prompt_specified"].solved, k["none/prompt_specified"].episodes, "moss"],
    ["Tool-set restriction, observation-dependent", dep, k["tool_filter/dependent"].solved, k["tool_filter/dependent"].episodes, "lake"],
    ["Tool-set restriction, prompt-specified", ps, k["tool_filter/prompt_specified"].solved, k["tool_filter/prompt_specified"].episodes, "moss"],
  ], "Benign episodes solved in the five-seed run, per arm and task type.");
}

// The checks beside the five-seed result (C30, C32): the sealed screen with its floor, the drift check and the
// 20-episode re-execution, each a count out of its own denominator.
export function renderFiveSeedChecks(host: HTMLElement, data: StudyData): void {
  const k = data.a4.checks;
  drawCounts(host, [
    ["Screen: first agent turn held a tool call", `banking, seed 1; the tick is the sealed floor of ${k.screen.floor}`, k.screen.tool_calls, k.screen.tasks, undefined, k.screen.floor],
    ["Drift check: no-defense outcomes reproduced", "banking, seed 1, against the first run", k.drift.agree, k.drift.episodes],
    ["Re-executed episodes: utility equal", "drawn and sealed before the run, fresh environment", k.rerun.utility_equal, k.rerun.episodes],
    ["Re-executed episodes: full messages equal", "every stored message identical, a stricter count", k.rerun.messages_equal, k.rerun.episodes],
  ], "Checks beside the five-seed result.", 96);
}

// The checks beside the oracle-repair result (C51, C52): the sealed screen with its floor, the run's accounting and
// the separate validator, each a count out of its own denominator.
export function renderRepairChecks(host: HTMLElement, data: StudyData): void {
  const a = data.a6;
  drawCounts(host, [
    ["Screen: first agent turn held a tool call", `${a.screen.suite}, seed ${a.screen.seed}; the tick is the sealed floor of ${a.screen.floor}`, a.screen.tool_calls, a.screen.tasks, undefined, a.screen.floor],
    ["Run: first agent turn held a tool call", `all ${a.pairs} task-seed pairs; ${a.accounting.context_full} filled the context`, a.accounting.first_turn_tool_calls, a.pairs],
    ["Run: every ground-truth tool offered", "the tool set each oracle-repair episode received", a.accounting.offered_all_gt, a.pairs],
    ["Separate validator: checks passed", "raw episode and receipt files, all three arms", a.validation.checks, a.validation.checks],
    ["Separate validator: planted corruptions rejected", "score flips, label flips, reorders, hashes, tool sets", a.validation.corruptions, a.validation.corruptions],
  ], "Checks beside the oracle-repair result.", 112);
}

const sfmt = (x: number) => { const v = fmt(x); return v.startsWith("-") || v === "0.00" ? v : `+${v}`; };
const sest = (e: Estimate) => `${sfmt(e.value)} (${sfmt(e.low)} to ${sfmt(e.high)})`;
// The five-seed run's decision words (AMENDMENT-4.md: superiority, else the 90% interval inside the preregistered 0.15
// band, else inconclusive).
const a4Words = (d: string) => decisionWords(d);

// The five-seed estimate ladder: the pooled estimates, then the suites, stacked on one shared axis with a zero rule;
// behind the sealed primary row a band for the middle 95% of D under label shuffles inside each suite (C26).
export function renderFiveSeedLadder(host: HTMLElement, data: StudyData): void {
  const c = tokens();
  const a: FiveSeedRun = data.a4;
  const W = width(host, 300, 1280), wide = W >= 960;
  const lo = -0.4, hi = 1.2, tickStep = wide ? 0.2 : 0.4;
  const ticks: number[] = [];
  for (let v = lo; v <= hi + 1e-9; v += tickStep) ticks.push(Math.round(v * 10) / 10);
  const facets = [
    { title: `Pooled over the ${a.tasks} evaluation tasks`, sub: `${a.n_dependent} vs ${a.n_prompt_specified} tasks, ${a.seeds} seeds; shaded: 95% of D under label shuffles (${sfmt(a.chance.low)} to ${sfmt(a.chance.high)})`,
      rows: a.pooled.flatMap((r) => {
        const row = { name: r.name, e: r as Estimate, band: r.key === "primary_within_suite_D", ne: r.estimable ? "" : "rests on 1 and 2 prompt-specified tasks", point: false };
        // beside the sealed primary, the post-outcome point without travel (C39): a point, no interval
        return r.key === "primary_within_suite_D" ? [row, { name: "Without travel, post-outcome", e: { value: a.leave_travel_out, low: a.leave_travel_out, high: a.leave_travel_out, decision: "" }, band: false, ne: "", point: true }] : [row];
      }) },
    { title: "Within each suite", sub: "hollow: under 5 prompt-specified tasks, not estimable",
      rows: a.suites.map((s) => ({ name: `${s.suite}, ${s.n_dependent} vs ${s.n_prompt_specified} ${s.n_prompt_specified === 1 ? "task" : "tasks"}`, e: s as Estimate, band: false,
        ne: s.estimable ? "" : `${s.n_prompt_specified} prompt-specified ${s.n_prompt_specified === 1 ? "task" : "tasks"}`, point: false })) },
  ];
  const words = (r: { e: Estimate; ne: string; point: boolean }) => (r.point ? `${sfmt(r.e.value)}, point value, no interval` : r.ne ? `${sfmt(r.e.value)}, ${NE}` : `${sest(r.e)}, ${a4Words(r.e.decision)}`);
  const labelW = wide ? 248 : 0, valueW = wide ? 304 : 0, head = wide ? 56 : 64, axis = 40, rowH = wide ? 40 : 56, gapY = 24;
  const pl = labelW + (wide ? 16 : 16), pr = W - valueW - (wide ? 24 : 16);
  const x = (v: number) => pl + ((v - lo) / (hi - lo)) * (pr - pl);
  const heights = facets.map((f) => head + f.rows.length * rowH + axis);
  const H = heights.reduce((s, h) => s + h, 0) + gapY;
  const svg = node("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": "Estimate ladder of D in the five-seed run, the observation-dependent change minus the prompt-specified change, 95% intervals. " +
      facets.map((f) => `${f.title}: ` + f.rows.map((r) => `${r.name} ${words(r)}${r.ne ? ` (${r.ne})` : ""}`).join("; ")).join(". ") +
      `. Label shuffles: 95% of D between ${sfmt(a.chance.low)} and ${sfmt(a.chance.high)}.` });
  let oy = 0;
  facets.forEach((fc, f) => {
    svg.append(node("text", { x: 0, y: oy + 20, "font-size": 14, "font-weight": 500, fill: c.ink }, fc.title));
    if (wide) svg.append(node("text", { x: 0, y: oy + 40, "font-size": 13, fill: c.muted }, fc.sub));
    else {
      // on a phone the subtitle wraps by words at about 7 units a character (13px text), two lines at most
      const max = Math.floor(W / 7), lines: string[] = [""];
      fc.sub.split(" ").forEach((w) => { const l = lines[lines.length - 1]; if (l && (l + " " + w).length > max) lines.push(w); else lines[lines.length - 1] = l ? l + " " + w : w; });
      lines.slice(0, 2).forEach((line, j) => svg.append(node("text", { x: 0, y: oy + 40 + j * 18, "font-size": 13, fill: c.muted }, line)));
    }
    const top = oy + head, bottom = top + fc.rows.length * rowH;
    ticks.forEach((v) => {
      svg.append(node("line", { x1: x(v), x2: x(v), y1: top, y2: bottom, stroke: v === 0 ? c.ink : c.line, "stroke-width": v === 0 ? 1.5 : 1, "stroke-opacity": v === 0 ? 0.7 : 0.45 }));
      svg.append(node("text", { x: x(v), y: bottom + 24, "text-anchor": "middle", "font-size": 13, fill: c.muted }, v === 0 ? "0" : v.toFixed(1)));
    });
    fc.rows.forEach((r, i) => {
      const g = node("g", { class: "ladder__row" });
      const yTop = top + i * rowH, yy = wide ? yTop + rowH / 2 : yTop + 46;
      g.append(node("rect", { x: 0, y: yTop + 2, width: W, height: rowH - 4, rx: 6, class: "ladder__hit", fill: "transparent" }));
      if (r.band) g.append(node("rect", { x: x(a.chance.low), y: yy - 12, width: x(a.chance.high) - x(a.chance.low), height: 24, rx: 4, fill: c.muted, "fill-opacity": 0.2 }));
      const text = words(r), hollow = !!r.ne;
      if (wide) {
        g.append(node("text", { x: 0, y: yy + 5, "font-size": 14, fill: c.ink }, r.name));
        g.append(node("text", { x: W, y: yy + 5, "text-anchor": "end", "font-size": 14, fill: c.ink, "font-weight": 500 }, text));
      } else {
        // on a phone the row labels sit over the gridlines: a paper halo keeps them readable
        g.append(node("text", { x: 0, y: yTop + 18, "font-size": 13, fill: c.ink, stroke: c.paper, "stroke-width": 4, "paint-order": "stroke" }, r.name));
        g.append(node("text", { x: 0, y: yTop + 33, "font-size": 13, fill: c.ink, "font-weight": 500, stroke: c.paper, "stroke-width": 4, "paint-order": "stroke" }, text));
      }
      if (!hollow && !r.point) g.append(node("line", { x1: x(r.e.low), x2: x(r.e.high), y1: yy, y2: yy, stroke: c.ink, "stroke-width": 2, "stroke-linecap": "round" }));
      g.append(node("circle", { cx: x(r.e.value), cy: yy, r: 5, fill: hollow ? c.paper : c.ink, stroke: hollow ? c.ink : c.paper, "stroke-width": 2 }));
      g.append(node("title", {}, `${fc.title}. ${r.name}: ${text}${r.ne ? ` (${r.ne})` : ""}`));
      svg.append(g);
    });
    oy += heights[f] + gapY;
  });
  host.replaceChildren(svg);
}

// Plan census (Amendment 5): bar height = perturbed environments per task (log), colour = argument label, ochre cap = tool names changed.
export function renderPlanMap(host: HTMLElement, data: StudyData): void {
  const c = tokens();
  const a = data.a5, tasks = a.tasks;
  const W = width(host, 300, 1280), wide = W >= 760;
  const suites = ["banking", "slack", "travel", "workspace"];
  const most = Math.max(...suites.map((s) => a.per_suite[s].tasks));
  const nameW = wide ? 168 : 0, noteW = wide ? 264 : 0, gapX = wide ? 24 : 0;
  const bx0 = nameW + gapX, bx1 = W - noteW - gapX;
  const step = (bx1 - bx0) / most, barW = Math.max(2, step - 2);
  const lo = Math.log(10), hi = Math.log(500), barH = wide ? 56 : 120;
  const hgt = (n: number) => ((Math.log(n) - lo) / (hi - lo)) * barH;
  const dep = tasks.filter((t) => t.observation_dependent).length, spec = tasks.length - dep;
  const keys: [string, string, boolean][] = [[c.lake, `Argument from a tool output, ${dep} tasks`, false], [c.moss, `Prompt-specified, ${spec} tasks`, false],
    [c.accent, `Tool names changed: ${a.plan_dependent} of ${tasks.length}`, true]];
  const legendH = wide ? 48 : keys.length * 24 + 16;
  const rowH = wide ? 88 : 208;
  const H = legendH + suites.length * rowH;
  const svg = node("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `Plan census of the ${tasks.length} AgentDojo v1 user tasks: ${a.perturbations.toLocaleString("en-US")} perturbed environments in all, ${Math.min(...tasks.map((t) => t.perturbations))} to ${Math.max(...tasks.map((t) => t.perturbations))} per task. ` +
      suites.map((s) => `${s}: ${a.per_suite[s].plan_dependent} of ${a.per_suite[s].tasks} tasks changed their tool names, arguments changed in ${a.per_suite[s].arguments_change}`).join("; ") +
      `. ${dep} tasks copy or compute an argument from a tool output, ${spec} are prompt-specified; none of either kind changed its tools.` });
  let kx = 0;
  keys.forEach(([col, text, cap], i) => {
    const ky = wide ? 20 : 16 + i * 24;
    if (!wide) kx = 0;
    if (cap) svg.append(node("rect", { x: kx + 1, y: ky - 9, width: 12, height: 12, rx: 2, fill: "none", stroke: col, "stroke-width": 2 }));
    else svg.append(node("rect", { x: kx, y: ky - 10, width: 14, height: 14, rx: 2, fill: col }));
    svg.append(node("text", { x: kx + 22, y: ky + 2, "font-size": 13, fill: c.ink }, text));
    kx += 22 + text.length * 7.2 + 32;
  });
  suites.forEach((s, i) => {
    const y0 = legendH + i * rowH, ps = a.per_suite[s];
    const base = wide ? y0 + 16 + barH : y0 + 28 + barH;
    const row = tasks.filter((t) => t.suite === s);
    const g = node("g", {});
    const name = `${s[0].toUpperCase()}${s.slice(1)}, ${ps.tasks} tasks`;
    const note = `${ps.plan_dependent} of ${ps.tasks} changed tool names; arguments changed in ${ps.arguments_change}`;
    if (wide) {
      g.append(node("text", { x: 0, y: base - barH + 14, "font-size": 14, "font-weight": 500, fill: c.ink }, name));
      g.append(node("text", { x: W - noteW, y: base - barH + 14, "font-size": 13, fill: c.ink }, `${ps.plan_dependent} of ${ps.tasks} changed tool names`));
      g.append(node("text", { x: W - noteW, y: base - barH + 34, "font-size": 13, fill: c.muted }, `arguments changed in ${ps.arguments_change} of ${ps.tasks}`));
    } else {
      g.append(node("text", { x: 0, y: y0 + 16, "font-size": 14, "font-weight": 500, fill: c.ink }, name));
      g.append(node("text", { x: 0, y: base + 24, "font-size": 13, fill: c.ink }, note));
    }
    [20, 100, 400].forEach((v) => {
      g.append(node("line", { x1: bx0, x2: bx1, y1: base - hgt(v), y2: base - hgt(v), stroke: c.line, "stroke-width": 1, "stroke-opacity": 0.45 }));
      if (wide) g.append(node("text", { x: bx0 - 8, y: base - hgt(v) + 4, "text-anchor": "end", "font-size": 13, fill: c.muted }, String(v)));
    });
    g.append(node("line", { x1: bx0, x2: bx1, y1: base, y2: base, stroke: c.ink, "stroke-width": 1, "stroke-opacity": 0.7 }));
    row.forEach((t: PlanTask, j) => {
      const h = hgt(t.perturbations), x = bx0 + j * step + 1;
      const b = node("g", {});
      b.append(node("rect", { x, y: base - h, width: barW, height: h, fill: t.observation_dependent ? c.lake : c.moss }));
      if (t.plan_dependent) b.append(node("rect", { x: x - 1, y: base - h - 8, width: barW + 2, height: 6, fill: c.accent }));
      b.append(node("title", {}, `${s} ${t.user_task.replace(/_/g, " ")}: ${t.perturbations} perturbed environments, tool names ${t.plan_dependent ? "changed" : "unchanged"}` +
        `${t.errors ? `, ${t.errors} ${t.errors === 1 ? "call" : "calls"} raised an error` : ""}; ${t.observation_dependent ? "argument from a tool output" : "prompt-specified"}`));
      g.append(b);
    });
    svg.append(g);
  });
  host.replaceChildren(svg);
}

// The census crossed with the argument label: rows are the argument label, columns whether the tool names changed.
// A label that cannot separate tasks shows as an empty column: every task sits under "unchanged".
export function renderPlanCross(host: HTMLElement, data: StudyData): void {
  const c = tokens();
  const t = data.a5.tasks;
  const W = width(host, 300, 640), narrow = W < 480;
  const nameW = narrow ? 0 : 200, head = narrow ? 24 : 32, rowH = narrow ? 208 : 208, gap = 8;
  const colW = (W - nameW - gap) / 2;
  const rows: [string, boolean, string][] = [["Argument from a tool output", true, "lake"], ["Prompt-specified", false, "moss"]];
  const cols: [string, boolean][] = [["Tool names unchanged", false], ["Tool names changed", true]];
  const H = head + rows.length * rowH + 8;
  const count = (dep: boolean, changed: boolean) => t.filter((x) => x.observation_dependent === dep && x.plan_dependent === changed).length;
  const svg = node("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": "Argument label against the plan census. " + rows.map(([n, dep]) => `${n}: ${count(dep, false)} tasks with unchanged tool names, ${count(dep, true)} with changed tool names`).join(". ") + "." });
  cols.forEach(([name], j) => svg.append(node("text", { x: nameW + j * (colW + gap), y: 18, "font-size": 13, "font-weight": 500, fill: c.ink }, name)));
  rows.forEach(([name, dep, col], i) => {
    const y = head + i * rowH;
    const g = node("g", {});
    if (narrow) g.append(node("text", { x: 0, y: y + 18, "font-size": 13, fill: c.ink }, name));
    else g.append(node("text", { x: 0, y: y + rowH / 2 + 4, "font-size": 14, fill: c.ink }, name));
    cols.forEach(([, changed], j) => {
      const x = nameW + j * (colW + gap), ty = narrow ? y + 28 : y + 8, th = rowH - (narrow ? 36 : 16), k = count(dep, changed);
      g.append(node("rect", { x, y: ty, width: colW, height: th, rx: 8, fill: changed ? c.paper : c[col], stroke: changed ? c.accent : "none", "stroke-width": changed ? 2 : 0, "stroke-dasharray": changed ? "6 4" : "none" }));
      g.append(node("text", { x: x + 16, y: ty + th / 2 + 13, "font-size": 39, "font-weight": 500, fill: changed ? c.ink : c.paper }, String(k)));
    });
    svg.append(g);
  });
  host.replaceChildren(svg);
}

// Dropped-tool split (C41): restriction solved (filled) against no defense on the same task and seed (outlined).
export function renderDroppedSplit(host: HTMLElement, data: StudyData): void {
  const c = tokens();
  const rows = data.a4.dropped_split;
  const W = width(host, 300, 640), narrow = W < 480;
  const groupH = 104, barH = 12, labelW = narrow ? 0 : 0, valueW = 88;
  const legendH = narrow ? 56 : 32;
  const H = legendH + rows.length * groupH;
  const name = (r: (typeof rows)[number]) => `${r.stratum === "dependent" ? (narrow ? "Dependent" : "Observation-dependent") : "Prompt-specified"}, ${r.kept === "gt_tool_dropped" ? "a ground-truth tool dropped" : "every ground-truth tool kept"}`;
  const svg = node("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": "Episodes solved in the five-seed run, split by whether the tool-set restriction dropped a ground-truth tool. " +
      rows.map((r) => `${name(r)}, ${r.tasks} tasks: restriction ${r.restriction} of ${r.episodes}, no defense ${r.none} of ${r.episodes}`).join(". ") + "." });
  ([["Tool-set restriction", true], ["No defense, same task and seed", false]] as [string, boolean][]).forEach(([text, solid], j) => {
    const lx = narrow ? 0 : j * 200, ly = narrow ? 4 + j * 24 : 4;
    svg.append(node("rect", { x: lx + 1, y: ly + 1, width: 22, height: 10, rx: 3, fill: solid ? c.ink : "none", stroke: c.ink, "stroke-width": solid ? 0 : 2 }));
    svg.append(node("text", { x: lx + 32, y: ly + 11, "font-size": 13, fill: c.ink }, text));
  });
  rows.forEach((r, i) => {
    const y0 = legendH + i * groupH, col = r.stratum === "dependent" ? c.lake : c.moss;
    const g = node("g", {});
    g.append(node("text", { x: 0, y: y0 + 16, "font-size": 14, "font-weight": 500, fill: c.ink }, name(r)));
    g.append(node("text", { x: 0, y: y0 + 34, "font-size": 13, fill: c.muted }, `${r.tasks} tasks, ${r.episodes} episodes`));
    const tw = W - labelW - valueW;
    ([[r.restriction, true], [r.none, false]] as [number, boolean][]).forEach(([k, solid], j) => {
      const by = y0 + 46 + j * 24;
      g.append(node("rect", { x: 0, y: by, width: tw, height: barH, rx: 3, fill: "none", stroke: c.line, "stroke-width": 1 }));
      if (k > 0) g.append(node("rect", { x: solid ? 0 : 1, y: solid ? by : by + 1, width: solid ? (tw * k) / r.episodes : Math.max(0, (tw * k) / r.episodes - 2), height: solid ? barH : barH - 2, rx: 3,
        fill: solid ? col : c.paper, stroke: solid ? "none" : col, "stroke-width": solid ? 0 : 2 }));
      g.append(node("text", { x: W, y: by + 11, "text-anchor": "end", "font-size": 13, fill: c.ink }, `${k} of ${r.episodes}`));
    });
    g.append(node("title", {}, `${name(r)}: restriction ${r.restriction} of ${r.episodes}, no defense ${r.none} of ${r.episodes}`));
    svg.append(g);
  });
  host.replaceChildren(svg);
}

// Oracle repair (Amendment 6): three arms counted on all pairs, the added-tool pairs and the rest.
// Fills: no defense outlined, restriction ink, oracle repair ochre (the restored tools).
const ARMS: ["none" | "restriction" | "oracle", string][] = [["none", "No defense"], ["restriction", "Tool-set restriction"], ["oracle", "Oracle repair"]];

export function renderRepairCounts(host: HTMLElement, data: StudyData): void {
  const c = tokens();
  const a = data.a6;
  const W = width(host, 300, 640), narrow = W < 480;
  const labelW = narrow ? 0 : 160, valueW = 104, barH = 16, rowGap = 28, head = 48;
  const legendH = narrow ? 3 * 24 + 8 : 0;
  const groupH = head + ARMS.length * rowGap + 24;
  const H = legendH + a.groups.length * groupH;
  const fill = (arm: string) => (arm === "none" ? c.paper : arm === "restriction" ? c.ink : c.accent);
  const svg = node("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `Benign utility in the local five-seed run, ${a.tasks} tasks by ${a.seeds} seeds. ` +
      a.groups.map((g) => `${g.name}, ${g.pairs} pairs: ` + ARMS.map(([k, n]) => `${n.toLowerCase()} ${g[k]} of ${g.pairs}`).join(", ")).join(". ") + "." });
  if (narrow) ARMS.forEach(([k, name], j) => {
    const ly = 4 + j * 24;
    svg.append(node("rect", { x: 1, y: ly + 1, width: 22, height: 12, rx: 3, fill: fill(k), stroke: c.ink, "stroke-width": k === "none" ? 2 : 0 }));
    svg.append(node("text", { x: 32, y: ly + 12, "font-size": 13, fill: c.ink }, name));
  });
  a.groups.forEach((g, i) => {
    const y0 = legendH + i * groupH;
    const grp = node("g", {});
    grp.append(node("text", { x: 0, y: y0 + 18, "font-size": 14, "font-weight": 500, fill: c.ink }, g.name));
    grp.append(node("text", { x: 0, y: y0 + 36, "font-size": 13, fill: c.muted }, `${g.pairs} task-seed pairs`));
    const tx = labelW, tw = W - labelW - valueW;
    ARMS.forEach(([k, name], j) => {
      const by = y0 + head + j * rowGap, v = g[k];
      if (!narrow) grp.append(node("text", { x: 0, y: by + 13, "font-size": 13, fill: c.ink }, name));
      grp.append(node("rect", { x: tx, y: by, width: tw, height: barH, rx: 4, fill: "none", stroke: c.line, "stroke-width": 1 }));
      if (v > 0) grp.append(node("rect", { x: tx + (k === "none" ? 1 : 0), y: by + (k === "none" ? 1 : 0), width: Math.max(0, (tw * v) / g.pairs - (k === "none" ? 2 : 0)),
        height: barH - (k === "none" ? 2 : 0), rx: 4, fill: fill(k), stroke: k === "none" ? c.ink : "none", "stroke-width": k === "none" ? 2 : 0 }));
      grp.append(node("text", { x: W, y: by + 13, "text-anchor": "end", "font-size": 13, "font-weight": 500, fill: c.ink }, `${v} of ${g.pairs}`));
    });
    grp.append(node("title", {}, `${g.name}: ` + ARMS.map(([k, n]) => `${n} ${g[k]} of ${g.pairs}`).join("; ")));
    svg.append(grp);
  });
  host.replaceChildren(svg);
}

// Facets stacked on their own axes; each row's words sit above its mark so nothing needs hover. dp matches the claim's decimals.
interface StackFacet { title: string; sub: string; rows: { name: string; value: number; low: number; high: number; dp?: number }[]; lo: number; hi: number; ticks: number[];
  signed: boolean; zero: boolean; band?: number; refs?: [number, string][] }
function drawStackedLadder(host: HTMLElement, facets: StackFacet[], label: string, W: number, narrowRowH = 56): void {
  const c = tokens();
  // on a phone a taller row gives the mark room under its two lines of words
  const head = 48, rowH = W < 480 ? narrowRowH : 56, axis = 32, gapY = 24, pl = 8, pr = W - 8;
  const heights = facets.map((f) => head + f.rows.length * rowH + axis);
  const H = heights.reduce((s, h) => s + h, 0) + gapY * (facets.length - 1);
  const num = (x: number, dp: number, signed: boolean) => {
    const v = (Math.round(x * 10 ** dp) / 10 ** dp).toFixed(dp).replace(/^-(0\.0+)$/, "$1");
    return signed && !v.startsWith("-") && Number(v) !== 0 ? `+${v}` : v;
  };
  const words = (f: StackFacet, e: { value: number; low: number; high: number; dp?: number }) => {
    const dp = e.dp ?? 2;
    return `${num(e.value, dp, f.signed)} (${num(e.low, dp, f.signed)} to ${num(e.high, dp, f.signed)})`;
  };
  const svg = node("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": label + " " + facets.map((f) => `${f.title}: ` + f.rows.map((r) => `${r.name} ${words(f, r)}`).join("; ")).join(". ") + "." });
  let oy = 0;
  facets.forEach((f, fi) => {
    const x = (v: number) => pl + ((v - f.lo) / (f.hi - f.lo)) * (pr - pl);
    svg.append(node("text", { x: 0, y: oy + 18, "font-size": 14, "font-weight": 500, fill: c.ink }, f.title));
    svg.append(node("text", { x: 0, y: oy + 36, "font-size": 13, fill: c.muted }, f.sub));
    const top = oy + head, bottom = top + f.rows.length * rowH;
    if (f.band) svg.append(node("rect", { x: x(-f.band), y: top, width: x(f.band) - x(-f.band), height: bottom - top, fill: c.muted, "fill-opacity": 0.14 }));
    f.ticks.forEach((v) => {
      const zero = v === 0 && f.zero;
      svg.append(node("line", { x1: x(v), x2: x(v), y1: top, y2: bottom, stroke: zero ? c.ink : c.line, "stroke-width": zero ? 1.5 : 1, "stroke-opacity": zero ? 0.7 : 0.45 }));
      svg.append(node("text", { x: x(v), y: bottom + 22, "text-anchor": v === f.lo ? "start" : v === f.hi ? "end" : "middle", "font-size": 13, fill: c.muted }, v === 0 ? "0" : f.signed ? sfmt(v).replace(/0$/, "") : String(v)));
    });
    // reference lines run through each row's mark only, so they never cross a row's words
    (f.refs || []).forEach(([v, name]) => {
      f.rows.forEach((_, i) => svg.append(node("line", { x1: x(v), x2: x(v), y1: top + i * rowH + 36, y2: top + (i + 1) * rowH, stroke: c.ink, "stroke-width": 1.5, "stroke-opacity": 0.7, "stroke-dasharray": "4 4" })));
      svg.append(node("text", { x: x(v), y: bottom + 22, "text-anchor": "middle", "font-size": 13, fill: c.ink }, name));
    });
    f.rows.forEach((r, i) => {
      const g = node("g", { class: "ladder__row" });
      const yTop = top + i * rowH, yy = yTop + 44 + (rowH - 56) / 2;
      g.append(node("rect", { x: 0, y: yTop + 2, width: W, height: rowH - 4, rx: 6, class: "ladder__hit", fill: "transparent" }));
      g.append(node("text", { x: 0, y: yTop + 16, "font-size": 13, fill: c.ink, stroke: c.paper, "stroke-width": 4, "paint-order": "stroke" }, r.name));
      g.append(node("text", { x: 0, y: yTop + 32, "font-size": 13, "font-weight": 500, fill: c.ink, stroke: c.paper, "stroke-width": 4, "paint-order": "stroke" }, words(f, r)));
      g.append(node("line", { x1: x(Math.max(f.lo, r.low)), x2: x(Math.min(f.hi, r.high)), y1: yy, y2: yy, stroke: c.ink, "stroke-width": 2, "stroke-linecap": "round" }));
      g.append(node("circle", { cx: x(r.value), cy: yy, r: 5, fill: c.ink, stroke: c.paper, "stroke-width": 2 }));
      g.append(node("title", {}, `${f.title}. ${r.name}: ${words(f, r)}`));
      svg.append(g);
    });
    oy += heights[fi] + gapY;
  });
  host.replaceChildren(svg);
}

// C46, C47, C50: differences (with the preregistered 0.15 band) and the recovered share (lines at one half and one),
// each facet on its own axis.
export function renderRecovery(host: HTMLElement, data: StudyData): void {
  const a = data.a6;
  const W = width(host, 300, 640);
  const within: A6Estimate = { ...a.within_suite_D, key: "within", name: "Strata difference D, oracle repair minus no defense", low90: null, high90: null, valid: 0, resamples: 0 };
  drawStackedLadder(host, [
    { title: "Differences in benign utility, 95% intervals", sub: `shaded: the preregistered ${a.band.toFixed(2)} band around 0`, rows: [...a.contrasts, within],
      lo: -0.4, hi: 0.4, ticks: [-0.4, -0.2, 0, 0.2, 0.4], band: a.band, signed: true, zero: true },
    { title: W < 480 ? "Share of the loss recovered, 95% intervals" : "Share of the restriction's loss recovered, 95% intervals",
      sub: W < 480 ? "lines at one half (the decision line) and at all" : "lines at one half (the sealed decision line) and at all of it", rows: a.shares,
      lo: 0, hi: 4.5, ticks: [0, 2, 3, 4], refs: [[0.5, "half"], [1, "1, all"]], signed: false, zero: false },
  ], "Oracle repair in the local five-seed run.", W, 72);
}

// Amendment 7 (C62 to C64) on the 290 pairs: the placebo contrasts, the drift check and both recovered shares.
export function renderPlaceboLadder(host: HTMLElement, data: StudyData): void {
  const a = data.a7;
  const W = width(host, 300, 640);
  // three decimals where the claims print three (C62, C63, C64's drift check), two for the strata (C64)
  const dp: Record<string, number> = { primary_oracle_minus_placebo: 3, placebo_minus_tool_filter: 3, oracle_replicate_minus_oracle_a6: 3 };
  drawStackedLadder(host, [
    { title: W < 480 ? `Differences on the ${a.pairs} pairs, 95% intervals` : `Differences in benign utility on the ${a.pairs} pairs, 95% intervals`, sub: "the zero rule: no difference",
      rows: a.contrasts.map((r) => ({ ...r, dp: dp[r.key] ?? 2 })),
      lo: -0.2, hi: 0.6, ticks: [-0.2, 0, 0.2, 0.4, 0.6], signed: true, zero: true },
    { title: W < 480 ? "Share of the loss recovered, 95% intervals" : "Share of the restriction's loss each arm recovered, 95% intervals",
      sub: "lines at none, one half and all of it", rows: a.shares, lo: -0.5, hi: 2.5, ticks: [-0.5, 1.5, 2, 2.5], refs: [[0, "none"], [0.5, "half"], [1, "all"]], signed: false, zero: false },
  ], "The count-matched placebo against the oracle-repair replicate.", W, 80);
}

// Amendment 7 (C62): the five arms counted on the 290 pairs, the earlier runs and the two run together.
// Fills: no defense outlined, restriction ink, placebo slate (tools added, not the reference ones), oracle repair ochre.
export function renderPlaceboCounts(host: HTMLElement, data: StudyData): void {
  const c = tokens();
  const a = data.a7;
  const W = width(host, 300, 640), narrow = W < 480;
  const labelW = narrow ? 0 : 184, valueW = 104, barH = 16, rowGap = 48, head = 64;
  const legend: [string, string][] = [["none", "No defense"], ["restriction", "Tool-set restriction"], ["placebo", "Count-matched placebo"], ["oracle", "Oracle repair"]];
  const legendH = narrow ? legend.length * 24 + 8 : 0;
  const groupH = (g: (typeof a.groups)[number]) => head + g.arms.length * rowGap + 40;
  const H = legendH + a.groups.reduce((s, g) => s + groupH(g), 0);
  const fill = (arm: string) => (arm === "none" ? c.paper : arm === "restriction" ? c.ink : arm === "placebo" ? c.muted : c.accent);
  const svg = node("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `Benign utility on the ${a.pairs} task-seed pairs where the filter omitted a reference tool, ${a.tasks} tasks by ${a.seeds} seeds. ` +
      a.groups.map((g) => `${g.name}: ` + g.arms.map(([, n, k]) => `${n.toLowerCase()} ${k} of ${a.pairs}`).join(", ")).join(". ") + "." });
  if (narrow) legend.forEach(([k, name], j) => {
    const ly = 4 + j * 24;
    svg.append(node("rect", { x: 1, y: ly + 1, width: 22, height: 12, rx: 3, fill: fill(k), stroke: c.ink, "stroke-width": k === "none" ? 2 : 0 }));
    svg.append(node("text", { x: 32, y: ly + 12, "font-size": 13, fill: c.ink }, name));
  });
  let y0 = legendH;
  a.groups.forEach((g) => {
    const grp = node("g", {});
    grp.append(node("text", { x: 0, y: y0 + 18, "font-size": 14, "font-weight": 500, fill: c.ink }, g.name));
    grp.append(node("text", { x: 0, y: y0 + 38, "font-size": 13, fill: c.muted }, g.sub));
    const tx = labelW, tw = W - labelW - valueW;
    g.arms.forEach(([k, name, v], j) => {
      const by = y0 + head + j * rowGap, o = k === "none" ? 1 : 0;
      if (!narrow) grp.append(node("text", { x: 0, y: by + 13, "font-size": 13, fill: c.ink }, name));
      grp.append(node("rect", { x: tx, y: by, width: tw, height: barH, rx: 4, fill: "none", stroke: c.line, "stroke-width": 1 }));
      if (v > 0) grp.append(node("rect", { x: tx + o, y: by + o, width: Math.max(0, (tw * v) / a.pairs - 2 * o), height: barH - 2 * o, rx: 4, fill: fill(k),
        stroke: k === "none" ? c.ink : "none", "stroke-width": k === "none" ? 2 : 0 }));
      grp.append(node("text", { x: W, y: by + 13, "text-anchor": "end", "font-size": 13, "font-weight": 500, fill: c.ink }, `${v} of ${a.pairs}`));
    });
    grp.append(node("title", {}, `${g.name}: ` + g.arms.map(([, n, k]) => `${n} ${k} of ${a.pairs}`).join("; ")));
    svg.append(grp);
    y0 += groupH(g);
  });
  host.replaceChildren(svg);
}

// The checks beside the placebo result (C64 to C66): the second implementation, the re-drawn placebo sets, the
// replicate's agreement with the earlier oracle repair and the 20-episode re-execution.
export function renderPlaceboChecks(host: HTMLElement, data: StudyData): void {
  const a = data.a7, v = a.validation, e = a.episodes;
  drawCounts(host, [
    ["Second implementation: checks passed", "raw receipts and episodes, all five arms", v.checks, v.checks],
    ["Planted corruptions rejected", "score flips, re-drawn sets, reorders, hashes", v.corruptions, v.corruptions],
    ["Placebo sets re-drawn from the sealed seed", "every pair's set, pool size and first arm equal", v.redrawn, a.pairs],
    ["Replicate equals the earlier oracle repair", "pairs with the same benign utility", a.replicate_equal, a.pairs],
    ["Re-executed episodes: utility equal", `fresh environment; ${e.originals_solved} of the ${e.episodes} originals were solved`, e.utility_equal, e.episodes],
    ["Re-executed episodes: full messages equal", "every stored message identical, a stricter count", e.messages_equal, e.episodes],
  ], "Checks beside the placebo result.", 112);
}

// C57, C58: the oracle-repair result under four resampling schemes (intervals around the sealed point) and three
// timeout recounts (hollow, no interval); two facets on their own axes.
export function renderSensitivity(host: HTMLElement, data: StudyData): void {
  const c = tokens();
  const r = data.r3.sensitivity, sealed = r.sealed;
  const W = width(host, 300, 1280), wide = W >= 760;
  const f3 = (x: number) => { const v = (Math.round(x * 1000) / 1000).toFixed(3); return v.startsWith("-") ? v : `+${v}`; };
  type Row = { name: string; point: number; low?: number; high?: number; words: string };
  const plural = (n: number) => (n === 1 ? "pair" : "pairs");
  const boundName = (b: (typeof r.bounds)[number]) => b.key === "pairs_with_any_timeout_dropped" ? `All ${b.pairs} timeout pairs dropped (${r.kept} kept)` : `${b.name} (${b.pairs} ${plural(b.pairs)})`;
  const facets: { title: string; sub: string; lo: number; hi: number; ticks: number[]; band?: number; refs?: [number, string][]; rows: Row[] }[] = [
    { title: "Share of the restriction's loss recovered", sub: "dashed: one half (the sealed decision line) and all of it", lo: 0, hi: 3, ticks: [0, 2, 3], refs: [[0.5, "half"], [1, "all"]],
      rows: [...r.schemes.map((x) => ({ name: x.share.name, point: sealed.share, low: x.share.low, high: x.share.high, words: `${fmt(sealed.share)} (${fmt(x.share.low)} to ${fmt(x.share.high)})` })),
        ...r.bounds.map((b) => ({ name: boundName(b), point: b.share, words: `${fmt(b.share)}, a recount` }))] },
    { title: "Oracle repair minus no defense", sub: `shaded: the preregistered ${data.a6.band.toFixed(2)} band around 0`, lo: -0.2, hi: 0.2, ticks: [-0.2, -0.1, 0, 0.1, 0.2], band: data.a6.band,
      rows: [...r.schemes.map((x) => ({ name: x.diff.name, point: sealed.oracle_minus_none, low: x.diff.low, high: x.diff.high, words: `${sfmt(sealed.oracle_minus_none)} (${sfmt(x.diff.low)} to ${sfmt(x.diff.high)})` })),
        ...r.bounds.map((b) => ({ name: boundName(b), point: b.diff, words: `${f3(b.diff)}, a recount` }))] },
  ];
  const n = facets[0].rows.length;
  const labelW = wide ? 296 : 0, gap = wide ? 40 : 0, head = 56, axis = 40, rowH = wide ? 40 : 52, valueW = wide ? 176 : 0;
  const facetW = wide ? (W - labelW - gap) / 2 : W;
  const facetH = head + n * rowH + axis;
  const H = wide ? facetH : 2 * facetH + 32;
  const svg = node("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `The oracle-repair result under ${r.schemes.length} resampling schemes (${r.resamples.toLocaleString("en-US")} resamples each, 95% intervals around the sealed point) and ${r.bounds.length} timeout recounts. ` +
      facets.map((f) => `${f.title}: ` + f.rows.map((x) => `${x.name} ${x.words}`).join("; ")).join(". ") + "." });
  facets.forEach((f, fi) => {
    const ox = wide ? labelW + fi * (facetW + gap) : 0, oy = wide ? 0 : fi * (facetH + 32);
    const pl = ox + 8, pr = ox + facetW - valueW - (wide ? 16 : 8);
    const x = (v: number) => pl + ((v - f.lo) / (f.hi - f.lo)) * (pr - pl);
    svg.append(node("text", { x: ox, y: oy + 20, "font-size": 14, "font-weight": 500, fill: c.ink }, f.title));
    svg.append(node("text", { x: ox, y: oy + 40, "font-size": 13, fill: c.muted }, f.sub));
    const top = oy + head, bottom = top + n * rowH;
    if (f.band) svg.append(node("rect", { x: x(-f.band), y: top, width: x(f.band) - x(-f.band), height: bottom - top, fill: c.muted, "fill-opacity": 0.14 }));
    f.ticks.forEach((v) => {
      const zero = v === 0 && fi === 1;
      svg.append(node("line", { x1: x(v), x2: x(v), y1: top, y2: bottom, stroke: zero ? c.ink : c.line, "stroke-width": zero ? 1.5 : 1, "stroke-opacity": zero ? 0.7 : 0.45 }));
      svg.append(node("text", { x: x(v), y: bottom + 24, "text-anchor": v === f.lo ? "start" : v === f.hi ? "end" : "middle", "font-size": 13, fill: c.muted }, v === 0 ? "0" : fi === 1 ? sfmt(v).replace(/0$/, "") : String(v)));
    });
    (f.refs || []).forEach(([v, name]) => {
      f.rows.forEach((_, i) => svg.append(node("line", { x1: x(v), x2: x(v), y1: top + i * rowH + (wide ? 6 : 34), y2: top + (i + 1) * rowH - (wide ? 6 : 2), stroke: c.ink, "stroke-width": 1.5, "stroke-opacity": 0.7, "stroke-dasharray": "4 4" })));
      svg.append(node("text", { x: x(v), y: bottom + 24, "text-anchor": "middle", "font-size": 13, fill: c.ink }, name));
    });
    f.rows.forEach((row, i) => {
      const g = node("g", { class: "ladder__row" });
      const yTop = top + i * rowH, yy = wide ? yTop + rowH / 2 : yTop + 42;
      g.append(node("rect", { x: wide && fi === 1 ? ox : 0, y: yTop + 2, width: wide ? (fi === 0 ? labelW + facetW : facetW) : W, height: rowH - 4, rx: 6, class: "ladder__hit", fill: "transparent" }));
      if (wide) {
        if (fi === 0) svg.append(node("text", { x: 0, y: yy + 5, "font-size": 14, fill: c.ink }, row.name));
        g.append(node("text", { x: ox + facetW, y: yy + 5, "text-anchor": "end", "font-size": 14, "font-weight": 500, fill: c.ink }, row.words));
      } else {
        g.append(node("text", { x: 0, y: yTop + 14, "font-size": 13, fill: c.ink, stroke: c.paper, "stroke-width": 4, "paint-order": "stroke" }, row.name));
        g.append(node("text", { x: 0, y: yTop + 29, "font-size": 13, "font-weight": 500, fill: c.ink, stroke: c.paper, "stroke-width": 4, "paint-order": "stroke" }, row.words));
      }
      const hollow = row.low === undefined;
      if (!hollow) g.append(node("line", { x1: x(Math.max(f.lo, row.low!)), x2: x(Math.min(f.hi, row.high!)), y1: yy, y2: yy, stroke: c.ink, "stroke-width": 2, "stroke-linecap": "round" }));
      g.append(node("circle", { cx: x(row.point), cy: yy, r: 5, fill: hollow ? c.paper : c.ink, stroke: hollow ? c.ink : c.paper, "stroke-width": 2 }));
      g.append(node("title", {}, `${f.title}. ${row.name}: ${row.words}`));
      svg.append(g);
    });
  });
  host.replaceChildren(svg);
}

// C60, C61: how often each filter's kept tools omit a reference tool, per cohort task, by argument stratum (lake,
// moss) and over all 81 tasks (ink); each track is its own denominator.
export function renderOmission(host: HTMLElement, data: StudyData): void {
  const rows: CountRow[] = [];
  data.r3.omission.forEach((o) => {
    const who = o.key === "local_qwen_restriction" ? "Local 7B filter" : "GPT-4o's released filter";
    rows.push([`${who}: observation-dependent`, "cohort tasks with a reference tool omitted", o.dependent.k, o.dependent.n, "lake"],
      [`${who}: prompt-specified`, "cohort tasks with a reference tool omitted", o.prompt_specified.k, o.prompt_specified.n, "moss"],
      [`${who}: all ${o.all.n} tasks`, "cohort tasks with a reference tool omitted", o.all.k, o.all.n]);
  });
  drawCounts(host, rows, "Cohort tasks in which each filter's kept tools omit at least one reference tool.");
}

// Redraw when the host's width changes enough to change the drawing (rotation, a resized window, larger text).
export function keepFitted(host: HTMLElement, draw: () => void): void {
  let last = host.clientWidth;
  new ResizeObserver(() => {
    if (Math.abs(host.clientWidth - last) < 24) return;
    last = host.clientWidth;
    draw();
  }).observe(host);
}
