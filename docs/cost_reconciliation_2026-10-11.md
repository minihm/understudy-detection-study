# What the study cost, reconciled

*2026-10-11. Reconciled from the records that exist, module 0 through module 10. Nothing here is a projection. Same shape as Sidestreet's reconciliation (`docs/M7_COST_MEASURED.md` section 3 in that repo, 2026-10-11): each figure is a measured quantity or a measured count times a stated rate, and what a figure leaves out is listed.*

*Amended the same day: the inference rate is carried as a range, 0.9243 to 1.0618 dollars per weighted megatoken, in place of the single 1.287 the first version used. Section 3.1 says why it cannot be one number and why 1.287 is ruled out; every figure that depends on the rate is given at both ends.*

Until now nothing totalled the study. `docs/COST_ACCOUNTING.md` stops after module 4 at 169.00 dollars, and the report's Spend section gives 95.25 dollars of engine spend for modules 7 and 8, labelled a lower bound. The two do not overlap, and neither covers modules 5 and 6.

## 1. Per module

Dollars. **Engine** is the simulation engine's own model spend, from `run_summary.cost_usd_total` or the record that copied it. **Inference** is CLI session spend: weighted tokens measured by `tools/inference_cost.py` from the transcripts, priced at a rate calibrated against module 0's known total. The repo's tools carry that rate as 1.287 (`tools/inference_budget.json` `_usd_per_weighted_mtok`); section 3.1 shows module 0's total includes the target app's calls, so the rate is 0.9243 to 1.0618, and inference is given as a range, low end first. **Target app** is the app under test answering persona searches with its own model calls: searches counted from the event stores, times 0.022 dollars per search, a rate inferred from billing (`docs/rulings/2026-10-09-diff5-and-module-8.md`). Only the target app column is an estimate.

| module | engine | inference | target app (est.) | sources |
|---|---|---|---|---|
| 0 probes | 40.49 | 53.50 to 61.46 | 21.01 to 13.05, see 3.1 | `docs/COST_ACCOUNTING.md` "Module 0, reconstructed" (115.00 total, 57.88M weighted); `tools/inference_budget.json` `actuals.module_0`. Inference and app together are 74.51 at either end |
| 1 to 4 | 0.00 | 38.79 to 44.56 | 0, no persona sessions | `tools/inference_budget.json` `actuals.modules_1_to_4`, 41.97M weighted (54.02 at 1.287) |
| 5 smoke pilot | 5.3833 | 14.59 to 16.76 | not recoverable | engine: `HANDOFF-MODULE-6.md` line 16, `docs/fresh_session_experiment.json` `attempts[2].closed.closing_totals`; inference: 15.481M at close plus attempt 1's separate session, 0.30M (`attempts[0].at_halt`); 20.31 at 1.287 |
| 6 freeze and rehearsal | 8.3823 | 8.86 to 10.18 | not recoverable | `freeze/cost_rehearsal.json` `measured.engine_usd_module_6_total` (7.3822 sequential rehearsal + 1.0001 parallel control record) and `measured.inference_usd`, 9.59M (12.34 at 1.287) |
| 7 detection | 44.9593 | not recorded | 37.93 | engine: `runs/run_log.json` `engine_spend.running_total_usd` = 41.9813 for the 12 runs analyzed (`results/covariates_by_arm.csv` `engine_cost_usd`, control rows) + 2.978 for the 2 discarded runs (`of_which_discarded_runs_usd`); app: 1,585 searches in the 12 analyzed runs and 139 in the 2 discarded runs, counted 2026-10-11 for this note |
| 8 resampling | 50.2944 | not recorded | 36.37 | engine: `results/covariates_by_arm.csv` `engine_cost_usd`, the 15 module 8 rows; app: 1,653 searches, `runs/run_log.json` `entries[].api.app_searches`, recounted 2026-10-11 and identical |
| 9 and 10 analysis and write-up | 0.00 | not recorded | 0, no persona sessions | engine budget 0.00 (`tools/inference_budget.json` `engine_budgets_usd["9_10"]`); no run in `runs/run_log.json` after module 8; nothing in the study repo calls the API directly |
| **total** | **149.51** | **115.75 to 132.96** | **modules 7 and 8: 74.29 at 0.022 per search, 44.05 at the measured floor (3.1)** | |

The searches were counted with the query module 8's driver used (`runs/_m8/m8.py` line 124: `net_request` events to `/api/search/intent/stream`), read-only, against each run's `events_db_path` in `runs/run_log.json` and the 2 `*.discarded-1-storage/events.duckdb` stores. Module 7 was never counted before: the report says only that billing puts it at "about the same" as module 8. Counted, it is 37.93, of which 34.87 is the analyzed runs and 3.06 the discarded ones.

## 2. The whole study

The two columns are the two ends of section 3.1's range. Each pairs a rate with the per-search price that produces it: the billing-inferred 0.022 per search gives the low rate, and the measured per-call floor gives the high rate. A column is internally consistent; mixing columns is not.

| | billing-rate end | measured-floor end | what it is |
|---|---|---|---|
| rate, dollars per weighted megatoken | 0.9243 | 1.0618 | 3.1 |
| engine, measured | 149.51 | 149.51 | modules 0, 5, 6, 7, 8 |
| module 0's non-engine total, known | 74.51 | 74.51 | inference 53.50 / 61.46 plus target app 21.01 / 13.05 |
| inference, recorded, modules 1 to 6 | 62.25 | 71.50 | 67.341M weighted at the column's rate |
| **lower bound, measured records only** | **286.26** | **295.52** | |
| target app, modules 7 and 8, estimated | 74.30 | 44.05 | 3,377 searches and 1,334 evals, priced as in 3.1 |
| **with the estimate** | **about 361** | **about 340** | |

**The study cost at least 286.26 dollars**, the lower of the two bounds, and between about 340 and about 361 with the target app's estimated calls in modules 7 and 8. The first version of this note gave 310.69 and about 385; both priced inference at 1.287, which section 3.1 rules out. On API spend alone, engine plus the target app's calls, it is 149.51 measured, about 194 to 224 with modules 7 and 8's estimate, and about 207 to 245 with module 0's 13.05 to 21.01 as well.

**How the two earlier figures sit inside this.** The 169.00 in `COST_ACCOUNTING.md` is modules 0 to 4 (115.00 + 54.02, rounding to 169.00 exactly; the 54.02 is modules 1 to 4 at 1.287, and 38.79 to 44.56 at this note's range, so the 169.00 is inside the bound as 153.30 to 159.07). The report's 95.25 is module 7's 41.98 analyzed plus 2.98 discarded plus module 8's 50.29, so module 7 and 8 engine here is that figure exactly. Neither is added twice. Module 8's checkpoint figure in `runs/run_log.json`, `module_8.api_spend.all_in_usd` 86.47, is engine plus app for module 8 and is not added either: its engine half is 50.11 recomputed from Haiku tokens, against 50.29 from `run_summary` used here (3.3).

**Not spend, and not used:** the 141.00 ceiling (`_ceiling`, module 7 and 8 engine budgets), the 109.16 rehearsal extrapolation (`freeze/cost_rehearsal.json` `extrapolation.total_usd`), and the module 8 ruling's expected 92 dollars. Each is a budget or a projection.

## 3. Disagreements between the records

1. **Module 0's non-engine 74.51 contains the target app's calls, so the inference rate is a range, 0.9243 to 1.0618, not 1.287.** Module 0's 115.00 is a known total, and its inference figure is that total less the engine's 40.49, by construction (`COST_ACCOUNTING.md`, "Calibrate"); 1.287 is 74.51 over 57.88M weighted, which is right only if the target app cost nothing in module 0. Settled from the records, read-only, 2026-10-11:
   - **The count.** Module 0's 9 event stores (`probes/coverage-run/storage-*/events.duckdb`, 6, and `probes/concurrency-probe/storage-*/events.duckdb`, 3) record 955 `/api/search/intent/stream` requests (615 activation-default, 173 retention-default, 167 ab-pair) and 589 `/api/search/intent/eval` requests, every one with status 200, on 2026-09-18. Counted with module 8's query on copies of the stores. No module 0 store was discarded: the discard logs are module 5's, module 6's and module 7's.
   - **The build.** Module 0 ran the target at `24926fd` (`probes/coverage_run_provenance.json` `designated_target_commit`), the app repo's head then and now. Modules 7 and 8 ran the same commit, clean or with 1 to 2 web UI files patched for a defect (`runs/run_log.json` `app_commit_or_patch_state`), and Sidestreet measured its call sites on the same file (its `docs/PROBES.md` cites `server.py:3071`, 665, 722 and 600, which match). The app's model calls were the same code in all three.
   - **The account.** The app reads its key from `travel_intel/.env`, unchanged since 2026-07-21, so module 0 and module 7 used the same key, and the app's calls bill to the same account (`docs/instances_measurement_reports_otherwise.md`; the 0.022 rate was inferred from those charges). The app's spend in module 0 was therefore not zero, and **1.287 is ruled out**.
   - **The price, which the records do not fix.** The app records no token usage (Sidestreet's `docs/M7_COST_MEASURED.md` section 1), so module 0's app spend cannot be measured, only bracketed. *High end*: 955 searches at the billing-inferred 0.022, 21.01. *Low end*: the measured per-call floor. On this build every search runs the L1 intent parse and the L4b judge (`search_intent`; `skip_eval` drops only the evaluator and venue reasons), and every eval runs the evaluator and venue reasons, at Sidestreet's measured 0.00953, 0.00241, 0.00135 and 0.00145 per call (live `usage`, n 5 each). That is 955 x 0.01194 + 589 x 0.00280 = 13.05. The floor leaves out the eval route's per-snippet calls (`server.py` line 5664, up to 10 venues), which Sidestreet did not measure, and is why it sits below the billing rate.
   - **So**: module 0's app spend was 13.05 to 21.01, its inference 61.46 to 53.50, and the rate (74.51 less the app spend, over 57.88M) is **1.0618 to 0.9243**. It can be pinned to one number only by a usage figure for one bounded window, which needs an admin-scoped key nobody has used here, or an invoice line for the app's key alone. The total is unaffected: module 0 contributes 115.00 however it is split.
   - **Sidestreet carries the same rate.** Its inference figure, 72.26 (`docs/M7_COST_MEASURED.md`, the 2026-10-11 reconciliation), is 56.15M weighted at 1.287. At this range it is **51.90 to 59.62**, and its "together, about 136" becomes about 115 to 123 (63.26 engine and judge plus the range). That repo is not edited here.
2. **Module 0 engine: 40.49 recorded, 40.60 summed from the stores.** `run_summary.cost_usd_total` across the 9 probe stores under `probes/` sums to 40.6039, 0.11 above the recorded 40.49. The recorded figure is used. The stores may hold a pass that was outside module 0's reconstruction window.
3. **Module 8 engine: 50.29 from `run_summary`, 50.11 from tokens.** The driver priced Haiku tokens itself (`engine_usd_from_tokens`); the engine's own total is 0.19 higher. The engine's figure is used, as the report does.

## 4. What the lower bound excludes

1. **Inference for modules 7, 8, 9 and 10.** No figure was recorded for any of them, although `HANDOFF-MODULE-7.md` asked for one at every arm boundary. That covers the module 7 and 8 sessions, the analysis, the write-up, the Fable audit and the external review. It can still be measured with `tools/inference_cost.py --project=-Users-minihm-Downloads-simulapp-detection-study` for as long as the transcripts exist, and it is likely the largest excluded term: modules 5 and 6 alone ran 23.45 to 26.94 dollars.
2. **Module 6 inference after its spend gate.** 9.59M weighted was measured at the gate; the session continued through the freeze commit afterwards (`tools/inference_budget.json` `budgets_mtok_revisions`, spent about 9.7M at the raise).
3. **The target app's calls in modules 5 and 6.** The pilot's and the rehearsal's event stores were deleted under the discard rule (`rehearsal/DISCARD.log`), so there is nothing to count. The rehearsal ran 36 sessions and the pilot 40; at module 7's rate of searches per session this would be a few dollars, but that is an extrapolation and is not added.
4. **The target app's eval calls, at the billing-rate end.** Module 8 counted `/api/search/intent/eval` requests (`app_evals`) but priced only searches, and whether the 0.022 rate already covers them is not recorded. The measured-floor end prices them (evaluator and venue reasons) but not the per-snippet calls on the same route.
5. **Engine ladder retries and cache-write tokens.** Every engine figure excludes them by construction (`COST_ACCOUNTING.md`, "Engine spend").
6. **Any target-app use outside persona sessions,** such as manual checks against the app in modules 3 and 4. There is no record either way.

Nothing else spends on the account from this study: the one module 7 driver incident halted before any session (`runs/run_log.json` `driver_incidents`, "no run_id, no engine spend"), and no study code calls the API directly.

**Reproducibility.** Modules 0 to 6 and the module 7 and 8 engine figures read committed files, except the 2.978 discarded-run spend, which, like every target-app count, reads the gitignored `runs/`. Those figures do not reproduce from a public clone.

> **Reconciled 2026-10-11, amended the same day.** The whole study, modules 0 to 10, from the records that exist. **At least 286.26 dollars**, and 295.52 at the other end of the rate range: 149.51 of engine spend, measured; module 0's known 74.51 of inference and target-app calls; and modules 1 to 6 inference, 67.341M weighted tokens, at 0.9243 to 1.0618 per weighted megatoken. The rate is a range because module 0's total, which calibrates it, includes 13.05 to 21.01 of the target app's calls, and the app records no usage to fix the figure (3.1); the 1.287 the tools carry assumes that spend was zero, which the records rule out. **About 340 to 361 dollars** with the target app's own model calls in modules 7 and 8, 44.05 to 74.30 from 3,377 counted searches and 1,334 evals. The bound excludes inference for modules 7 to 10, which was never recorded, the target app's calls in modules 5 and 6, whose stores were deleted, and engine retries and cache writes. The 169.00 of `COST_ACCOUNTING.md` and the report's 95.25 are both inside it, each once. Sidestreet's inference figure carries the same rate and becomes 51.90 to 59.62, from 72.26.
