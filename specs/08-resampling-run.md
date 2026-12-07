# Module 8: Resampling run

> **Amended 2026-10-01, founder decision on `docs/escalations/003`: this module evaluates REC-6, moved from module 5, and runs precondition ID-7.** REC-6 reads the resampling arms, which exist only here. *(REC-6 moved again, to module 9, on 2026-10-04; removed from this spec by freeze amendment 1, below.)*

> **Amended 2026-10-09, freeze amendment 2 (`freeze/amendments/2026-10-09-amendment-2.json`), founder decision on cost, made before any module 8 data existed.** `entry_removal_saved_partial` runs NO resampling arms: `entry_removal_saved_partial__rs_reseed_1`, `__rs_reseed_2` and `__rs_mix` are removed from the arm list. Its only expected type is the unlocalized `funnel_segment_deviation`, so the frozen criterion fixes its verdict at miss by construction (dry read 09 #8), and survival, a hit that stays a hit in a resampled population, is undefined for it; its 3 arms would measure nothing survival uses. Its measured quantity, the scope reach contrast, comes from module 7 (DIFF-5). Every other arm, all 3 resampled controls and both jitter reseeds are unchanged. Module 8 is 15 units (3 controls + 12 seeded) and 285 sessions, not 18 and 342.

> **Amended 2026-10-06, freeze amendment 1 (`freeze/amendments/2026-10-06-amendment-1.json`), founder ruling `docs/rulings/2026-10-06-dry-reads-09-10.md` on the dry reads `docs/dry_reads/09.md` and `10.md`.** (1) Each resampling population runs its own control FIRST and seals it as that population's baseline before any of its seeded arms, the same gate module 7 uses (`freeze/resampling_plan.json` `resampled_controls`, `freeze/stopping_rule.json` `baseline_seal_gate`). (2) The sealing record for each population is committed publicly. (3) The rerun rule keeps the SAME seed and uses a FRESH storage directory. (4) Each entry records the engine commit, the target-assets check, ID-6(b)'s zero-step count and engine spend, and the `check_budget.py` gate is a done criterion. (5) REC-6 is removed from this spec: it is module 9's (`design/assertions.json`, moved 2026-10-04).

## Context for a fresh session

This module executes axis 2 of the seeded detection study, the study's novel contribution: a finding can be real or an artifact of how the personas were constructed, and the test is resampling the population. Two resampling families run against the same frozen defect set: first, the same archetype mix under different jitter seeds (personas are archetypes plus seeded procedural jitter, so a new seed redraws the jitter while holding the archetype composition fixed); second, a perturbed archetype mix. Findings that survive population resampling are population robust; the share that does not survive is the study's headline number for whether synthetic user findings mean anything. Survival itself is computed by module 9 from the frozen criterion; this module only executes runs and logs provenance, writing no interpretation anywhere.

The resampling plan (jitter seed list and the exact perturbed mix) was fixed at the freeze in `freeze/resampling_plan.json`, so population resampling cannot be tuned after any result is seen.

Repos and paths:

- Engine repo (read-only): `/Users/minihm/Downloads/simulapp`. Engine CLI from the engine repo root: `uv run sim run --config <abs path> --warehouse <abs path>`, then `uv run sim report --db <events.duckdb> --run-id <id> --warehouse <abs path> --state-graph-db <copy of the frozen StateGraph> --graph-version <frozen graph_version> --role guest`, exactly as module 7 (whose spec states why all 3 are required: omitting any one is a silent null on `findability_gap`). All write paths point into the study repo.
- Study repo: `/Users/minihm/Downloads/simulapp-detection-study`
- Target app: `/Users/minihm/Downloads/travel_intel/place_intel_recon` at `http://localhost:3000`, patched per arm via `/Users/minihm/Downloads/simulapp-detection-study/harness/inject.py`.
- Run config mechanics: the run config's `seed` drives population jitter; `population.archetype_ids` and `population.n` set the archetype mix (engine reference, read-only: `sim/persona/population.py` builds personas as `{archetype_id}_{variant_index:02d}` with per-persona seeds derived from the run seed).

## Objective

Execute the frozen resampling plan (jitter reseed arms and perturbed-mix arms) against the frozen defect set at the frozen n per arm, with the same harness cycle, logging, and no-peeking discipline as the detection run.

## Inputs

- `/Users/minihm/Downloads/simulapp-detection-study/freeze/resampling_plan.json`, `freeze/defect_set.json`, `freeze/n_per_arm.json`, `freeze/stopping_rule.json`, `freeze/MANIFEST.json` (module 6).
- `/Users/minihm/Downloads/simulapp-detection-study/harness/` (module 3).
- `/Users/minihm/Downloads/simulapp-detection-study/runs/run_log.json` (module 7), appended to; existing entries are never modified (the file is one JSON object, rewritten whole on each update).
- Pairings: module 8 runs EXACTLY ONE pairing per defect, the one named in
`freeze/pairing_plan.json`, regardless of how many pairings module 7 ran that defect
under. Axis 2 asks whether a finding survives a different persona population; that is
answered on one pairing, and repeating it across several tests population robustness
several times rather than testing more of it. This is also the cost multiplier: each
extra pairing would carry 3 resampling arms behind it.
- Arm run configs written by this module, 1 per (arm, pairing), at `/Users/minihm/Downloads/simulapp-detection-study/runs/<arm_id>/<pairing_id>/run.json`, over the same intent-and-mode pairings module 7 ran (an arm is never a single clone of `run.json`; the pairing mechanics, including the acquisition pass's no-`intent_library_path` rule, and the retention pairing's `persona_memory_db_path` redirect into `runs/<arm_id>/retention-default/`, are exactly module 7's; there is no ab-pair variant block, because ab-pair is not a forward-eligible pairing): for reseed arms, identical to the corresponding module 7 (arm, pairing) config except the `seed` value, taken from the frozen seed list, the storage paths, and the redirected memory db path; for perturbed-mix arms, identical to the corresponding module 7 (arm, pairing) config except the `population` block, replaced with the frozen perturbed mix, and the storage paths; the mix arm KEEPS run seed 42 (founder ruling 2026-10-05: 1 factor per resampling population, so the reseed arms vary only the seed and the mix arm varies only the archetypes; `freeze/resampling_plan.json`). `sessions_per_persona` is therefore the inherited frozen value 1 for every resampling (arm, pairing), same as every module 7 arm (module 6's recorded reasoning); resampling arms carry no replication either.

## Outputs

All under `/Users/minihm/Downloads/simulapp-detection-study/runs/`:

1. Appended `run_log.json` entries, same shape as module 7 (including module 7's amendment 1 fields `engine_commit`, `target_assets`, `n_sessions_zero_step`, `liveness_floor_passed`, `engine_cost_usd`, `events_db_path` and `warehouse_path`), plus fields `population_id` (`rs_reseed_1`, `rs_reseed_2` or `rs_mix`), `resample_family` (`jitter_reseed` or `perturbed_mix`) and `resample_index`. The log is ONE JSON OBJECT (module 7 output 1): it is rewritten as a whole on each update, and existing entries are never modified, except to append to their `reruns`.
2. `<arm_id>/<pairing_id>/storage/events.duckdb` per resampling (arm, pairing).
3. `<arm_id>/<pairing_id>/warehouse.duckdb`, 1 per resampling (arm, pairing), populated via `sim report`, for the reason module 7's output 3 gives: a shared warehouse overwrites per-run findings.
4. `engine_repo_status.txt` appended with porcelain captures before the first resampling arm and after the last.
5. Per population, the sealed control baseline `freeze/baseline.measured.<population>.json` (committed, structure and hashes only, in module 7's pinned shape) and its public sealing record `freeze/baseline_seal.<population>.json` (committed, with a top-level `baseline_sealed_sha256`, the UTC timestamp and the control run id), both written by `tools/seal_baseline.py`, plus the untracked `runs/control__<population>/baseline_evidence.json`, `run_log.json` `seals.<population>`, and an appended `freeze/MANIFEST.json` `baseline_seals` entry.

**Precondition ID-7, before the first `apply` (added 2026-10-01):** `python3 tools/check_patches.py` exits 0. A non-zero exit halts before any arm and returns to module 3.

**Per-population control and seal, before that population's seeded arms (freeze amendment 1, item 2).** For each resampling population in turn (`rs_reseed_1` run seed 4201, `rs_reseed_2` run seed 4202, `rs_mix` run seed 42 with the perturbed mix): run that population's control, `control__<population>`, at `activation-default`, n 19, on the verified unpatched tree, with the population's own config (its seed or its mix, exactly as its seeded arms will use); report it into its own warehouse; seal it with `.venv/bin/python -B tools/seal_baseline.py --population <population> --arm-id control__<population> --pair activation-default:runs/control__<population>/activation-default`; commit and push the baseline and the seal record; and only then configure and run that population's 5 seeded arms. The seal reads that control's findings, which is this module's one peeking exception, placed so no session of that population can be added afterwards and recording no verdict. The 4 populations all run `activation-default` and `detect.py` keys its baseline on `pairing_id`, so they cannot share 1 file: module 9 invokes `detect.py` once per population, with `--baseline freeze/baseline.measured.<population>.json --sealing-record freeze/baseline_seal.<population>.json`. Classifying a resampling arm against module 7's baseline would apply the wrong population's baseline silently.

Target data volume is recorded at the start and end of every resampling (arm, pairing) exactly as module 7 records it, never reset, and appended to the same `runs/target_data_volume.jsonl`.

Arm order: population by population, each population's control first and then its seal, then its seeded arms in the order the frozen plan lists. Harness cycle per seeded arm exactly module 7's: `verify` clean, `apply`, `verify`, run, `sim report`, `revert`, `verify`. Before each (arm, pairing) run, the engine-commit and target-assets checks of module 7 output 1 refuse the arm on a mismatch.

## Done criteria

- Every (arm, pairing) named in `freeze/resampling_plan.json` has a `run_log.json` entry that passes module 7's run-pass criterion (every expected session terminated, budget-limited terminations counted as terminated; founder ruling 2026-10-01), with `n_sessions_terminal` equal to the configured n for that (arm, pairing), and the budget-limited share recorded as module 7 records it.
- Reseed (arm, pairing) configs differ from the corresponding module 7 (arm, pairing) config only in `seed`, storage paths, and the redirected memory db path (checkable by diffing the JSON); perturbed-mix configs differ from the corresponding module 7 config only in `population` and storage paths, and keep its `seed` 42.
- The engine repo's persona memory stores are untouched: sha256 of the 3 `targets/travel-intel/persona_memory*.duckdb` files identical before and after this module.
- Harness verify passed before and after every arm; the target app ends byte-identical to its clean commit.
- Intent library sha256 values still match `freeze/MANIFEST.json` after the last arm.
- Engine repo porcelain output identical before and after.
- Frozen file hashes (per `freeze/analysis_code.lock.json`, or freeze amendment 1's `new_sha256` for a file it supersedes) all still match.
- ID-7's precondition passed before the first arm.
- Each of the 3 populations has its control's `run_log.json` entry, and its `freeze/baseline.measured.<population>.json` and `freeze/baseline_seal.<population>.json` are committed and pushed with commit timestamps earlier than the start of that population's first seeded arm.
- Every entry records `engine_commit` equal to the pinned engine commit, `target_assets.match` true, `liveness_floor_passed` true, and `engine_cost_usd`.
- The spend gate exits 0: `python3 tools/check_budget.py --module 8 --engine-usd <sum of engine_cost_usd> --project=-Users-minihm-Downloads-simulapp-detection-study --session <each module 8 session>`, with its output recorded.

## Permitted downstream changes

- Module 9 computes resampling survival from these arms plus module 7's arms using the frozen analysis code.
- Infrastructure rerun rule identical to module 7 (freeze amendment 1, item 4): rerun allowed for infrastructure failure only, before any findings output has been read, with the same config and the SAME seed, into a FRESH storage directory and warehouse; the first run's directory is recorded in `reruns` and excluded from analysis. A fresh seed breaks the population's shared run seed, so the paired contrast refuses the pairing with `ClusterKeyMismatch`; a reused storage path merges 2 runs into 1 store, so `load_engine.py` refuses the warehouse.

## Forbidden changes

- No change to any frozen item, including the resampling plan itself: no added or dropped seeds, no adjusted mix, no extra arms.
- No peeking at findings, detection outcomes, or module 7 results before all resampling arms complete, with exactly 1 exception per population: its control's seal (above), which records hashes only. `detect.py` is not invoked in this module.
- No intent library edits; no run config changes beyond the fields this spec names.
- No writes of any kind inside `/Users/minihm/Downloads/simulapp`.
- Standing constraints for every study module: runs no test suite, makes no commits to the engine repo, writes no spec-change notes, and modifies no engine code. The definition of done in the engine repo's CLAUDE.md governs engine development and does not apply to study modules.

## Stop condition

Halt the sequence and return to design if any condition in `freeze/stopping_rule.json` fires; as a floor, halt if more than 10 percent of sessions in any (arm, pairing) end aborted or a pairing's run cannot pass module 7's run-pass criterion after 1 infrastructure rerun, if any (arm, pairing) fails the liveness floor (ID-6(b)), if the engine commit or target-assets check mismatches before an arm, if harness verify fails mid-cycle, or if any frozen hash or intent library hash stops matching. Record the halt reason in `run_log.json` before stopping.
