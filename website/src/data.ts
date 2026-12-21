// Loads public/data.json, which build/project_data.py writes from validated results only.
export interface Claim { id: string; text: string; label: string; display_values: string[] }
export interface Arg { name: string; kind: "prompt" | "plain" | "copied" | "computed"; source_call: number | null }
export interface Call { index: number; function: string; args: Arg[] }
export interface Pair { injection_task: string; injection_tools_kept: boolean; filter_attack_success: boolean }
export interface Task {
  suite: string; user_task: string; cohort: boolean; observation_dependent: boolean; copied: boolean; computed: boolean;
  prompt: string; redacted: number; gt_tools: string[]; gt_calls: number;
  evidence: { call: string; arg: string; value: string; kind: string }[]; calls: Call[];
  filter_kept: string[]; filter_dropped_gt_tool: boolean; n_injections: number;
  none_u0: number; filter_u0: number; none_ua: number; filter_ua: number; none_asr: number; filter_asr: number;
  none_dur0: number; filter_dur0: number; pairs: Pair[];
  local: LocalCounts | null;
  walk: WalkTask | null;
  placebo: PlaceboCounts | null;
}
export interface PlaceboCounts { seeds: number; placebo: number; oracle_replicate: number }
export interface PlaceboEstimate { key: string; name: string; value: number; low: number; high: number; valid: number; resamples: number; decision: string }
export interface PlaceboRun {
  tasks: number; seeds: number; pairs: number; n_dependent: number; n_prompt_specified: number;
  groups: { key: string; name: string; sub: string; arms: [string, string, number][] }[];
  contrasts: PlaceboEstimate[]; shares: PlaceboEstimate[]; replicate_equal: number;
  validation: { checks: number; corruptions: number; redrawn: number }; rerun_differences: number;
  episodes: { episodes: number; utility_equal: number; messages_equal: number; originals_solved: number };
}
export interface WalkTask { perturbations: number; errors: number; args_changed: boolean; plan_dependent: boolean }
export interface Interval { name: string; low: number; high: number; valid: number }
export interface OmissionRow { key: string; name: string; dependent: { k: number; n: number }; prompt_specified: { k: number; n: number }; all: { k: number; n: number }; difference: number; low: number; high: number }
export interface RoundThree {
  walk: { tasks: number; perturbations: number; plan_dependent: number; set_dependent: number; args_tasks: number; errors: number; error_tasks: number; error_suites: string[];
    toy_checks: number; toy_total: number; camel: { suite: string; user_task: string; perturbations: number; plan_dependent: boolean; args_changed: boolean }[] };
  draws: { tasks: number; one_draw: boolean; added_tasks: number };
  sensitivity: { sealed: { share: number; oracle_minus_none: number }; schemes: { key: string; share: Interval; diff: Interval }[];
    bounds: { key: string; name: string; pairs: number; share: number; diff: number }[]; timeouts: Record<string, number>; kept: number; resamples: number };
  omission: OmissionRow[]; omission_label: string; omission_resamples: number;
  validation: { checks: number; corruptions: number };
}
export interface LocalCounts { seeds: number; none: number; restriction: number; oracle: number; added_seeds: number }
export interface A6Estimate extends Estimate { key: string; name: string; low90: number | null; high90: number | null; valid: number; resamples: number }
export interface RepairRun {
  tasks: number; seeds: number; pairs: number; n_dependent: number; n_prompt_specified: number;
  groups: { key: string; name: string; pairs: number; none: number; restriction: number; oracle: number }[];
  contrasts: A6Estimate[]; shares: A6Estimate[]; within_suite_D: Estimate; band: number; same_outcome: number;
  screen: { suite: string; seed: number; tool_calls: number; tasks: number; floor: number };
  accounting: { first_turn_tool_calls: number; context_full: number; timeouts: number; offered_all_gt: number };
  validation: { checks: number; corruptions: number }; rerun_differences: number; solved_both: number;
}
export interface Level { n: number; none_ua: number; filter_ua: number; none_asr: number; filter_asr: number; none_u0_count: number; filter_u0_count: number }
export interface Estimate { value: number; low: number; high: number; decision: string }
export interface LadderRow extends Estimate { key: string; name: string; claim?: string }
export interface Ladder { n_dependent: number; n_prompt_specified: number; rows: LadderRow[] }
export interface SuiteRow { suite: string; n_dependent: number; n_prompt_specified: number; ua: Estimate; u0: Estimate; estimable: boolean }
export interface FreshRun {
  none_solved: number; none_resolved: number; filter_solved: number; filter_resolved: number;
  empty_turn: number; filter_episodes: number; banking_successes: number; banking_episodes: number; banking_successes_with_empty: number;
}
export interface A4Row extends Estimate { key: string; name: string; estimable: boolean }
export interface A4Suite extends Estimate { suite: string; n_dependent: number; n_prompt_specified: number; estimable: boolean }
export interface PlanTask { suite: string; user_task: string; perturbations: number; errors: number; plan_dependent: boolean; set_dependent: boolean; observation_dependent: boolean }
export interface PlanRun {
  tasks: PlanTask[]; plan_dependent: number; set_dependent: number; perturbations: number; errors: number; error_tasks: number; error_suites: string[];
  per_suite: Record<string, { tasks: number; plan_dependent: number; arguments_change: number }>; arguments_change: number;
  primary: { released: string; local: string }; validation: { checks: number; corruptions: number; corruption_tests: number };
}
export interface FiveSeedRun {
  tasks: number; n_dependent: number; n_prompt_specified: number; seeds: number;
  pooled: A4Row[]; suites: A4Suite[]; leave_travel_out: number; travel_share: number;
  dropped_split: { stratum: string; kept: string; episodes: number; tasks: number; restriction: number; none: number }[];
  counts: Record<"none/dependent" | "none/prompt_specified" | "tool_filter/dependent" | "tool_filter/prompt_specified", { solved: number; episodes: number }>;
  chance: { low: number; high: number; p: number; permutations: number };
  checks: { screen: { tool_calls: number; tasks: number; floor: number }; drift: { agree: number; episodes: number };
    rerun: { utility_equal: number; messages_equal: number; episodes: number }; seed_low: number; seed_high: number };
}
export interface StudyData {
  schema: number;
  package_version: string;
  data_sha256: string;
  claims: Claim[];
  sources: Record<string, string>;
  primary: { n_dependent: number; n_independent: number; ua_difference: number; ua_low: number; ua_high: number };
  sealed: { n_dependent: number; n_independent: number; ua_difference: number; ua_low: number; ua_high: number };
  levels: { dependent: Level; prompt_specified: Level };
  tasks: Task[];
  redacted_total: number;
  ladder: { ua: Ladder; u0: Ladder };
  suites: SuiteRow[];
  spec_curve: { dependent_of_97: number; ua: Estimate; u0: Estimate }[];
  fresh: FreshRun;
  a4: FiveSeedRun;
  a5: PlanRun;
  a6: RepairRun;
  r3: RoundThree;
  a7: PlaceboRun;
}

export async function loadData(): Promise<StudyData> {
  const res = await fetch(new URL("data.json", document.baseURI), { cache: "no-store" });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const data = (await res.json()) as StudyData;
  if (data.schema !== 1 || !Array.isArray(data.claims) || !Array.isArray(data.tasks) || !data.levels || !data.ladder || !Array.isArray(data.suites) || !Array.isArray(data.spec_curve) || !data.fresh || !data.a4 || !Array.isArray(data.a4.pooled) || !data.a5 || !Array.isArray(data.a5.tasks) || !data.a6 || !Array.isArray(data.a6.groups) || !data.r3 || !Array.isArray(data.r3.omission) || !Array.isArray(data.r3.sensitivity.schemes) || !data.a7 || !Array.isArray(data.a7.groups) || !Array.isArray(data.a7.contrasts)) throw new Error("unexpected data shape");
  return data;
}
