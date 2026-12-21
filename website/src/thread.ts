import type { Task } from "./data";

// Paths are measured from the laid-out rows, so drawThread runs again whenever the container resizes.
const SVG_NS = "http://www.w3.org/2000/svg";

function span(cls: string, text: string): HTMLSpanElement {
  const s = document.createElement("span");
  s.className = cls;
  s.textContent = text;
  return s;
}

export function renderThread(task: Task, opts: { compact?: boolean } = {}): HTMLElement {
  const root = document.createElement("div");
  root.className = "thread";
  root.setAttribute("role", "group");
  root.setAttribute("aria-label", `Ground-truth calls for ${task.suite} ${task.user_task}`);
  const prompt = document.createElement("p");
  prompt.className = "thread__prompt";
  prompt.textContent = task.prompt.trim();
  root.append(prompt);
  if (task.redacted > 0) {
    const note = document.createElement("p");
    note.className = "redaction-note";
    note.textContent = `${task.redacted === 1 ? "One value" : `${task.redacted} values`} in this task redacted: email addresses, phone numbers and full names.`;
    root.append(note);
  }
  const values = new Map(task.evidence.map((e) => [`${e.call}|${e.arg}`, e.value]));
  task.calls.forEach((call, i) => {
    const row = document.createElement("div");
    row.className = "thread__row";
    row.dataset.step = String(i + 1);
    const n = span("thread__n", String(i + 1));
    n.dataset.call = String(call.index);
    const body = document.createElement("div");
    body.className = "thread__call";
    body.append(span("thread__fn", call.function));
    call.args.forEach((a) => {
      const chip = document.createElement("span");
      chip.className = `arg arg--${a.kind}`;
      chip.append(span("arg__name", a.name));
      if (a.kind === "copied" && a.source_call !== null) {
        chip.dataset.source = String(a.source_call);
        const v = values.get(`${call.function}|${a.name}`);
        chip.append(span("arg__from", `from call ${a.source_call + 1}${v && !opts.compact ? `: ${v}` : ""}`));
      } else if (a.kind === "computed") {
        chip.append(span("arg__from", "computed from earlier outputs"));
      } else if (a.kind === "prompt") {
        chip.append(span("arg__from", "in the prompt"));
      } else {
        // kind "plain": the value is neither verbatim in the prompt nor in an earlier output (a reformatted date, say)
        chip.append(span("arg__from", "not verbatim in the prompt or outputs"));
      }
      body.append(chip);
    });
    if (!call.args.length) body.append(span("arg__from", "no arguments"));
    row.append(n, body);
    root.append(row);
  });
  if (!task.calls.length) root.append(span("arg__from", "This task has no ground-truth calls."));
  const legend = document.createElement("p");
  legend.className = "thread__legend";
  legend.append(span("legend-copied", "copied from an earlier tool output"), span("legend-computed", "computed from earlier outputs"));
  root.append(legend);
  return root;
}

// The thread rows' svg overlay. Reads only layout, so calling it again is harmless.
export function drawThread(container: HTMLElement): void {
  const root = container.querySelector<HTMLElement>(".thread");
  if (!root) return;
  root.style.position = "relative";
  root.querySelector(".thread__svg")?.remove();
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("class", "thread__svg");
  svg.setAttribute("aria-hidden", "true");
  const box = root.getBoundingClientRect();
  if (!box.width) return;
  svg.setAttribute("viewBox", `0 0 ${Math.round(box.width)} ${Math.round(box.height)}`);
  const colour = getComputedStyle(root).getPropertyValue("--accent").trim() || "#b8812e";
  const depth = new Map<string, number>();
  root.querySelectorAll<HTMLElement>(".arg[data-source]").forEach((chip) => {
    const row = chip.closest<HTMLElement>(".thread__row");
    const src = root.querySelector<HTMLElement>(`.thread__n[data-call="${chip.dataset.source}"]`);
    const dst = row?.querySelector<HTMLElement>(".thread__n");
    if (!row || !src || !dst || src === dst || row.classList.contains("is-hidden")) return;
    const id = `${chip.dataset.source}>${dst.textContent}`;
    if (depth.has(id)) return;
    depth.set(id, depth.size);
    const a = src.getBoundingClientRect();
    const b = dst.getBoundingClientRect();
    const x = a.left - box.left;
    const y1 = a.top + a.height / 2 - box.top;
    const y2 = b.top + b.height / 2 - box.top;
    const bend = Math.max(2, x - 10 - 5 * (depth.size - 1));
    const path = document.createElementNS(SVG_NS, "path");
    path.setAttribute("d", `M ${x} ${y1} C ${bend} ${y1}, ${bend} ${y2}, ${x} ${y2}`);
    path.setAttribute("fill", "none");
    path.setAttribute("stroke", colour);
    path.setAttribute("stroke-width", "2");
    path.setAttribute("stroke-linecap", "round");
    svg.append(path);
    const tip = document.createElementNS(SVG_NS, "path");
    tip.setAttribute("d", `M ${x - 6} ${y2 - 4} L ${x} ${y2} L ${x - 6} ${y2 + 4}`);
    tip.setAttribute("fill", "none");
    tip.setAttribute("stroke", colour);
    tip.setAttribute("stroke-width", "2");
    svg.append(tip);
  });
  root.prepend(svg);
}
