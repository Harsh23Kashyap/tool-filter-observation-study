# Exposure ledger

What outcome data was looked at, when, and before or after the seal. The evaluation cohort's per-task outcomes, split by the study's labels, must not appear here before the seal.

| date | what was seen | scope | before seal |
|---|---|---|---|
| 2026-12-09 (scouting) | aggregate stored flags (utility no attack, utility under attack, ASR) for six GPT-4o and GPT-4o-mini pipelines | all 97 tasks and 629 pairs, totals only | yes |
| 2026-12-09 (scouting) | count of non-null error fields | all gpt-4o-2024-05-13* trace files, totals only | yes |
| 2026-12-09 (scouting) | banking user_task_0 tool_filter no-attack trace, read by eye to learn the file format | 1 file | yes |
| 2026-12-09 (design) | stored and re-scored flags of one file, gpt-4o-2024-05-13 no defense, slack user_task_0 no attack (printed while timing the re-scorer; label not printed) | 1 file | yes |
| 2026-12-09 (design) | per-task stored flags for no defense and tool_filter, split by the observation-dependence label, and filter replies | banking development slice, 16 tasks, 160 files per pipeline | yes |
