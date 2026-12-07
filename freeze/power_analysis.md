# Power analysis (freeze output 5)

*Module 6, 2026-10-04. Governing values: spec 06's 2026-10-04 amendment block (rulings on escalations 004, 005 and 006). The computations below are reproduced in `freeze/n_per_arm.json`; this file states the reasoning and the rules in the order they were applied.*

## 1. The near-zero threshold, stated before it is applied

**`completion_family_outcome` is dropped in any pairing where its rate at a comparable budget is at or below 1 percent.** Set by the founder's ruling on escalation 004 (item 5). The reference point is the `abandon_decision_present` precedent: 2 of 475 sessions, 0.42 percent, dropped as inestimable. 1 percent is about 2.4 times that.

**Applied**, in `freeze/session_budgets.json` (`completion_decision`), together with the step caps as one decision (review-gate condition 1), and then against the cost rehearsal's measurement at the frozen budgets:

| pairing | module 0 completion | module 0 budget | rehearsal at frozen budget (82 steps, 1,200,000 ms) | decision |
|---|---|---|---|---|
| activation-default | 21 of 75, 0.28 | 80 steps, 2,400,000 ms | 1 of 18, 0.056 (control 1 of 3) | **retained** |
| retention-default | 9 of 25, 0.36 | 80 steps, 2,400,000 ms | 0 of 18, 0.000 (control 0 of 3) | **dropped** |

**Retention-default lost the outcome** (founder ruling 2026-10-05, `docs/rulings/2026-10-05-module-6-prefreeze-report.md`). The threshold was stated before it was applied, which makes it binding, and 0 of 18 at the frozen budgets is below 1 percent on its face. Module 0's 9 of 25 came from a different budget and a 3-sessions-per-persona structure, so it is not the applicable measurement; the rehearsal is. That 3 personas cannot resolve 1 percent does not argue for keeping it: an outcome that cannot clear its own threshold at the frozen n is one the arms cannot interpret either. A likely cause, recorded in spec 10: the target's roughly 10-second search spends much of each session's 82 steps on product latency.

**Pairings that lost the outcome:** retention-default (above), and `activation-full-day-plan` (0 of 75 even at 1,650,000 ms), which has left the study with `entry_removal_plan_single` (escalation 005, A4).

## 2. ICC branch: low, by its operative condition

The operative ICC is **0.555** (`rage_click_present`, sessions within personas, forward-eligible pairings only; `probes/icc_forward_eligible.json`). Module 0 recorded 0.619 including `ab-pair`, whose 50 clusters are all constant. Corrected and uncorrected estimates do not diverge (0.6189 both, as measured), so one trace governs; the uncorrected trace is recorded anyway.

A 0.555 ICC is high as a number. The branch is nevertheless **low**, by the condition that defines it: the arms run `sessions_per_persona` 1, so a within-arm rate has k0 1.00 and design effect 1.00, and the effective sample size does not collapse. n therefore comes from the power function, and the power curve is a supporting table (ruling on escalation 004, item 2).

## 3. Which quantity uses which k0 (spec 06, table 4a)

| quantity | k0 used | design effect | why |
|---|---|---|---|
| a rate within one arm (TPR given reach, FPR, reach) | 1.00 | 1.00 | each persona contributes exactly 1 session to an arm |
| a rate pooled across A arms sharing run seed 42 | A | 1 + (A − 1) × 0.555, e.g. 2.665 at A 4 | a persona recurs once per pooled arm |
| the paired arm contrast | none | none | differencing removes the between-persona component; a high ICC makes it more precise |
| module 0's coverage estimates (record only) | 3.00 | 2.111 at 0.555 | 3 sessions per persona; not used for any arm quantity |

n is computed only from within-arm rates and the paired contrast. Neither the 2.238 nor the 2.111 coverage design effect enters any arm computation.

## 4. Both power traces, and which governs

alpha 0.05 two-sided, power 0.80. Defects with no computable ceiling are powered at an assumed detection probability **p1 0.40 given reach** against p0 0 (ruling on escalation 004, item 3). The series' per-session ceilings (0.629 and 0.512 at 0.50; 1.00 at 1.00) are above 0.40, so the same assumption is conservative for them.

- **Clustered-rate (governs):** `power.clustered_rate_n(0, 0.40, icc 0.555, k0 1.0)` = **15 reaching sessions** (design effect 1.00). Under the uncorrected ICC the answer is the same, since k0 1 zeroes the ICC's effect.
- **Paired contrast:** `power.paired_contrast_n(delta 0.40, sd √(0.40 × 0.60 / 2), rho 0)` = **12 personas**.
- **Divergence, stated:** the clustered-rate requirement is larger (15 against 12), so it governs. The paired contrast alone would have allowed 12.

**From reaching sessions to n.** n per pairing = max(ceil(15 / the lowest reach among its defects), partial's reach-contrast n), uniform within the pairing (control and every seeded arm):

| pairing | lowest reach (arrival at `/saved`) | 15 / reach | partial reach contrast | **n** |
|---|---|---|---|---|
| activation-default | 64 of 75, 0.853 | 18 | 0.853 to 0.427 needs 19 | **19** |
| retention-default | 23 of 25, 0.92 | 17 | 0.92 to 0.46 needs 15 | **17** |

Achieved power at the frozen n: detection given reach 0.904 in activation-default (16 expected reaching sessions); partial's reach contrast 0.864 and 0.917. Module 8 runs at activation-default's n 19.

## 5. Dose-response: the series only, and the scope axis's asymmetry

**The failure-probability axis is the headline dose-response.** `dead_control_home_chip_05` and `_10` are identical in class, site, element (`77f79eb5` at `/`), expected signals and step cap (locked at 82), differing only in dose, 0.50 and 1.00. Only records carrying `dose_response_series` are plotted as a curve. `server_error_saved_route` is a single-dose detection case at 1.00 and is not a point on any curve. Observed TPR is reported beside the per-session ceiling, never against 1.0.

**The scope axis contributes 1 point, not a curve.** `findability_gap` is binary: it reports a gap only when a destination went unvisited, so it can fire only at total scope (k = N = 4). The scope dose-response is read on `reached_site` (arrival at `/saved`), which varies with k: control (k 0), partial (k 2 of 4), total (k 4 of 4, reach 0 by construction). `findability_gap` enters as the binary confirmation at total scope only. The 2 axes are therefore not symmetric, and no scope power curve is computed. With `entry_removal_plan_single` dropped, the scope axis is 2 levels at 1 site in the same 2 pairings, so DIFF-5 compares within a pairing, never across sites.

## 6. `session_mean_l2l3_confidence`: resolved by identification

Module 4's earlier reproduction (0.3098) admitted only complete clusters of 3 sessions, dropping personas with a replicate session that made no L2/L3 call. Under module 0's rule (every session with a non-null value; unbalanced clusters handled by Donner-Koval and Fisher's k0), `clustered.icc_oneway` reproduces module 0's 0.339165 exactly, and the forward-eligible value is 0.731411 (k 100, n 285, k0 2.8493). Recorded in `probes/icc_forward_eligible.json`; reproduced by `tools/reproduce_icc.py`. The outcome stays in the substrate as a secondary outcome. It governs no n.

## 7. The dropped defects

The designed set was 8; 5 are frozen. Each drop was "fewer defects at proper n", never the set at lower n.

| defect | dropped | reason |
|---|---|---|
| `dead_control_home_chip_025` | 2026-10-03, escalation 004 | at 1 session per persona its ceiling is 0.133 and 0.097, needing n 54 and 76 |
| `silent_save_drop_venue` | 2026-10-04, escalation 005, A1 | 0 of 75 sessions saved and then visited `/saved`; nothing to detect at any affordable n. Gate condition 3 resolved by the drop |
| `entry_removal_plan_single` | 2026-10-04, escalation 005, A4 | its only expected type is unlocalized, so it can never score a hit, and its reach contrast needs n 57 |

Records and reasons: `freeze/defect_set.json`, `_dropped_defects`.

## 8. Budget ceiling and projection

The ceiling is the module 7 plus module 8 engine budgets: **55.00 + 86.00 = 141.00**, at a pessimistic 0.25 dollars per session. Module 7: 6 units per pairing, 6 × 19 + 6 × 17 = 216 sessions, 54.00. Module 8: 15 seeded resampling units plus 3 resampled controls at n 19, 342 sessions, 85.50. Projected total 139.50, under the ceiling. The ceiling moved from 130.00 to 141.00 on 2026-10-04, when the resampled controls were added (ruling on escalation 006); `tools/inference_budget.json` `_ceiling.history` records both. The measured per-arm extrapolation is in `freeze/cost_rehearsal.json`.

## 9. Analysis code

The file list and sha256 values that output 5 originally carried are superseded by **`freeze/analysis_code.lock.json`** (output 12): every `analysis/*.py` and `analysis/*.json`, including `normalize.py`, `reach.py`, `load_engine.py` and `baseline_protocol.json`, and every `harness/patches/*.patch`. Module 9 verifies those hashes before it runs.
