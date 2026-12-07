# Escalation 002 — module 5's cost rehearsal cannot evaluate its halt condition before module 6 exists

**Status:** CLOSED 2026-09-29 by founder decision; see Resolution at the end. Written 2026-09-29 by the fresh session executing module 5 from `HANDOFF-MODULE-5.md`. Module 5 HALTED before the rehearsal spent anything. No engine run was started, the target app was never patched, and the assertion pass did not run.

## What halted

`specs/05-smoke-pilot.md`, Cost rehearsal, requires the rehearsal to:

1. run at the **frozen `max_steps`** ("never at a reduced pilot cap"),
2. extrapolate each (arm, pairing) to **its own frozen n**,
3. **halt if the extrapolation exceeds the module 6 ceiling**, and record "the frozen n it extrapolates to, the module 6 ceiling".

None of those 3 inputs exists. All 3 are outputs of module 6, which runs after module 5:

| input the rehearsal needs | where the specs say it is set | exists now? |
|---|---|---|
| budget ceiling for the real run | spec 06, Inputs: "The budget ceiling for the real run is set in this module and recorded in the manifest." | no. `freeze/` does not exist. |
| frozen n per (arm, pairing) | spec 06, output 4, `freeze/n_per_arm.json`, set by the power analysis | no |
| frozen `max_steps` per defect | spec 06, output 6, `session_budgets.json`: "site p90 step depth plus a stated margin". The margin is stated nowhere yet. | no |

A 4th input is also unnamed. `docs/PIECE_ONE_STATE.md` ("Arm projection") gives arm cost as 147 dollars with the L1 bypass live (engine `9e47dcc`) and 37 dollars with it fixed (`b7bc7e8`), and says "the arms opt in to the fix explicitly". No spec or study file names the run-config field that opts in. A rehearsal run without it would be measured in the regime roughly 4x more expensive than the one the arms are projected in.

Under the handoff's rule that a missing input means stop rather than something to create, the rehearsal cannot run. Supplying any of these values from inside module 5 would mean making module 6's frozen decisions in the wrong module and without its power analysis. Running the rehearsal anyway would spend engine money on a figure with nothing to compare it to.

## The same ordering problem in the assertion list

These assertions in `design/assertions.json` assert about module 6's frozen outputs:

| id | asserts about | owner_on_fail |
|---|---|---|
| CAL-6 | each defect's frozen `max_steps` against p90 plus the margin | module 6 |
| CAL-7 | the frozen StateGraph against the manifest | module 6 |
| ID-1 | distinct finding_ids per defect within an arm (needs the arm plan) | module 6, arm plan |

Before module 6, these assertions cannot be evaluated, and the spec says "an assertion that cannot be evaluated is a FAIL, never a skip." Spec 06 says module 6 proceeds only on a fully green module 5 checklist. So module 5 cannot go green until module 6 has run, and module 6 cannot run until module 5 is green. As written, the gate can never pass. It did not come up earlier because nothing has executed spec 05 end to end since the assertion stage and the rehearsal were added on 2026-09-28 and 2026-09-29.

## The inference measurement has been reading the wrong transcript

`tools/inference_cost.py` defaults to `--project -Users-minihm-Downloads-simulapp`, the ENGINE repo's transcript directory. `tools/check_budget.py` calls it without `--project`. A study session launched from the study repo therefore gets a gate that measures a different session.

This session measured both ways on 2026-09-29:

| invocation | stream it read | weighted | messages |
|---|---|---|---|
| `check_budget.py --module 5 --since 2026-09-29 --engine-usd 0.0` (as the handoff says) | `main:82598733`, the previous long session in the engine project dir | 4.83M | 25 |
| `inference_cost.py --project=-Users-minihm-Downloads-simulapp-detection-study --since 2026-09-29` | this session | 0.24M | 16 |

The gate passed (exit 0), but it passed on the other session's figures. The `=` form is required because argparse reads a value starting with `-` as a flag.

Consequence for `docs/fresh_session_experiment.json`: its in-session baseline (444,283 cache read per message) was measured in the engine project dir, which matches where the previous session ran, so the baseline itself is probably correct. Any fresh-session figure has to come from the study project dir, and a gate that halts on inference spend is not checking a study session until the default is fixed.

## What would close this

These are design decisions and are not taken here:

- **Ordering.** Either move the cost rehearsal and CAL-6 / CAL-7 / ID-1 to a pre-freeze step inside module 6, after n, budgets and ceiling are computed and before they are frozen. Or give module 5 provisional values that are named as provisional, with module 6 required to re-check against them.
- **The bypass opt-in.** Name the run-config field, in spec 05 and spec 06.
- **The tooling.** Give `inference_cost.py` a default project matching the repo it lives in, or make `check_budget.py` require `--project`.

## State left behind

Verified at halt: study repo clean apart from this file; target app clean at `24926fda87cc`, 0 tracked changes, HTTP 200; engine repo `status --porcelain` identical to its value at start (3 untracked files that predate this work); no background jobs; `pilot/` never created; `analysis/check_done_criteria.py` passes ("MODULE 4 COMPLETE"); `detect.py --fixture` verdicts match `fixture_expected.csv` on all 8 rows.

Spend for module 5: engine **0.00 dollars**, measured directly (no run was started). Inference **0.24M weighted, estimated 0.31 dollars** at the point this was written, from the corrected invocation above.

## Resolution (2026-09-29, founder decision)

- **Ordering.** The rehearsal and CAL-6, CAL-7 and ID-1 moved to a module 6 pre-freeze step: power analysis, then `max_steps`, n and the ceiling (committed before the first rehearsal session), then the rehearsal, then the 3 assertions, then the freeze commit. Module 5 keeps the other 22 assertions. Each assertion now carries `evaluated_in`. Specs 05 and 06, `design/assertions.json`.
- **Step margin.** Stated in spec 06, output 6: +10 steps, absolute, over the deepest p90 across the defect's pairings (caps 80, 82, 82, 82, 82, 59).
- **Bypass opt-in.** `unlatch_cache_guards: true` is named in spec 05 (pilot config), spec 06 (rehearsal and budgets) and spec 07 (arm configs and the config-load check, which module 8 inherits).
- **Budget gate.** `tools/check_budget.py` requires `--project`, prints the streams it read, and halts on an unmeasured engine half.
- **Tracked outputs.** `.gitignore` tracks `pilot/run-pilot.json`, `pilot/pilot_checklist.json` and `pilot/DISCARD.log`. The rehearsal writes `freeze/cost_rehearsal.json`, with its run data under the ignored `rehearsal/`.
- **Fixture.** Spec 04's criterion was restated as a verdict match over 3 of 11 columns. Widening `fixture_expected.csv` stays open as module 4 work.
- **Recorded** in spec 10, output 1. `HANDOFF-MODULE-5.md` was rewritten for the second attempt. The cost experiment's first attempt is recorded as not counted in `docs/fresh_session_experiment.json`.

Still open and not decided here: the module 6 engine budget in `tools/inference_budget.json` is 0.00 dollars and must be set before the rehearsal runs (until then the gate halts on the first dollar); and module 5's own engine budget of 2.00 dollars was written to cover the pilot and the rehearsal together.
