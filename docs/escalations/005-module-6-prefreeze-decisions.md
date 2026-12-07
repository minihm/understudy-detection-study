# Escalation 005: module 6's pre-freeze decisions, from condition 3, the reach measurement and the dry reads of 06, 07 and 08

**Status:** RULED 2026-10-04 (`docs/rulings/2026-10-04-escalation-005.md`). All of A accepted (budgets raised to 55.00 and 75.00, defect set not shrunk further); B accepted except the perturbed mix and resampled controls, which are ruled separately; C applied. Originally OPEN. Written 2026-10-04 in module 6's session `93000621`. No engine spend. Nothing under `freeze/` exists. No rehearsal has run.

**Why one note.** Gate condition 3, the `/saved` reach measurement and 3 cold dry reads (`docs/dry_reads/06.md`, `07.md`, `08.md`; 68 findings) all came back together. Most findings are values the freeze must fix but no spec names. Each is listed below with a proposal, so 1 ruling can settle them. Part A needs your judgment. Part B is proposed values for unstated frozen parameters. Part C is text and tooling fixes I'll apply unless you say otherwise.

## Part A: decisions

**A1. Drop `silent_save_drop_venue` (gate condition 3). Recommended.**
- The defect is triggered by Save on a venue page and observable only on `/saved`.
- In module 0's activation-default sessions, 8 of 75 Saved and **0 of 75** then visited `/saved` (`probes/site_reach_per_session.json`, `exposure`; `tools/measure_site_reach.py`).
- Its 15 reaching sessions at p1 0.40 would need a rate we have not observed once, so no affordable n powers it. This is the 0.25 case again: fewer defects at proper n.
- If kept, the only type that can score at `/saved` is `confusion_topology`. `rage_click` cannot score at a route-level site (A2). `complete_unverified_rate` and `funnel_segment_deviation` are corroboration only. Its reach would also need to become exposure (trigger then observe), because visiting `/saved` (64 of 75) counts sessions the defect never touched.

**A2. Remove `rage_click` from `server_error_saved_route`'s expected types.**
- For a route-level defect, `detect.classify` scores `rage_click` only through `evidence.url_patterns`. The engine's rage-click evidence (`sim/analysis/findings.py` 255-279) carries `eid`, `step_idx` and `target_name`, never `url_patterns`, so it is structurally a miss.
- Removing it changes no verdict. It stops the record claiming a signal that cannot score.

**A3. Score scope reach as arrival at the destination, not as acting on the nav entry there (a module 4 instrument change).**
- `reach.reached_site` treats `entry_removal_*` as element-sited. It scores a session as reached only if it clicked the 'Saved' link while already on `/saved`: 11 of 75 in activation-default and 6 of 25 in retention.
- For an entry-point removal, the quantity whose fall with k is the dose-response is **arrival** at the destination: `/saved` 64 of 75 and 23 of 25. Proposed: scope defects use the route-level branch.
- Total scope keeps `reach_zero_by_construction`.

**A4. Drop `entry_removal_plan_single`. Recommended.**
- Its only expected type, `funnel_segment_deviation`, is unlocalized, so it can never be a hit. Its outcome is the reach contrast.
- Arrival at `/itinerary` is **75 of 75** in activation-full-day-plan, and removing 1 of 4 entries leaves 3.
- Even assuming arrival falls in proportion to k/N (0.88 to 0.66), it needs n 57 (power 0.32 at n 15). The real fall is likely smaller.
- Dropping it also drops the activation-full-day-plan pairing and its control: 2 units.
- `entry_removal_saved_partial` (2 of 4) passes the same test: under A3, 0.853 to 0.43 needs n 19 in activation-default and 15 in retention-default.

**A5. n from the measured reach.** The governing clustered-rate function needs 15 *reaching* sessions at p1 0.40. Proposed rule: n per pairing = ceil(15 / reach) for the pairing's most demanding defect.
- activation-default: route-level reach 0.853 gives **18**. Partial's reach contrast (A3) needs 19, so **19**.
- retention-default: 0.92 gives **17**. Partial needs 15.
- Under `power_at_n` instead, n 15 already gives 0.83 to 0.86 expected power. The two functions differ by pooled versus unpooled variance. I propose the governing function's answer, **19 and 17**. n moves up, as spec 06 allows, and the budgets rise in the same commit (A8).

**A6. Shared control versus per-defect caps** (dry reads 06 #2, 07 #4).
- 1 control per pairing must match every defect's budget, but the series is locked at 80 and the others are at 82.
- Proposed: **move the series lock to 82.** Both levels stay identical, which is what the lock protects, and every defect on activation-default and retention-default then has 82, matching one control.
- The alternative is a second control per pairing (2 more units).

**A7. Declare shared sites for ID-5** (06 #1). ID-5 fails by construction: `_05`/`_10` share `/` and its element, and server error / silent save share `/saved` route-level. No field declares a shared site.
- Proposed: a `same_site_group` field on each record. Declare the series pair, and total/partial as already intended.
- If A1 is not taken, also declare server error with silent save. ID-5 then checks only undeclared collisions, which is its purpose.

**A8. Name the ceiling and set the budgets before the rehearsal** (06 #3). Proposed: the ceiling is the sum of the module 7 and 8 engine budgets, set at a pessimistic 0.25 dollars per session over the frozen session counts, committed before the first rehearsal session. The rehearsal halts if its per-arm extrapolation exceeds it.

  If A1 and A4 are taken, 5 defects remain (`_05`, `_10`, server error, total, partial), all on activation-default and retention-default:
  - **Module 7:** 6 units per pairing (5 seeded + 1 control), so 6 x 19 + 6 x 17 = **216 sessions**, **54.00** at 0.25.
  - **Module 8:** 5 defects x 3 arms at activation-default's n 19 = **285 sessions**, **71.25**.
  - Against the 25.00 and 35.00 in force, both budgets must rise. The alternative is fewer defects again.

**A9. REC-6 cannot be evaluated in module 8** (08 #12). It needs survival, which requires `detect.py`, which spec 08 bans and module 9 computes. Proposed: move REC-6 to module 9 under the same FAIL-if-unevaluable rule. That is a move, not a removal, like escalation 003's.

**A10. DIFF-5 crosses sites** (07 #6). If A4 is taken, the scope axis is total and partial at `/saved` in 2 pairings, and DIFF-5 becomes "reach falls from control to partial to total, per pairing". The k text updates to 2 and 4 of N 4.

## Part B: proposed values for frozen parameters no spec names

| parameter | proposal | source |
|---|---|---|
| alpha, power | 0.05 two-sided, 0.80 | escalation 004 |
| paired-mode inputs | rho 0, sd² = p1(1 − p1)/2 | escalation 004; control constant at 0 |
| `max_cost_usd` per session | 0.50, every arm | source configs; above the 0.135 to 0.25 per-session range |
| `max_wall_ms` | 1,200,000 every arm (ruled) | ruling 004 |
| run seed per pairing | 42 | module 0 and the pilot, so the personas match the reach evidence |
| build seed per seeded defect | 1000 + `seed_slot`, shared across that defect's pairings | `seed_slot` is unique per defect |
| DIFF-4 gate at a seed whose first draw passes | the gate reads the oracle's predicted sequence at the build seed and clicks until a predicted failure (Part C) | 07 #5 |
| multi-pairing rule | every pairing in a record's `pairings` runs, so `multi_pairing_defect_ids` = those with 2 | 06 #7, 07 #11, 08 #9 |
| module 8 pairing per defect | activation-default | the most covered pairing |
| resampling arms per defect | 2 reseeds (run seeds 4201, 4202) + 1 perturbed mix | spec 09's wording |
| resampling build seed | the defect's module 7 build seed | isolates population resampling from defect-draw resampling (08 #3) |
| perturbed mix | `archetype_ids` without `confident_power_user`, at the same n. The engine cannot weight a mix, and uncovered archetypes have no reach evidence (`impatient_mobile_user` is mobile). **Weakly held.** | 08 #10, #11 |
| resampled controls | none; the module 7 baseline serves, stated as a limitation. **Weakly held.** | 08 #13 |
| arm ids | `control`, `<defect_id>`, `<defect_id>__rs_reseed_1`, `__rs_reseed_2`, `__rs_mix` | 07 #16, 08 #15 |
| stopping rule | an arm halts if more than 10 percent of its sessions end `engine_error`, `setup_error` or `error`; spend halts at 1.5x; no sessions are added after any findings output is read | 07 #19 |
| frozen StateGraph | `probes/recrawl/stategraph-v5.duckdb`, recorded by path, sha256 and node/edge listing, kept untracked. The 48 against 49 edge discrepancy is resolved before freezing | 06 #8, 07 #1 |
| analysis code lock | new output `freeze/analysis_code.lock.json`: `analysis/*.py`, `analysis/*.json`, `harness/patches/*.patch`, including `normalize.py`, `reach.py`, `load_engine.py` and `baseline_protocol.json` | 06 #5, #6 |
| freeze commit contents | outputs 1 to 10, including `resampling_plan.json` and a `MANIFEST.json` draft | 06 #5, 08 #6 |
| baseline schema | detect.py's flat list plus `pairings_with_no_findings`; the committed file carries each payload's sha256, with full payloads untracked | 07 #9, #10 |
| `population.n` | set equal to `n` in every arm config | 07 #12, verified: at n 15 with `population.n` 25 the engine runs 9, 6 and 0 by archetype |

## Part C: fixes I'll apply unless told otherwise (no change to what counts as a hit)

- Spec 07: the arm-varying field list (add `population.n`, `decision_cache_path`, `unlatch_cache_guards`, `session_limits`), `--out runs/target_data_volume.jsonl`, "study warehouse" changed to per-(arm, pairing) warehouse, the gate command named, the warehouse sentence updated, the stale line reference.
- Spec 06: stale ids and figures (06 #17); the assertion and halt lists made consistent (06 #12); the stop-before-output-11 and condition-3 items written in.
- `tools/build_checks.py gate`: a seed-aware chip signature (07 #5).
- `tools/check_patches.py` and `inject.py`: read `freeze/defect_set.json` once it exists (07 #17).
- Untrack `analysis/__pycache__`, and track `rehearsal/DISCARD.log` (06 #20).
- `inference_budget.json`: re-derive the unit counts after the defect list settles.

## Spend so far (module 6)

- **Inference:** 4.62M weighted, about 5.95 dollars, 44 percent of the 10.4M budget. That is session `93000621` at 2.43M over 81 messages, plus 3 dry-read subagents at 2.18M.
- **Engine:** 0.00 dollars against 12.00.
