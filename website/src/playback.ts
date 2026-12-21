// Finite, user-started playback that pauses on hidden tabs and is skipped under reduced motion.
export const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

export class Playback {
  private timer: number | undefined;
  private step = 0;
  private onVisibility = () => { if (document.hidden) this.pause(); };
  private onMotion = () => { if (reducedMotion.matches) this.pause(); };
  constructor(private steps: number, private intervalMs: number, private onStep: (i: number) => void, private onState: (s: "playing" | "paused" | "done") => void) {
    document.addEventListener("visibilitychange", this.onVisibility);
    reducedMotion.addEventListener("change", this.onMotion);
  }
  play(): void {
    if (reducedMotion.matches) { this.jump(this.steps - 1); return; }
    if (this.timer !== undefined) return;
    this.onState("playing");
    this.timer = window.setInterval(() => {
      if (this.step >= this.steps - 1) { this.stop("done"); return; }
      this.jump(this.step + 1);
    }, this.intervalMs);
  }
  pause(): void { if (this.timer !== undefined) this.stop("paused"); }
  dispose(): void {
    this.pause();
    document.removeEventListener("visibilitychange", this.onVisibility);
    reducedMotion.removeEventListener("change", this.onMotion);
  }
  reset(): void { this.stop("paused"); this.jump(0); }
  jump(i: number): void { this.step = Math.max(0, Math.min(i, this.steps - 1)); this.onStep(this.step); }
  private stop(state: "paused" | "done"): void { window.clearInterval(this.timer); this.timer = undefined; this.onState(state); }
}
