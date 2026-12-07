# Escalation 003: module 5 is blocked by missing harness patches and by assertions that read module 6, 7 and 8 outputs

**Status:** CLOSED for module 5 on 2026-10-03 (module 5 green; see the last section). Carried items are named there with their owning modules. Written 2026-10-01 by the fresh session running module 5's second attempt from `HANDOFF-MODULE-5.md`. Module 5 HALTED before spending anything. No engine run was started, the target app was never patched, `pilot/` was never created, and the assertion pass did not run.

## Why the halt came before any spend

Two independent problems each guarantee that `pilot/pilot_checklist.json` cannot go fully green on this attempt, whatever the pilot shows. Paying for pilot sessions on a checklist that is known in advance to fail would spend engine money for nothing a later attempt could reuse, because each attempt's data is discarded (spec 05, Permitted downstream changes). Escalation 002 halted for the same reason.

## Problem 1: probe B cannot be applied. Its harness patch does not exist.

`harness/inject.py apply --defect dead_control_home_chip_10` looks for `harness/patches/dead_control_home_chip_10.patch` (`patch_path`, inject.py) and exits with `no patch at ...` when it is absent. It is absent. The current patch set predates the 2026-09-29 dose-response restructure (commit `a609e86`), which renamed and added defects in `design/defect_set.candidate.json` without touching `harness/patches/`:

| defect in `defect_set.candidate.json` | dose there | patch in `harness/patches/` | state |
|---|---|---|---|
| `dead_control_home_chip_025` | 0.25 | none | **missing** |
| `dead_control_home_chip_05` | 0.50 | none | **missing** |
| `dead_control_home_chip_10` (probe B) | 1.00 | none | **missing** |
| `server_error_saved_route` | 1.00 | `server_error_saved_route.patch` | **stale**: the patch hardcodes `__simShouldFail(0.5)`, the pre-restructure dose |
| `silent_save_drop_venue` | 1.00 | present, `__simShouldFail(1.0)` | ok |
| `entry_removal_saved_total` (probe A) | total, 5/5 | present | ok |
| `entry_removal_saved_partial` | partial, 3/5 | present | ok |
| `entry_removal_plan_single` | single_surface, 1/5 | present | ok |
| (none) | | `dead_control_home_intent_chip.patch` | **orphaned**: old id, dose hardcoded at 0.25 |

That breaks more than probe B:

- **Probe B** (spec 05, Inputs) cannot be applied.
- **DIFF-1** applies to every defect. It needs a patched build of each, so it cannot be evaluated for the 3 missing patches, and it would read the wrong dose for the stale one.
- **DIFF-3** needs all 3 levels of the series at 0.25, 0.50 and 1.00. None of the 3 patches exists.

The handoff says a missing input means stop, not create. Writing the patches is module 3 work: a patch has to be made, verified with apply, verify and revert, and checked behaviorally with `tools/verify_revert_crawl.py`. This module does not author them.

## Problem 2: 5 `module 5` assertions read outputs that exist only after module 6, 7 or 8

This is the same ordering defect escalation 002 found. Its resolution moved CAL-6, CAL-7 and ID-1 and missed these 5:

| id | what it needs | where that is produced | exists now? |
|---|---|---|---|
| ID-5 | "the **frozen** StateGraph" | module 6, frozen manifest entry. CAL-7 moved to module 6 for exactly this input. | no |
| CAL-5 | the sealed `freeze/baseline.measured.json` and its sealing record | module 7, after the control arm (spec 06 item 2b stage 2, spec 07 "the baseline seal") | no |
| REC-7 | the sealed `baseline.measured.json` and the **control arm's** ledger rows | module 7 | no |
| REC-6 | resampling survival share "across resampling arms" | module 8, with its plan in module 6 (`resampling_plan.json`) | no |
| DIFF-5 | `reached_site` at each k (1, 3, 5), and `findability_gap` not firing below total | needs sessions under `entry_removal_saved_partial` and `entry_removal_plan_single`. The pilot runs only probe A (total) and probe B, by spec. | no |

Under the "unevaluable is a FAIL" rule, each of the 5 is a guaranteed FAIL in module 5. Spec 06 accepts only a fully green checklist, so the gate cannot pass by construction. That is the shape escalation 002 closed for the other 3.

DIFF-5 has a second route: add the partial and single-surface scope defects to the pilot. That changes the pilot's character, and spec 05 forbids raising n "to make the pilot informative". Both routes are design decisions.

## Problem 3, found on the way and not blocking by itself: `detect.py` lacks the baseline-seal refusal spec 04 requires

Spec 04, Done criteria: "`detect.py` refuses to classify any seeded arm when `freeze/baseline.measured.json` is missing or its sha256 does not match the sealing record, and a test asserts that refusal fires rather than defaulting to an empty baseline."

`analysis/detect.py`'s `load_baseline` returns `None` when the path is missing, and classification then proceeds with no baseline. There is no sha256 check and no sealing-record read. `analysis/check_done_criteria.py` tests no such refusal (its only refusal check is clustered.py's mismatched cluster keys), yet it prints `MODULE 4 COMPLETE`. That is a module 4 done criterion that is unimplemented and also missing from the checker that claims to cover it.

It matters to module 5 because the pilot has no sealed baseline. To classify probe arms at all, the pilot has to run `detect.py` without one. That works today only because the refusal is missing. Once the refusal is added, the pilot needs an explicit, named exemption, or its own control run to serve as a baseline. REC-2's "baseline matches" term is also undefined at pilot scale for the same reason.

## What would close this (design decisions, not taken here)

1. **Patches (module 3).** Author `dead_control_home_chip_025`, `_05` and `_10` patches identical except for the dose constant. Bring `server_error_saved_route.patch` up to 1.0. Retire or rename `dead_control_home_intent_chip.patch`. Re-run module 3's apply, verify, revert and crawl-equivalence cycle for the 4 changed patches, and the determinism check for the series.
2. **Ordering.** For each of ID-5, CAL-5, REC-7, REC-6 and DIFF-5, either move it to the module that produces its input (setting `evaluated_in` to match, as was done for CAL-6, CAL-7 and ID-1), or give module 5 a stated pilot-scale form. A pilot-scale form must be a separate, added assertion, never a weakened rewrite of the existing one.
3. **Baseline refusal (module 4).** Implement the refusal and its test, add it to `check_done_criteria.py`, and decide how the pilot classifies without a seal.
4. **Optional, cheap and informative:** probe A has no missing input. If the founder wants the `findability_gap` signal-availability answer before the above is fixed, probe A can run alone, with the checklist recording module 5 as not green. Spec 05 says probe A runs first because it "can still change the design cheaply". Not done here, because it was not authorized and the module would still be red.

## State left behind

Verified at halt:

- Study repo clean apart from this file.
- Target app clean at `24926fda87cc`, 0 tracked changes, HTTP 200. It was never patched.
- Engine repo `status --porcelain` identical at start and end: 3 untracked files that predate this work.
- No background jobs. `pilot/` never created.
- `analysis/check_done_criteria.py` prints `MODULE 4 COMPLETE`, exit 0. `detect.py --fixture` verdicts match `fixture_expected.csv` on 8 of 8 rows.

Spend for module 5's second attempt, both halves:

- **Engine: 0.00 dollars**, measured directly. No run was started, so there is no `run_summary`.
- **Inference: 0.28M weighted, estimated 0.37 dollars, 14 messages** at the point the gate ran, stream `main:587de5f5`. This session's own stream, read from `-Users-minihm-Downloads-simulapp-detection-study`. `check_budget.py --module 5` exited 0.

The module did not complete, so under `docs/fresh_session_experiment.json`'s proviso this attempt's figures are reported but do not count toward the pre-registered comparison.

## Resolution (2026-10-01, founder decision)

1. **Patches (module 3).** `dead_control_home_chip_025`, `_05` and `_10` were written, identical but for the dose constant. `server_error_saved_route.patch` was corrected to 1.0 and the orphan removed. All 4 passed spec 03's full cycle with crawl equivalence (5/5 nodes, 48/48 surface), and the determinism check re-ran on `_025`. New assertion **ID-7**, `tools/check_patches.py`, is a precondition before any module applies a patch. It passes now, and against the pre-fix tree it reports all 5 drifts. Commit `a2c457e`.
2. **Ordering.** ID-5 moved to module 6 pre-freeze. CAL-5, REC-7 and DIFF-5 moved to module 7, with DIFF-5 placed after the last arm. REC-6 moved to module 8, after its last arm. Module 5 now evaluates 17. Commit `3ca1d9d`.
3. **Baseline refusal (module 4).** `detect.py` refuses seeded arms without a matching sealed baseline. There are 6 new cases in `check_done_criteria.py`, all of which fail against the previous `detect.py`. The pilot classifies with `--empty-baseline-pilot`, which is recorded. Commit `48107c6`.
4. **Probe A ran alone.** `findability_gap` fired at `/saved` at total scope, and personas reached the affected surfaces (10 of 10), so the scope-axis stop condition did **not** fire and the scope axis stands. `detect.py` scored a hit. Module 5 stays unpassed: probe B has not run, the 17 assertions are unevaluated, and `run_completed` is false (below). Engine 1.0677 dollars, measured from `run_summary`. Data discarded (`pilot/DISCARD.log`).

## Addendum: what probe A surfaced (OPEN, not fixed here)

None of these was worked around silently. Each is recorded so its owning module can decide.

| # | finding | owner |
|---|---|---|
| A1 | **`findability_gap` needs 3 `sim report` arguments spec 05 never names.** Without `--state-graph-db` and `--graph-version`, the generator is not computed at all. And `--role` defaults to `member`, while travel-intel-v5 was crawled as `guest`, which leaves 0 known states. Either way the result is a silent null on the one question probe A asks. The pilot passed a copy of `probes/recrawl/stategraph-v5.duckdb`, `--graph-version travel-intel-v5`, `--role guest`. Specs 05, 07 and 08 should name all 3. | spec 05/07/08 |
| A2 | **Module 4 has no loader from engine output to its own inputs.** `detect.py` reads `arms.json` and `reach.py` reads session events, and nothing produces either. The warehouse ledger stores no `evidence_locus`, only `finding_id = uuid5(app:type:locus)`. Decision events carry no `url_pattern`, which `reach.py`'s element branch requires, so on raw events that branch can never match. The pilot used a scratch adapter, discarded with the data. It rebuilt each locus from the evidence and kept it only when the hash reproduced the stored `finding_id`: 5 of 5 resolved. It took `url_pattern` for decisions from the same step's ptext. | module 4 |
| A3 | **`reached_site` contradicts itself for total-scope entry removal.** `reach.py` asks whether a session reached the destination (`/saved`) and acted on the removed entry. At total scope that is impossible by construction, so it reads 0 for every session. Spec 05 says a probe with no reach is inconclusive. Read through `reach.py`, probe A would be inconclusive every time, whatever the generator does. Spec 05's prose says "reached the affected surfaces", and that is what the checklist records (10 of 10). | module 4 / spec 05 |
| A4 | **`run_completed` cannot be reached.** The engine reports `partial` whenever any session ends `budget_abandon` (orchestrator status rule). 9 of 10 pilot sessions hit the source config's 180 s wall clock at 13 to 74 steps. Raising the wall clock is not allowed in the pilot ("everything else unchanged"), and a session that hits `max_steps` is also `budget_abandon`. So `completed` needs every session to finish or abandon on its own. Spec 07's done criterion (`run_summary_status` equal to `completed` for every (arm, pairing)) has the same problem and would fail for nearly every arm. ID-6 already recognizes that `partial` covers both healthy and dead runs. | specs 05/07, module 6 budgets |
| A5 | **DIFF-2: the scope N is 4, not 5.** On the clean build as served to a guest, `/session` renders only "Reload" and "Back", with no nav, so the "Saved" entry exists on 4 of the 5 observable surfaces at both a 1280 and a 390 wide viewport. Probe A removed it from 4 (patched build: 0 everywhere; `/saved` still 200 by direct URL). The module 3 correction to N=5 assumed the root-layout nav appears on every page. The partial (k 3) and single-surface (k 1) levels need the same recount. | module 2 / 3 |
| A6 | **`findability_gap` also fired at `/import` and `/itinerary`**, which the patch does not touch, because at n 10 no persona reached them. This is what an unseeded gap looks like, and the study's design already has the answer: the per-pairing sealed baseline (CAL-5, module 7) records the gaps the control arm emits, so a seeded arm is credited only with what the control did not show. Probe A asked whether the signal can fire at all, and it can. Attribution belongs to the baseline, by design. | module 7, by design |
| A7 | **The activation source config's own note says to run `reset_test_data.py --execute` before every run**, because Save writes real rows to the target's database. No spec mentions it, and module 0's runner did not do it. The pilot did not run it either, to stay within "the target is modified only through the harness". Whether arms should reset target data between runs is undecided. | spec 07 |

## Rulings on the addendum (2026-10-01, founder)

- **A4 → ruling 1.** The criterion was wrong, not the engine. A run passes when every expected session terminated, with budget-limited terminations counted as terminated. The budget-limited share is recorded per (arm, pairing) as a covariate. Specs 05, 07, 08 and 09. Commit `45deaf9`.
- **A5 → ruling 2.** N is 4. New assertion DIFF-6 counts N and k from crawls (`tools/count_scope_surfaces.py`), evaluated pre-freeze. The recount gives total 4 of 4, partial 2 of 4, and single_surface 1 of 4. The patches already implemented these doses, so only the records and header comments changed.
- **A1 → ruling 3.** `--state-graph-db`, `--graph-version` and `--role` are named in specs 05, 07 and 08. Spec 10 records the silent null as the study's own failure shape inside its measurement command.
- **A2 → ruling 4.** Module 4 owns `analysis/load_engine.py`, a documented reconstruction. A locus is accepted only when its hash reproduces the stored `finding_id`. Found while doing it: the ledger overwrites per-run findings in a shared warehouse, so the loader refuses one and modules 7 and 8 use 1 warehouse per (arm, pairing). `check_engine_join.py` tests the join against the engine's own DDL. Spec 10 records the finding.
- **DIFF-5 and REC-6 placement confirmed:** after the last arm of their module, boolean only, no verdicts before module 9.
- **A3 and A7** ruled 2026-10-01: zero reach at total scope is the signal's structure (spec 06, `reach.py`); target data is never reset and its volume is recorded per arm (`tools/target_data_volume.py`).

## A8, found 2026-10-01 while building DIFF-3 (OPEN, module 3)

**`inject.py apply --seed N` records the seed and never delivers it to the build.** The oracle reads `NEXT_PUBLIC_SIM_STUDY_DEFECT_SEED` at build time. `cmd_apply` logs `args.seed` to `apply_log.jsonl` and passes nothing to the build, so the build sees the variable unset and the oracle uses seed 0. The only thing that has ever delivered a seed is `tools/determinism_check.py`, which writes `web/.env.production` itself before calling `apply`. Every other build in this study, the pilot's included, ran at seed 0 whatever `--seed` said. Arms that rely on `--seed` to give each resampling or dose arm its own failure pattern would all run the same pattern, and the log would record seeds they never used. That is the study's failure shape again: the record says one thing and the build did another, and nothing errors. DIFF-3 states its seed explicitly as 0 (unset) for this reason. Owner: module 3. The fix belongs in `inject.py`, which must deliver the seed and verify it reached the build.

## The assertion pass, 2026-10-01 (module 5 NOT green: 3 of 17 FAIL)

Run over both probes' data at once, then discarded. Module 5 assertions: **14 pass, 3 fail.** Per the rule, each failure goes back to its owner, and the sequence does not proceed to module 6.

| id | result | what failed, and where it goes |
|---|---|---|
| DIFF-1 | **FAIL** (7 of 8) | `silent_save_drop_venue`: its signature is present (the app's API shows the save was not persisted), but its PText at its own declared location (`/venues/<id>`, after Save and a reload) is identical in both builds. The app keeps venue state in localStorage, so the venue page shows "Saved" whether or not the server stored it. The drop is visible only on `/saved`, which reads the server. A persona at the defect's site cannot see it there. Owner: module 3 (patch) and module 2 (where the record says the effect lives). |
| CAL-1 | **FAIL** | `clustered_rate` estimates its own ICC per path rather than carrying the measured one. Within an arm every cluster holds 1 session, and `icc_oneway` then forces `msw` to 0.0 and reports status "computed" with icc 1.0, printing "not estimable" as a perfect intra-class correlation. The design effect is unaffected only because k0 is 1 there. Owner: module 4 (`clustered.py`) and module 6. |
| REC-2 | **FAIL** (probe A) | `false_positives.csv` 3, formula 4. The 1 unlocalized `funnel_segment_deviation` finding is excluded from false positives by `detect.py`'s "unlocalized never scored" rule (it appears only as corroborating), and the assertion's formula has no term for it. Probe B agrees. Whether the classifier or the formula changes is a design decision; the assertion is not weakened here. Owner: module 4. |

Passes worth stating: DIFF-3 observed 49, 99 and 200 failures in 200 trials, matching an exact emulation of the injected oracle draw by draw. DIFF-4 passed on the clean build and on both probe builds. REC-4 passes on the pilot's realized ICC, and also on module 0's substrate, where `clustered.py` and the independent computation agree to 1e-6 on all 3 outcomes, `session_mean_l2l3_confidence` included. The carried discrepancy is therefore between `clustered.py`'s input filtering and module 0's recorded 0.339, not an estimator disagreement. It stays carried and must be resolved, or the outcome dropped, before module 6.

## A9, A10 and a checker defect, found during the pass (OPEN)

- **A9: the DIFF-4 gate writes to the target.** Its silent-save signature clicks Save, writing 1 real `user_venue_state` row, and in the pilot it ran inside the data-volume window, so each probe's "+1 row" may be the gate rather than personas. Spec 07 now takes the start reading after the gate. A gate that mutates the system it guards should be stated as doing so. Owner: module 7.
- **A10: personas make judgment calls on `about:blank`.** Both probes emitted `confusion_topology` at url_pattern `blank`, with enough L2/L3 decisions there for a p10 stat. A page that is not part of the target is producing a finding about the target. In the sealed baseline it would be excused per pairing, but the baseline is the wrong place to absorb a harness artifact. Owner: module 4 (matching), possibly an engine finding.
- **Checker defect, caught and fixed before use:** the first DIFF-1 run read the silent-save signature from `/saved`'s rendered count, the page `server_error_saved_route` breaks, so "could not read" was recorded as "not persisted" and flagged as collateral on 2 defects. Fixed to read the app's API directly, with an unreadable result recorded as unmeasured. The study's own failure shape, inside its own checker.

## Rulings on the assertion failures and A8 to A10 (2026-10-03, founder), and what was done

| item | ruling | done | commit |
|---|---|---|---|
| DIFF-1 | defect-set problem: move silent_save to where it is observable, or out of the set | Recounted on the served build: observable only on `/saved` ("Saved (0)" against "(1)"); the venue page is identical in both builds. Relocated to `/saved`, route-level; patch record reissued; DIFF-1 re-checked for it at the new location: PASS. Expected taxonomy types remain OPEN for module 2. | `0aeb311` |
| CAL-1 | `icc_oneway` refuses rather than computes | Raises `IccNotEstimable` for fewer than 2 clusters, no within-cluster df, or 0/0. `clustered_rate` takes the measured ICC as a required argument, so every path carries the same one. | `e91c230` |
| REC-2 | change the formula, not the classifier | Unlocalized term added (prior text kept). `detect.py` reports unlocalized findings per arm; export and registry carry the count. | `10666b4` |
| A8 | fix before module 6, and assert the effective seed | `inject.py` delivers the seed, refuses a seed-reading patch without one, and reads the seed and dose compiled into the served bundle. The config's variable also lacked `NEXT_PUBLIC_`. New ID-8: static and behavioral halves PASS. | `4c54491` |
| A10 | exclude about:blank at the loader, counted | `load_engine.py` excludes non-target url loci and counts them per arm. | `2ebef97` |
| carried ICC | resolve or drop | Resolved: the earlier reproduction admitted only complete clusters of 3. Under module 0's rule the estimator reproduces 0.339165 exactly; forward-eligible 0.731411. `tools/reproduce_icc.py` | `3dfe352` |
| spec 10 | record the optimistic-UI limit, about:blank, and the checker defect | Recorded. | `1806ecd` |

**Module 5 is still not green on record.** The checklist reflects the last assertion pass, in which DIFF-1, CAL-1 and REC-2 failed. All 3 are fixed in code, and DIFF-1 is re-verified for the relocated defect. But the module's assertion pass runs over both probes' data in one attempt, and no attempt has run since the fixes. Another both-probe attempt costs about 2.21 dollars of engine spend against the 1.06 left in module 5's 5.00 budget. The open items for module 6 are module 2's expected taxonomy types for the relocated defect, and A9.

## Post-fix assertion pass, 2026-10-03: 16 of 17; REC-4 needs a ruling (OPEN)

After the fixes, the build checks reran and both probes ran in one sequence. DIFF-1 now passes on all 8 defects, the relocated silent save included, and CAL-1 and REC-2 pass. ID-8 passed both halves, every DIFF-4 gate passed, and every per-probe check is true. With the volume reading taken after the gate, neither probe added a `user_venue_state` row, which confirms A9.

**REC-4 is unevaluable on 1 of its 3 outcomes.** `completion_family_outcome` was 0 in all 20 pilot sessions (no persona completed), so its realized ICC is 0/0 and does not exist. `clustered.icc_oneway`, as fixed under CAL-1, refuses it, and the independent computation refuses it identically. On the 2 outcomes where an ICC exists, the 2 computations agree exactly. Before CAL-1, `icc_oneway` returned 0.0 here, and this line would have looked like an agreeing measurement.

The rule says an assertion that cannot be evaluated is a FAIL, so it is recorded as one, and the evaluator was not changed to call 2 refusals agreement. **The decision is the founder's.** Do 2 identical refusals of a quantity that does not exist count as agreement? Or must REC-4 be evaluated on data where every outcome varies, which the pilot cannot guarantee at n of 10 since a 0-completion pilot is plausible? Module 5 is not green until this is ruled.

A runner note: network-idle waits became unreliable on 2026-10-03, because the target's pages keep loading external images. The build checker now waits for `load` plus a fixed 2 s settle. The first relaunch of this pass was stopped for that reason, its applied patch was reverted through the harness, and the pass then ran from the start.

## REC-4 split and module 5 green (2026-10-03, founder ruling)

REC-4 was split into **REC-4a** (the 2 computations agree within 1e-6 wherever an ICC is estimable) and **REC-4b** (wherever it is not, both refuse identically). REC-4b's power was verified before acceptance: against the pre-fix `clustered.py` it fails on a constant outcome (0.0 reported as computed) and on 1-member clusters (1.0). Against the current code it passes. Both lines were evaluated from the post-fix pass's recorded per-outcome statuses (agree, agree, both refuse), made against the pilot data before its discard: REC-4a and REC-4b both PASS. **`pilot/pilot_checklist.json` is now fully green: 18 of 18 module 5 assertions, and every per-probe check true for both probes.** No pilot run was repeated for the split; a rerun would cost about 1.44 dollars if the founder wants the green backed by a fresh run.

**This escalation is CLOSED for module 5.** Items carried to later modules, each recorded where it is owned:
- the relocated silent save's expected taxonomy types (module 2);
- `completion_family_outcome` under the frozen budgets (spec 06, pre-freeze step 1b; already dropped for `activation-full-day-plan`);
- A9 in module 7's procedure (spec 07).
