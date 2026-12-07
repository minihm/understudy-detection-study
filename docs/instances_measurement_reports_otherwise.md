# Instances: a measurement reporting something other than what it says

*Recorded 2026-10-10 on the founder's instruction. Each instance counts only with its own committed source. The 4 below are in the study's own analysis layer, found by the Fable audit (`docs/audits/2026-10-09-fable-writeup-audit.md`) or by the founder from billing. Instances elsewhere in the project (engine defects, the success-on-empty-input shape, the crawler, the latched cache) are not entered here until each has its own source.*

## 1. A signal that fires on nobody-arrived reads as detection

- **What it says:** `findability_gap` at `/saved` reads as "the Saved page cannot be found", and the frozen criterion scores it a hit for the entry-removal defects.
- **What it measures:** no session arrived at `/saved` within the step budget. It fired as a false positive in `dead_control_home_chip_10@retention-default`, an arm with every entry point to `/saved` intact, where 0 of 17 sessions reached the page. The same finding id is the matched hit for `entry_removal_saved_total` in both pairings. `confusion_topology` at `/saved` has the same property: it fired in `dead_control_home_chip_05@retention-default`, which has no defect on `/saved`, and it is the matched finding for the archetype mix's server-error hit.
- **Sources:** `results/f1_qualified_verdicts.csv`; `results/population_control/false_positives.csv` and `detection_outcomes.csv` (finding ids); `results/sessions.csv` (`reached_saved`); audit F1.

## 2. A per-session denominator that is really per-archetype, through the cache

- **What it says:** 9 of 19 sessions detected the fully dead chip, a per-session rate with a design effect of 1.00.
- **What it measures:** sessions within an archetype are coupled through the run's own decision cache, keyed by archetype. In that arm 1,154 of 1,558 decisions came from the cache. The 9 of 19 splits as 1 of 7, 3 of 6 and 5 of 6 by archetype, and the gap to 18 of 19 in the resampled populations sits mostly in 1 archetype (`confident_power_user`, 1 of 7 against 7 of 7 and 6 of 7).
- **Sources:** `results/per_archetype_detection.csv`; `results/export_table.csv` (`tier_l1` and tier totals for `dead_control_home_chip_10@activation-default`); audit F2.

## 3. A frozen reach rule unapplied, with nothing reporting it

- **What it says:** the frozen criterion's reach separation: a session that never reached the site leaves the detection denominator, and the 2 rates are reported separately and never combined.
- **What happened:** the first module 9 outputs and report applied it nowhere. `detection_rate_given_reached` was blank in every row of the export table, and the report stated the retention-default dead chip as "0 of 17" where the frozen figure is 0 of the 10 that reached it. Every check passed. The dry read of the write-up spec had flagged it, and freeze amendment 1 listed it as open.
- **Sources:** `freeze/detection_criterion.json` (`reach_separation`); `results/export_table.csv` as committed in `a29d965` (blank column); `docs/dry_reads/10.md` finding 13; `freeze/amendments/2026-10-06-amendment-1.json` (`open_not_resolved_here`); audit F6.

## 4. A large share of the study's own API cost, uncounted

- **What it says:** the study's cost accounting reported engine spend per run and treated it as the study's API cost.
- **What it missed:** the app under test answers every persona search with its own model calls, billed to the same account. Module 8's searches, counted from the event stores, come to 1,653, about 36 dollars at a per-search rate inferred from billing: 42 percent of module 8's API cost. Module 7's were not counted at all; billing puts them at about the same. Nothing in the study was instrumented to report it, and it surfaced only when the founder's account was reloaded more often than the reported spend could explain.
- **Sources:** `results/covariates_by_arm.csv` (`app_searches`, `app_usd_est`, `engine_cost_usd`, module 8 rows); `docs/rulings/2026-10-09-diff5-and-module-8.md` (the per-search rate, inferred from billing); the target's `api/server.py` (the model calls on `/search/intent` and its evaluator).
