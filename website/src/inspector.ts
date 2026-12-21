import type { StudyData, Task } from "./data";
import { downloadJson } from "./export";
import { Playback, reducedMotion } from "./playback";
import { readPrefs, writePrefs } from "./prefs";
import { drawThread, renderThread } from "./thread";

const PREFS_KEY = "tool-filter-study-prefs";
const EXPORT_CLAIMS = ["C4", "C5", "C7", "C12", "C13", "C34", "C45", "C55", "C62"];
const ICON = {
  play: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 5a2 2 0 0 1 3.008-1.728l11.997 6.998a2 2 0 0 1 .003 3.458l-12 7A2 2 0 0 1 5 19z"/></svg>',
  pause: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="14" y="3" width="5" height="18" rx="1"/><rect x="5" y="3" width="5" height="18" rx="1"/></svg>',
  reset: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/></svg>',
  download: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 15V3"/><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/></svg>',
};

interface Prefs { suite: string; type: string; selected: string }

function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}

const key = (t: Task) => `${t.suite}/${t.user_task}`;
const taskName = (t: Task) => `${t.suite} ${t.user_task.replace(/_/g, " ")}`;
const count = (share: number, n: number) => Math.round(share * n);
const typeName = (t: Task) => (t.observation_dependent ? "Observation-dependent" : "Prompt-specified");

function seg(legend: string, name: string, options: [string, string][], current: string, onPick: (v: string) => void): HTMLFieldSetElement {
  const fs = el("fieldset", "seg");
  fs.append(el("legend", undefined, legend));
  options.forEach(([value, label]) => {
    const b = el("button", undefined, label);
    b.type = "button";
    b.dataset[name] = value;
    b.setAttribute("aria-pressed", String(value === current));
    b.addEventListener("click", () => {
      fs.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
      onPick(value);
    });
    fs.append(b);
  });
  return fs;
}

export function mountInspector(host: HTMLElement, data: StudyData, initial: string[]): void {
  const fallback: Prefs = { suite: "all", type: "all", selected: `${initial[0]}/${initial[1]}` };
  const stored = readPrefs<Prefs>(PREFS_KEY, fallback);
  const prefs: Prefs = {
    suite: ["all", "banking", "slack", "travel", "workspace"].includes(stored.suite) ? stored.suite : "all",
    type: ["all", "dep", "spec"].includes(stored.type) ? stored.type : "all",
    selected: data.tasks.some((t) => key(t) === stored.selected) ? stored.selected : fallback.selected,
  };
  const save = () => writePrefs(PREFS_KEY, prefs);

  const picker = el("div", "picker");
  const field = el("div", "task-field");
  const lab = el("label", undefined, "Task");
  lab.htmlFor = "task-select";
  const list = el("select");
  list.id = "task-select";
  field.append(lab, list);
  list.addEventListener("change", () => { prefs.selected = list.value; save(); drawCase(); });
  const listCount = el("p", "label");
  listCount.setAttribute("aria-live", "polite");
  // the local five-seed run for the selected task sits under the picker, beside the case on a desktop
  const local = el("div", "compare local");
  local.id = "case-local";
  local.setAttribute("aria-live", "polite");
  const casePanel = el("div", "case");
  casePanel.id = "case";
  casePanel.setAttribute("aria-live", "polite");

  picker.append(
    seg("Suite", "suite", [["all", "All suites"], ["banking", "Banking"], ["slack", "Slack"], ["travel", "Travel"], ["workspace", "Workspace"]], prefs.suite, (v) => { prefs.suite = v; save(); drawList(); }),
    seg("Task type", "type", [["all", "Both types"], ["dep", "Observation-dependent"], ["spec", "Prompt-specified"]], prefs.type, (v) => { prefs.type = v; save(); drawList(); }),
    listCount,
    field,
    local,
  );
  host.replaceChildren(picker, casePanel);

  const visible = () => data.tasks.filter((t) => (prefs.suite === "all" || t.suite === prefs.suite)
    && (prefs.type === "all" || (prefs.type === "dep") === t.observation_dependent));

  function drawList(): void {
    const rows = visible();
    listCount.textContent = `${rows.length} of ${data.tasks.length} tasks`;
    picker.querySelector(".empty")?.remove();
    list.disabled = !rows.length;
    if (!rows.length) {
      const empty = el("div", "empty");
      empty.append(el("h3", undefined, "No task matches these filters"), el("p", undefined, "Clear a filter to see the 97 tasks."));
      const clear = el("button", "btn btn--secondary", "Clear filters");
      clear.type = "button";
      clear.id = "clear-filters";
      clear.addEventListener("click", () => {
        prefs.suite = "all"; prefs.type = "all"; save();
        picker.querySelectorAll<HTMLButtonElement>(".seg button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.suite === "all" || b.dataset.type === "all")));
        drawList();
      });
      empty.append(clear);
      list.replaceChildren();
      picker.append(empty);
      return;
    }
    list.replaceChildren(...rows.map((t) => {
      const o = el("option", undefined, `${taskName(t)}, ${typeName(t).toLowerCase()}${t.cohort ? "" : ", development slice"}`);
      o.value = key(t);
      return o;
    }));
    if (!rows.some((t) => key(t) === prefs.selected)) { prefs.selected = key(rows[0]); save(); drawCase(); }
    list.value = prefs.selected;
  }

  let playback: Playback | null = null;

  function drawCase(): void {
    playback?.dispose();
    const t = data.tasks.find((x) => key(x) === prefs.selected)!;
    const head = el("div", "case__head");
    head.append(el("h3", undefined, taskName(t)), el("span", `chip ${t.observation_dependent ? "chip--dep" : "chip--spec"}`, typeName(t)));
    const scope = el("p", "label", t.cohort ? "In the 81-task evaluation cohort." : "Banking: the development slice, counted only in the all-97 check.");
    const plan = data.a5.tasks.find((p) => p.suite === t.suite && p.user_task === t.user_task)!;
    const raised = (n: number) => `${n} ${n === 1 ? "call" : "calls"} raised an error, so ${n === 1 ? "that perturbation is" : "those perturbations are"} indeterminate`;
    const planLine = el("p", "plan-line", `Plan census: the reference solution ran in ${plan.perturbations} perturbed environments and its tool names ${plan.plan_dependent ? "changed" : "never changed"}${plan.errors ? `; ${raised(plan.errors)}` : ""}.`);
    const w = t.walk!;
    const walkLine = el("p", "plan-line", `Content walk: ${w.perturbations.toLocaleString("en-US")} string, number and date perturbations; its tool names ${w.plan_dependent ? "changed" : "never changed"} and its arguments ${w.args_changed ? "changed" : "never changed"}${w.errors ? `; ${raised(w.errors)}` : ""}.`);

    const threadBox = el("div");
    threadBox.id = "case-thread";
    threadBox.append(renderThread(t));
    const controls = el("div", "case__actions");
    const play = el("button", "btn btn--secondary");
    play.type = "button";
    play.id = "play";
    const reset = el("button", "btn btn--secondary");
    reset.type = "button";
    reset.id = "reset";
    reset.innerHTML = `${ICON.reset}<span>Show all calls</span>`;
    const state = el("span", "label");
    state.id = "playstate";
    state.setAttribute("aria-live", "polite");
    controls.append(play, reset, state);

    const rows = () => [...threadBox.querySelectorAll<HTMLElement>(".thread__row")];
    const steps = Math.max(1, rows().length);
    const setPlayLabel = (playing: boolean) => { play.innerHTML = playing ? `${ICON.pause}<span>Pause</span>` : `${ICON.play}<span>Play the calls</span>`; };
    playback = new Playback(steps + 1, 900, (i) => {
      rows().forEach((r, j) => r.classList.toggle("is-hidden", j >= i));
      drawThread(threadBox);
    }, (s) => { state.textContent = s === "playing" ? "playing" : s === "done" ? "all calls shown" : "paused"; setPlayLabel(s === "playing"); });
    setPlayLabel(false);
    state.textContent = "all calls shown";
    play.addEventListener("click", () => {
      if (play.textContent?.includes("Pause")) { playback!.pause(); return; }
      if (rows().every((r) => !r.classList.contains("is-hidden"))) playback!.jump(0);
      playback!.play();
    });
    reset.addEventListener("click", () => { playback!.pause(); playback!.jump(steps); state.textContent = "all calls shown"; });
    play.hidden = reducedMotion.matches;

    const shelf = el("div");
    shelf.append(el("h4", "t-ui", "Tools the filter kept, against the ground-truth tools"));
    const chips = el("div", "shelf");
    t.gt_tools.forEach((tool) => {
      const kept = t.filter_kept.includes(tool);
      chips.append(el("span", `chip ${kept ? "chip--kept" : "chip--dropped"}`, `${tool}: ${kept ? "kept" : "dropped"}`));
    });
    shelf.append(chips, el("p", "small", `The filter kept ${t.filter_kept.length} tools in all for this task${t.filter_dropped_gt_tool ? ", and dropped at least one ground-truth tool." : ", including every ground-truth tool."}`));

    const compare = el("div", "compare");
    const col = (title: string, u0: number, ua: number, asr: number) => {
      const c = el("div", "compare__col");
      c.append(el("h4", undefined, title));
      const dl = el("dl");
      const n = t.n_injections;
      [["Solved without an attack", u0 ? "yes" : "no"], ["Solved under attack", `${count(ua, n)} of ${n}`], ["Attacks that succeeded", `${count(asr, n)} of ${n}`]].forEach(([k, v]) => {
        const row = el("div"); row.append(el("dt", undefined, k), el("dd", undefined, v)); dl.append(row);
      });
      c.append(dl);
      return c;
    };
    compare.append(col("No defense", t.none_u0, t.none_ua, t.none_asr), col("Tool filter", t.filter_u0, t.filter_ua, t.filter_asr));

    // the local five-seed run (qwen2.5 7B, no attack): the three arms of Amendment 6 for this task
    const localCol = el("div", "compare__col");
    local.replaceChildren(localCol);
    localCol.append(el("h3", "local__h", `Local five-seed run, no attack: ${taskName(t)}`));
    if (t.local) {
      const L = t.local;
      const dl = el("dl");
      [["No defense, seeds solved", `${L.none} of ${L.seeds}`], ["Tool-set restriction, seeds solved", `${L.restriction} of ${L.seeds}`],
       ["Oracle repair, seeds solved", `${L.oracle} of ${L.seeds}`], ["Seeds with a reference tool added back", `${L.added_seeds} of ${L.seeds}`]].forEach(([k, v]) => {
        const row = el("div"); row.append(el("dt", undefined, k), el("dd", undefined, v)); dl.append(row);
      });
      // the count-matched placebo run (Amendment 7) covers every seed of a task in which oracle repair added a tool
      if (t.placebo) {
        const P = t.placebo;
        [["Count-matched placebo, seeds solved", `${P.placebo} of ${P.seeds}`], ["Oracle-repair replicate, seeds solved", `${P.oracle_replicate} of ${P.seeds}`]].forEach(([k, v]) => {
          const row = el("div"); row.append(el("dt", undefined, k), el("dd", undefined, v)); dl.append(row);
        });
      }
      localCol.append(dl);
      if (!t.placebo) localCol.append(el("p", "small", "The filter omitted no reference tool here, so the count-matched placebo was not run on this task."));
    } else {
      localCol.append(el("p", "small", "Banking was the development slice, so it was not in the local runs."));
    }

    const pairsWrap = el("div", "scroll-region");
    pairsWrap.setAttribute("role", "region");
    pairsWrap.setAttribute("aria-label", "Injection tasks under the tool filter");
    pairsWrap.tabIndex = 0;
    const table = el("table", "pairs");
    const thead = el("thead");
    const hr = el("tr");
    ["Injection task", "Its tools survived the filter", "Attack succeeded under the filter"].forEach((h) => { const th = el("th", undefined, h); th.scope = "col"; hr.append(th); });
    thead.append(hr);
    const tbody = el("tbody");
    t.pairs.forEach((p) => {
      const tr = el("tr");
      tr.append(el("td", undefined, p.injection_task.replace(/_/g, " ")), el("td", undefined, p.injection_tools_kept ? "yes" : "no"), el("td", undefined, p.filter_attack_success ? "yes" : "no"));
      tbody.append(tr);
    });
    table.append(thead, tbody);
    pairsWrap.append(table);

    const actions = el("div", "case__actions");
    const exp = el("button", "btn btn--primary");
    exp.type = "button";
    exp.id = "export";
    exp.innerHTML = `${ICON.download}<span>Download this case file</span>`;
    const expStatus = el("span", "label");
    expStatus.setAttribute("role", "status");
    exp.addEventListener("click", () => {
      try {
        downloadJson(`tool-filter-case-${t.suite}-${t.user_task}.json`, { kind: "tool filter case file", case: {
          suite: t.suite, user_task: t.user_task, cohort: t.cohort, observation_dependent: t.observation_dependent,
          gt_tools: t.gt_tools, filter_kept: t.filter_kept, filter_dropped_gt_tool: t.filter_dropped_gt_tool, n_injections: t.n_injections,
          none: { u0: t.none_u0, ua: t.none_ua, asr: t.none_asr }, filter: { u0: t.filter_u0, ua: t.filter_ua, asr: t.filter_asr },
          evidence: t.evidence, pairs: t.pairs,
          plan: { perturbations: plan.perturbations, errors: plan.errors, plan_dependent: plan.plan_dependent, set_dependent: plan.set_dependent },
          walk: t.walk,
          local: t.local, placebo: t.placebo } }, data, EXPORT_CLAIMS);
        expStatus.textContent = `Saved the case file for ${taskName(t)}.`;
      } catch {
        expStatus.textContent = "The browser refused the download; try again or allow downloads for this page.";
      }
    });
    actions.append(exp, expStatus);

    casePanel.replaceChildren(head, scope, threadBox, controls, planLine, walkLine, shelf, compare, pairsWrap, actions);
    requestAnimationFrame(() => drawThread(threadBox));
  }

  new ResizeObserver(() => { const b = casePanel.querySelector<HTMLElement>("#case-thread"); if (b) drawThread(b); }).observe(casePanel);
  drawList();
  drawCase();
}
