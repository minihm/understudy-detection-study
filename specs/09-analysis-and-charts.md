# Module 9: Analysis and charts

> **Amended 2026-10-06, freeze amendment 1 (`freeze/amendments/2026-10-06-amendment-1.json`), founder ruling `docs/rulings/2026-10-06-dry-reads-09-10.md` on the cold dry reads `docs/dry_reads/09.md` and `10.md`.** Applied before any arm data existed. (1) **Implementation is permitted, not only chart code.** Writing the per-session table, the reach join, the export aggregates and the survival result implements analysis the freeze already specifies and does not change what counts as a hit (Permitted downstream changes). (2) **Two distinct detection quantities, never averaged.** Per-session TPR for `rage_click` (it alone carries `incident_by_session`), and per-run verdicts for `confusion_topology` and `findability_gap` (their evidence carries no session). They are reported side by side as 2 quantities and never collapsed into 1 number. That 3 of the 5 defects (`server_error_saved_route`, `entry_removal_saved_total`, `entry_removal_saved_partial`) have no per-session resolution is itself a finding about the instrument, and is stated as one. (3) **The control arm's FPR is 0 by construction, with no denominator.** That is a property of the design (`detect.py` never counts a control-arm finding as a false positive), not a result. The FPR is measured on the SEEDED arms against the sealed baseline, as piece one's own escalation ruled. (4) **Realized ICC is not estimated.** At `sessions_per_persona` 1 it is not estimable (`clustered.icc_oneway` raises `IccNotEstimable`), which is expected and already ruled. The probe value is cited from `probes/icc_forward_eligible.json` (0.555, `n_per_arm.json` `operative_icc`), not `probes/icc.json` (0.619, includes ab-pair). (5) **The bootstrap seed is 20261006**, frozen by the amendment before any arm ran. (6) **1 baseline per population.** Module 8 seals 3 more; `detect.py` runs once per population with that population's baseline and sealing record. (7) **REC-6 is evaluated here** (moved from module 8, `design/assertions.json`). The remaining dry-read findings for this module are listed open in the amendment and are not resolved by it.


> **Spec change 2026-10-08, recorded not silent: a published-figure verifier is added** (spec 09 output 11, spec 10's gate and done criteria). Authority: founder instruction of 2026-10-08. **This is not a freeze amendment and does not need one.** It edits no frozen file, adds no verdict and changes nothing about what counts as a hit. The specs are not hash-locked, and `analysis/verify_report_figures.py` is a new file rather than one of the 12 in `freeze/analysis_code.lock.json`, so it falls under spec 09's permitted downstream changes in the same category as `analysis/charts.py`. Applied before any arm data existed: at the time of writing `results/` is empty and `report/` does not exist. Recorded here because this repository's rule is that an input changes by a dated note and never by a silent edit.

## Context for a fresh session

The seeded detection study's runs are complete: module 7 produced the control arm and seeded dose arms, module 8 produced the resampling arms (jitter reseeds and a perturbed archetype mix). The defect set, detection criterion, n per arm, analysis code, and stopping rule were frozen at module 6 and committed to the public repo before any run. This module runs the frozen analysis code exactly once over the real data and produces the study's result artifacts and its 4 charts. The freeze rule for this phase: presentation may change freely, computation may not; nothing here can change what counts as a hit.

The 4 charts come from the design, and each result artifact feeds at least 1 of them:

1. Detection rate against dose, with clustered confidence intervals.
2. The power curve (sessions to detect at 80 percent).
3. The control arm false positive distribution.
4. The resampling survival result.

Statistical framing restated: the design is nested and paired. Within each pairing the detection arms share a run seed, so the same synthetic individuals appear in the control arm and every seeded arm, and the primary arm contrast is a within-persona paired comparison computed by the frozen `clustered.py` (between-persona variance removed from the contrast). Rate estimates use cluster bootstrap over `{run_seed}:{persona_id}` clusters; design effect is 1 + (k0 - 1) * ICC, with Fisher's k0 as the cluster-size term. If module 6 recorded the high-ICC branch, the power curve is the headline artifact and the writeup module leads with it.

Repos and paths:

- Engine repo (read-only, untouched here): `<engine>`
- Study repo: `.`
- Frozen code: `analysis/detect.py`, `analysis/clustered.py`, `analysis/power.py`, `analysis/matching_table.json`, `analysis/export_schema.json`, `analysis/metrics_registry.json`, hash-locked by `freeze/analysis_code.lock.json`.

## Objective

Run the frozen analysis code over the completed runs to produce the detection outcomes, clustered statistics, power curve, resampling survival share, public export table, and the 4 chart images.

## Inputs

- `freeze/` (all files; hashes verified before anything executes).
- `runs/run_log.json`, every `runs/<arm_id>/<pairing_id>/warehouse.duckdb` (1 per (arm, pairing) since 2026-10-01), and every `runs/<arm_id>/<pairing_id>/storage/events.duckdb`, joined to the analysis code only through `analysis/load_engine.py`, all opened read-only.
- Per population, the sealed baseline and its public sealing record: `freeze/baseline.measured.json` with `freeze/baseline_seal.control.json` (module 7's arms), and `freeze/baseline.measured.<population>.json` with `freeze/baseline_seal.<population>.json` for `rs_reseed_1`, `rs_reseed_2` and `rs_mix` (module 8's arms). `detect.py` is invoked once per population, `--baseline <that population's file> --sealing-record <its seal record>`, never with another population's baseline.
- `probes/icc_forward_eligible.json` (module 0; 0.555, the operative value in `freeze/n_per_arm.json`), cited as the probe-time ICC. Realized ICC is not estimated (amendment 1 item 8).
- Bootstrap seed: **20261006**, frozen in `freeze/amendments/2026-10-06-amendment-1.json` `bootstrap_seed` before any arm ran, and copied into `runs/run_log.json` `bootstrap_seed`; the seed used is echoed into `results/analysis_provenance.json`, and any other value is a frozen-plan violation.

## Outputs

All under `results/`:

Diagrams are AVAILABLE, not required. A visual goes in only where the content calls for one, and this piece should not be padded with them; the write-up (module 10) decides which are used and may use none. Candidates, each of which explains something the prose has to work hard to carry: the nesting structure (sessions within personas within segments, plus the pairing dimension, which is the part readers most often get wrong); the injection and revert cycle (apply, verify, run, report, revert, verify); the asymmetric arm structure across modules 7 and 8 (a pre-specified subset multi-pairing in 7, always one pairing in 8); and the criterion's decision path from a finding to hit, near miss, or miss. Any diagram used is generated by `analysis/charts.py` alongside the charts, from the same frozen data, and is visually verified in its rendered form rather than trusted to an exit code.


1. `analysis_provenance.json`: recomputed sha256 of every frozen analysis file against `freeze/analysis_code.lock.json` (all must match), the bootstrap seed, the run ids analyzed, and the invocation commands.
2. `detection_outcomes.csv` and `false_positives.csv` from `detect.py` (verdict per arm x defect; every non-matching finding).
3. `tpr_by_dose.csv`: 2 DISTINCT quantities, in separately labelled rows and never averaged or pooled (amendment 1 item 8). (a) Per-session TPR for `rage_click` (the chip defects), with bootstrap intervals clustered over `{run_seed}:{persona_id}`, from `clustered.py`. (b) Per-run verdicts for `confusion_topology` and `findability_gap`: the verdict per (arm, pairing), 1 bit each, reported as counts of runs with no interval, since their evidence carries no session. Plus `near_miss_rate` where it is defined. The file states that 3 of the 5 defects have no per-session resolution.
3b. `paired_contrasts.csv`: the primary arm contrast, reported as the design defines it: per (defect, pairing, substrate outcome), the mean within-persona difference between the seeded arm and the control arm (same individuals by the frozen seed plan), with persona-bootstrap confidence intervals from `clustered.py`'s paired path. `rage_click_present` rows are marked primary.
4. `fpr_control.csv`: the false positive rate measured on the SEEDED arms against the sealed baseline of their population, with its per-locus distribution, beside the control arm's `baseline_size_by_pairing` as an unadjudicated upper bound. The file states that the control arm's FPR is 0 by construction, with no denominator, as a property of the design rather than a measured result.
5. `power_curve.csv`: sessions to 80 percent detection as a function of dose, computed from `power.py` at the realized per-session detection probabilities where those exist (the `rage_click` quantity only) and the operative probe ICC 0.555; includes achieved power at the frozen n per arm. No realized ICC is estimated.
6. `resampling_survival.csv`: per baseline hit (module 7 seeded arms), whether the same defect was a hit in each reseed arm and in the perturbed-mix arm, and the survival share overall and by family. Survival of a finding means the frozen criterion classifies the same defect as a hit in the resampled arm. Interpretation constraint that must be stated in this file's accompanying notes column (or a sibling `resampling_survival_notes.md`) and carried into every chart or table built from it, an observed property of the instrument (engine spec-change 105 note, final section; `sim/store/decision_cache.py:19`; 02 S3): the L1 decision cache is keyed by `archetype_id`, and L2/L3 prompts use only the archetype-level subset of the persona, never the full jittered persona card, so persona jitter does not reach the decision on any cache-hit or model-tier path; jitter expresses only through L0 rule decisions, think-time, and input dynamics. A jitter-reseed survival result therefore tests persona-construction sensitivity on those paths only, and the perturbed-archetype-mix arms are the stronger population test. The survival share must never be presented as if jitter reseeding perturbed the full decision path.
7. `icc_realized.json`: the probe-time ICC (0.555, `probes/icc_forward_eligible.json`) and design effect used, and the statement that the realized ICC is not estimable at `sessions_per_persona` 1 (`IccNotEstimable`); this module does not try to estimate it.
7b. `assertions_module9.json`: REC-6 (moved from module 8; text and `owner_on_fail` as `design/assertions.json` states them), 1 named pass or fail line; an assertion that cannot be evaluated is a FAIL.
8. `export_table.csv`: the public export via the frozen `export_study_table.py` and `export_schema.json`.
9. `session_clip/` (optional, decided by module 10): a short sequence of EXISTING captured frames from one arm session, each frame annotated with that step's recorded decision. No new capture and no re-run; the frames already exist under the arm's `storage/screenshots/`. Three constraints make a clip usable, and all three are checkable BEFORE the run from the coverage map and the chosen injection site, so a clip that cannot satisfy them is not attempted:
   - The seeded defect must be visible in the frames. A clip of working features proves nothing about detection.
   - The path the session walks must have no defect other than the seeded one. The target is a mid-development build with unrelated half-built areas, and a clip wandering into those teaches a reader about the app rather than about the instrument.
   - The session must be one the frozen criterion scored, and which session is used is fixed by a rule stated before the run (see spec 10's eligibility rule), never chosen afterwards from what looked best.
10. `charts/`: `tpr_by_dose.png`, `power_curve.png`, `fpr_control.png`, `resampling_survival.png`, each generated by a script added at `analysis/charts.py` (chart code is presentation and may be written now, post-freeze; it reads only files 2 through 7 and computes no statistics of its own). Render each chart from its named CSV and visually verify the rendered output, since exit codes do not establish that a chart is readable.

11. `figure_registry.json` and `analysis/verify_report_figures.py`: **the published-figure check.** Every number and every chart that module 10 is allowed to put in the report is registered here, and the script recomputes each one from the committed contents of `results/` alone.

    **The registry is the source, not a transcription of the report.** Each entry names the claim, the file and column it comes from, the recomputation that produces it, the value, and the rounding the report may use. Module 10 writes figures out of this file. It does not write a figure and then add an entry to match, which is the direction that makes a check ornamental.

    **Constraints on the script.** Both scripts are hashed into `results/analysis_provenance.json` with the module's other new code. The checker reads only files 1 through 8 under `results/` and the registry. No engine, no `warehouse.duckdb`, no `events.duckdb`, no network, no import of `load_engine.py`. It recomputes rather than compares stored values to themselves: an entry whose recomputation is `read cell X` and whose expected value is cell X checks nothing and is a registry defect. It prints one line per entry with the recomputed and registered values, and **exits non-zero if any entry disagrees beyond its stated tolerance**, naming each failure.

    **Tolerance is declared per entry, not global.** Most entries are exact. An interval endpoint from the bootstrap is exact given the frozen seed 20261006 and is registered as exact. Where a report rounds, the registry holds the unrounded value and the rounding rule, so that a disagreement in the last digit is a real disagreement and not a false alarm. A tolerance wide enough to absorb a wrong number is a registry defect.

    **The script is demonstrated to fail before it is trusted.** `analysis/verify_report_figures_selftest.py` perturbs one registered value in a scratch copy of `results/`, runs the checker against it, and asserts a non-zero exit and the perturbed entry named in the output. A check that has never failed is indistinguishable from a check that cannot fail, which is the defect class this study's own criterion work is about.

    **Why this exists, and why here.** Frozen analysis code and `analysis_provenance.json` establish that the numbers came out of the committed pipeline. They do not establish that the numbers printed in the report are the ones the pipeline produced, because nothing connects the prose to the CSVs. That gap is where the sibling study's last 2 defects lived: a headline figure computed from an ordering of runs rather than from the runs, and a denominator that covered 28 of 40 queries rather than all 40. Both survived an independent adversarial read of the full draft and both were caught by a 90-line recomputation script on its first execution. Reading catches claims that are wrong. It does not catch a correct-looking number produced by a wrong method, because there is nothing on the page to disagree with.

    **The difference from that study, and the reason the order matters.** There the verifier was written after the report and audited it. Here it exists before the report does, so the report is written against a check rather than checked afterward. The practical form of that is a gate in module 10: **no figure enters the report unless this script can recompute it.** A claim the verifier cannot reach is either rewritten until it can be, or stated as something other than a figure, or dropped.

## Done criteria

- `analysis_provenance.json` shows every frozen hash matching before execution (the lock, or amendment 1's `new_sha256` for a file it supersedes); the module aborts without producing results if any mismatch.
- Every arm in `run_log.json` that passed module 7's run-pass criterion (every expected session terminated, budget-limited counted as terminated; replaced status `completed` on 2026-10-01) appears in `detection_outcomes.csv` (seeded arms) or, for control arms, in `unlocalized_by_arm.csv` and the baseline size figures, since a control arm has no false positives by construction; no passing arm is excluded. Each arm's `budget_limited_share` is reported beside its detection figures as a covariate. So is its unlocalized finding count (`unlocalized_by_arm.csv`), with the control-versus-seeded difference stated, because those findings are excluded from false positives and a difference in them would otherwise be invisible.
- Rerunning `detect.py` and `clustered.py` with the same seed reproduces files 2 through 6 (3b included) byte-identically.
- `paired_contrasts.csv` exists, covers every (defect, pairing) the frozen design ran, and its rows join arms that share a run seed only (the paired path's named error never fired, or the firing is investigated and the halt below applies).
- The resampling survival output carries the archetype-keyed-cache interpretation constraint (the notes column or sibling notes file exists and states it), and no survival chart or table omits it.
- `export_table.csv` headers are exactly the fields of `export_schema.json`.
- `assertions_module9.json` shows REC-6 PASS.
- Every metric appearing in files 2 through 8 is present in `analysis/metrics_registry.json` with a validity class.
- All 4 chart files exist, each renders (opened and visually checked, noted in `analysis_provenance.json` as `charts_visually_verified: true`), and each traces to a named CSV.
- `analysis/verify_report_figures.py` exits 0 against `figure_registry.json`, and `analysis/verify_report_figures_selftest.py` exits 0, having demonstrated a non-zero exit on a perturbed value with the perturbed entry named. **Neither result is reported from an exit code alone**: the checker's per-entry output is read, and the self-test's captured failure output is read, per the standing rule that output is verified rather than execution.
- Every number and chart the module leaves available to module 10 has a `figure_registry.json` entry whose recomputation is independent of the value it checks. The registry's own entries are reviewed for the read-cell-X-to-check-cell-X shape, and the count reviewed is recorded.

## Permitted downstream changes

- Module 10 consumes every file in `results/` for the writeup and public release.
- Implementation of analysis the freeze already specifies (amendment 1 item 8): the per-session table `clustered.py --sessions` reads, the reach join that sets each arm's `reached`, the `aggregates` JSON `export_study_table.py` requires, and the resampling survival computation. Each is new code under `analysis/` added in this module, hashed into `results/analysis_provenance.json`, and may not change what counts as a hit; the frozen files stay as the lock and amendment 1 record them.
- Chart styling, labels, and layout may be revised freely; each revision re-renders from the same CSVs.
- Additional presentation-only derived tables (for example a per-defect summary for the writeup) may be added under `results/` provided they are recomputable from files 2 through 8 and add no new verdicts.

## Forbidden changes

- No edits to any frozen file. If the frozen code errors on real data, the error is recorded in `analysis_provenance.json` and the stop condition applies; the fix is designed, disclosed, and applied only if it provably cannot alter any verdict (for example a crash on an empty control-arm partition), with the before and after code diff stored in `results/`. A fix that could alter what counts as a hit ends the study attempt.
- No exclusion of arms, sessions, personas, or findings beyond exclusions the frozen stopping rule already defines.
- No second analysis pass with different parameters; 1 seed, 1 pass, reproducibility checks aside.
- No writes of any kind inside `<engine>`.
- Standing constraints for every study module: runs no test suite, makes no commits to the engine repo, writes no spec-change notes, and modifies no engine code. The definition of done in the engine repo's CLAUDE.md governs engine development and does not apply to study modules.

## Stop condition

Halt the sequence and return to design if any frozen hash mismatches, if the frozen code errors on real data in a way whose minimal fix could alter a verdict, or if `detection_outcomes.csv` shows the criterion was unevaluable for any completed arm (for example a defect whose locus never appears in any finding or coverage record, so the classifier can return no verdict at all for it). Record the halt reason in `analysis_provenance.json` before stopping.
