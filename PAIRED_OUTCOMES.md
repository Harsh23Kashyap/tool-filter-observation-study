# Amendment 7 paired outcomes

Across 290 task-seed pairs from 58 tasks, oracle repair alone succeeded on 73 pairs, placebo alone on 1, and both arms had the same utility on 216. The paired difference is 72/290, or 24.8 percentage points.

The pairs reuse tasks and seeds. The count is descriptive and does not justify a binomial confidence interval treating all 290 pairs as independent. The sealed analysis uses a crossed bootstrap over tasks within suite and label strata and over shared seeds. Its 95% interval is 14.8 to 35.2 points. This result is conditional on the chosen tasks, model and one placebo draw per pair.

Run `python3 scripts/check_a7_paired_outcomes.py` from the repository root to recompute the counts and check the saved primary point. The script reads saved aggregate cells and does not execute an agent.
