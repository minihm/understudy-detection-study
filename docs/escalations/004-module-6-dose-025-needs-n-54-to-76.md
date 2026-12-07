# Escalation 004: module 6 halts at the power analysis. The 0.25 dose level needs n of about 54 to 76, not 15.

**Status:** RULED 2026-10-03 (`docs/rulings/2026-10-03-escalation-004.md`): option B, all 5 proposals accepted as written, spend gate to be fixed and /saved reach measured before the freeze. Written 2026-10-03 by module 6's first cold session, after the review gate passed (`docs/rulings/2026-10-03-module-6-review-gate.md`). Module 6 HALTED before spending anything. No rehearsal session ran, no file under `freeze/` was written, the target app was never patched, and no engine budget was changed.

## Why this is a halt and not a step

Spec 06 output 4 sets n by the power analysis, and if n is unaffordable the response is "fewer defects at proper n". Both branches are design decisions. Raising n raises the module 7 and 8 engine budgets several times over. Dropping a defect changes frozen item (a). Neither belongs to an executing session. Under `PORTFOLIO_DURABLE.md` section 6 a halt also ends the session.

## The finding: the 0.25 level's ceiling was computed per persona, and the arms run 1 session per persona

`design/defect_set.candidate.json` `_predicted_detection_ceiling` takes `click_budget_per_persona_unseeded` from module 0's `intent_element_coverage.csv` (eid `77f79eb5` at `/`, actions divided by personas):

| pairing | actions | personas | sessions in module 0 | clicks per persona | clicks per **session** |
|---|---|---|---|---|---|
| activation-default | 1005 | 25 | 75 (3 per persona) | 40.2 | **13.4** |
| retention-default | 252 | 25 | 25 (1 per persona) | 10.1 | **10.1** |

The arms run `sessions_per_persona` 1 (spec 06 output 4), so the click budget a persona has in an arm is the per-session figure. In retention-default the two figures coincide. In activation-default the recorded 40.2 is 3 sessions' worth of clicks. With the same run-of-3 recursion the record used (it reproduces the record's 0.374 at 40.2 clicks):

| dose | activation, as recorded (40.2) | activation, per session (13.4) | retention (10.1) |
|---|---|---|---|
| 0.25 | 0.374 | **0.133** | 0.097 |
| 0.50 | 0.961 | **0.629** | 0.512 |
| 1.00 | 1.000 | 1.000 | 1.000 |

The caveat in the record still applies: the click budget is measured on the unseeded build, so these are lower bounds.

## What that does to n

Control rate on the defect element: 0 of 75 sessions in activation-default and 0 of 25 in retention-default have any `rage_click_present` (`probes/coverage_session_substrate.csv`), so p0 is 0. The within-arm rate takes k0 1.00 and design effect 1.00 (spec 06 table 4a). The paired contrast takes rho 0, not 0.555: the control outcome is constant at 0 here, so it carries no covariance with the seeded outcome. Using 0.555 would understate n.

| level, pairing | ceiling | n, clustered rate | n, paired | power at n 15 |
|---|---|---|---|---|
| 0.25, activation-default | 0.133 | **54** | 52 | 0.33 |
| 0.25, retention-default | 0.097 | **76** | 74 | 0.25 |
| 0.50, activation-default | 0.629 | 8 | 5 | 1.00 |
| 0.50, retention-default | 0.512 | 11 | 8 | 0.98 |
| 1.00, both | 1.000 | 2 | 1 | 1.00 |
| 0.25, activation, at the recorded ceiling 0.374 | 0.374 | 16 | 14 | 0.85 |

`analysis/power.py`, alpha 0.05 two-sided, power 0.80. The last row shows why the planning n of 15 looked sufficient: it holds at the recorded ceiling and fails at the per-session one. The 0.25 level is inside the measurable range, because its ceiling is above 0. n 15 is therefore underpowered across the measurable range, which is the condition spec 06 says moves n up.

n has to be uniform within a pairing. `clustered.paired_contrast` refuses unless control and seeded arms carry identical cluster keys, so the control arm in a pairing must run the same personas as the most demanding seeded arm there.

## What each response costs

Arm units, one defect per arm: activation-default 8 (3 series levels, server error, silent save, total, partial, control), retention-default 7 (the same minus silent save), activation-full-day-plan 2. That is 17, matching `tools/inference_budget.json`. Per-session engine cost is not yet measured at the frozen budgets. Module 5's pilot spent 5.3833 over 40 sessions, **0.135 per session**, with most sessions cut off by a 180 s wall clock. A longer clock lets sessions run toward the step cap, so 0.135 is a floor rather than a central figure. The budgets now in force assume 0.098.

| option | module 7 sessions | module 7 engine at 0.135 to 0.25 | against 25.00 |
|---|---|---|---|
| A. Full set, n 54 / 76 / 15 by pairing | 8x54 + 7x76 + 2x15 = 994 | 134 to 249 | 5x to 10x |
| B. Drop the 0.25 level; n 15 everywhere (series at 0.50 and 1.00) | 15 units x 15 = 225 | 30 to 56 | 1.2x to 2.2x |
| C. Keep 0.25 in activation-default only (drop retention-default from the 3 series levels) | 8x54 + 4x15 + 2x15 = 522 | 70 to 131 | 3x to 5x |

Module 8 scales the same way under A and C, because each defect's single resampling pairing carries 3 arms at that pairing's n.

**Recommendation: B.** It is the response spec 06 names ("fewer defects at proper n"). It loses the least per dollar: even at proper n, the 0.25 level's TPR is bounded near 0.10 to 0.13 by the `rage_click` threshold, which the study has already committed to reading as the threshold rather than as detection. The cost is that the headline dose-response has 2 levels, not 3, and the write-up must say so. B still needs budgets above 25.00 unless the rehearsal comes in near 0.11 per session.

## The other decisions this ruling should cover, so the next session can run without stopping again

1. **The ICC branch.** The ICC is high (0.555), but at `sessions_per_persona` 1 the within-arm design effect is 1.00, so the effective sample size does not collapse. That collapse is the condition spec 06 gives for the high-ICC branch. Proposed: record the branch as **low-ICC by its operative condition**, with n taken from the power function, and state that the ICC itself is high.
2. **Single-dose and scope defects have no computable ceiling.** Their n needs an assumed detection probability given reach (spec 06, Forbidden changes: probe data and assumed probabilities only, no pilot detection results). Proposed: assume p1 0.40 against p0 0, which needs 15 reaching sessions, with power 0.885 at 15. /saved is reached in 23 of 25 retention-default sessions. In activation-default it is reached by 25 of 25 personas over 3 sessions each, so per-session reach is not measured and lies between 0.33 and 1.0. At low reach, n 15 sessions is fewer than 15 reaching sessions, and n for the /saved defects in activation-default would rise.
3. **Wall clock and completion, as one decision (gate condition 1).** Completion depends on the wall clock. In module 0 at 80 steps, completions in activation-default came at up to 1113 s (8 of 75 by 180 s, 19 by 600 s, all 21 by 1200 s), and in retention-default at up to 338 s (all 9 by 600 s). Proposed: `max_wall_ms` 1,200,000 for every defect on activation-default or retention-default, with completion retained there, and `max_steps` per spec 06's margin rule (series 80; server error, silent save, total and partial 82). For `entry_removal_plan_single` (activation-full-day-plan only, 59 steps), completion is dropped (0 of 75 at any budget) and the wall clock is set for reach only. A longer clock raises per-session cost, which is why it belongs in this ruling.
4. **Near-zero threshold for completion (gate condition 2).** Proposed for `power_analysis.md`: drop the outcome in a pairing where its rate at a comparable budget is at or below **1 percent**, about 2.4x the `abandon_decision_present` precedent (2 of 475, 0.42 percent). The operative evidence is module 0's rate at comparable caps, because the rehearsal's 3 sessions per unit cannot resolve a 1 percent rate. The rehearsal confirms the pairing (spec 06 step 1b) and does not set it.
5. **Module 6's engine budget for the rehearsal.** At 15 units (option B) x 3 sessions at 0.135 to 0.25, the rehearsal costs 6.08 to 11.25, against the 6.00 in force. Proposed: 12.00, committed before the first rehearsal session.
6. **Gate condition 3 is still open.** Module 2's expected types for `silent_save_drop_venue` at `/saved` are unresolved. That is module 2's decision. It does not block the power analysis or the rehearsal, and it blocks the freeze commit.

## Defects in tooling found on the way, not fixed (no ruling needed to record them)

- `tools/check_budget.py --module 6 --since 2026-10-03` counts module 5's session (`main:587de5f5`, 7.27M weighted) against module 6's 10.4M budget, because `--since` has day granularity and module 5 ended on the same day. Module 6's own session (`main:93000621`) was 0.59M at the check. The gate exits 0 and reads 76 percent of budget used, a figure that is mostly another module's spend. This is the "read another session's transcripts" failure spec 06 already names, arriving through the date filter rather than the project directory. It needs a session filter or a timestamp `--since`.
