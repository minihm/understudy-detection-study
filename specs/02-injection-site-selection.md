# Module 2: Injection site selection

## Context for a fresh session

The seeded detection study injects defects into the target application and measures whether the simulation engine's findings ledger detects them. The study's blindness requirement: defects must be injected into paths the standing intent library already covers. Authoring intents around the injection sites is steering and silently invalidates the run. The coverage artifact produced by module 0 is therefore the only admissible source of candidate sites, and it must exist before any site is chosen. That artifact comes from a dedicated coverage run of the standing intent library against the designated current build (module 0, probe 3), executed as 6 passes reproducing the historical intent-and-mode pairings (pairing ids: `acquisition`, `activation-default`, `retention-default`, `activation-full-day-plan`, `activation-search-stress`, `ab-pair`; the pass table lives in spec 00). Of those 6, only 5 are FORWARD-ELIGIBLE: `ab-pair` was dropped from the forward design on 2026-09-19, after module 0 closed, because it runs both variants per persona and doubles the cost of every arm unit it appears in. Its coverage rows stay in the module 0 artifacts as the record of a pass that really ran, and they are not admissible here. A site qualifies on the reach of a forward-eligible pairing or it does not qualify at all. It is a property of the library against the build the study will actually run on, and historical runs against older builds play no part in it. Coverage is attributed per pairing, because mode determines which paths a session exercises: a site is reachable under the pairing(s) that reached it, and under no other, so every selected site carries its pairing identity forward into the frozen design. The engine's epistemic wall (persona and session code cannot import the site-mapping component or read its artifacts, enforced by import linter in engine CI) means injection into the target app is structurally invisible to the personas; this module's job is to keep it also invisible to the intent authoring side by never touching the intent library.

Repos and paths:

- Engine repo (read-only): `<engine>`
- Study repo (all outputs go here): `.`
- Target application source (read-only in this module): `<sidestreet-app>`
- Standing intent library (read-only, never edited by any study module): the 4 files `intents.json`, `intents-full-day-plan.json`, `intents-ab-pair.json`, `intents-search-stress-test.json` under `<engine>/targets/travel-intel/`.

## Objective

Select the candidate defect set (concrete defects with class, location, and dose) strictly from sites the module 0 coverage map shows the unchanged standing intent library already exercises, and record the selection evidence so a reader can verify blindness.

## Inputs

- `probes/intent_coverage.csv` and `probes/intent_element_coverage.csv` (module 0's coverage run outputs; columns include `n_personas` and `n_archetypes` per url_path and per element, from 1 coverage run per standing intent file).
- `probes/coverage_run_provenance.json` (module 0), for the target app commit hash the coverage describes.
- `design/defect_taxonomy.json`, `design/dose_scale.json`, `design/defect_record.schema.json` (module 1).
- The target application source tree, read-only, to locate the `source_file` and `source_anchor` for each candidate site.

## Outputs

All under `design/`:

1. `defect_set.candidate.json`: an array of defect records, each validating against `defect_record.schema.json`, each with `coverage_evidence` filled from the probe files (the exact `n_personas`, `n_archetypes`, and `n_visits` numbers for that site's url_path and element, per pairing, from the module 0 coverage run) and a `pairings` array listing every pairing_id whose coverage of the site passes the floor. A site whose `pairings` array has length 1 additionally carries `reachable_only_via: <pairing_id>`; a defect at such a site is detectable only when that pairing runs, so modules 6 and 7 must include that pairing in every arm exercising the defect, and the record says so explicitly. Module 0 measured 2 concrete cases of this, and both are real rather than hypothetical: `/itinerary` is reached at the floor only by `activation-full-day-plan`, and the `/venues/<id>` route only by `activation-default`, so a defect at either carries `reachable_only_via` that pairing. `/prototype/v11` was the third such case and is NO LONGER SELECTABLE: it was entered only by the ab-pair pairing's variant b, and ab-pair was dropped from the forward design on 2026-09-19, which removed the site with it. No defect may be sited under `/prototype/`. A record naming a non-eligible pairing in `pairings` or `reachable_only_via` is a spec violation, not a judgment call. The word candidate is in the filename deliberately: nothing is frozen here. The set becomes frozen only inside the module 6 freeze manifest.
2. `site_selection_log.csv`: 1 row per (site, pairing) considered, columns `url_path`, `element`, `pairing_id`, `n_personas`, `n_archetypes`, `n_visits`, `median_step_depth` and `p90_step_depth` (the step index at which personas in that pairing's coverage run first reached the site, median and 90th percentile),  `candidate_class_ids`, `decision` (`selected` or `rejected`), `reason`. Rejected rows stay in the file; the log exists so the selection is auditable, including what was passed over.
3. `control_arm.json`: the definition of the unseeded control build (target app at a recorded git commit hash, zero defects applied), used for the false positive rate.

## Done criteria

- Every record in `defect_set.candidate.json` validates against `design/defect_record.schema.json`.
- The floor is evaluated on the BASE intent, never the slot-resolved `intent_cache_key`. Reachability is a property of the site and the mode, not of which slot value a persona happened to draw. Measured in module 0: keying on the resolved id split one path into 8 rows of 3 to 12 personas because 8 search terms resolved, which reads as thin coverage while actually measuring slot diversity; regrouped on the base intent the same site shows 25 personas across 3 archetypes with 10 slot variants. Slot diversity is retained per site as `n_slot_variants`, because how many distinct slot fills reached a site is real information about how robustly it is reached, but it is an attribute, not a divisor.
- Every selected site satisfies the coverage floor within at least 1 single FORWARD-ELIGIBLE pairing (the 5 named in this spec's objective; ab-pair rows are present in the coverage artifacts and are skipped here): its `url_path` appears in `intent_coverage.csv` with `n_personas >= 5` and `n_archetypes >= 2` inside 1 pairing's rows, and where the defect targets a specific element, that element appears in `intent_element_coverage.csv` for the same url_path and pairing with `n_personas >= 3`. Counts are never summed across pairings to clear the floor: the study's arms run pairings, and a defect's detectability rests on the reach of whichever single pairing actually gets there, so pooled cross-pairing counts would overstate the reach of every individual arm. Rationale for the floor's shape: the coverage artifact comes from 1 pass per pairing against the designated build, so cross-run replication does not exist to floor on; replication across independent persona jitter draws within a pass stands in for it, and the 2-archetype minimum keeps a site from qualifying on the behavior of a single archetype's style. Every pairing that clears the floor for the site goes into the record's `pairings` array. Each selected site also records its step depth (median and p90) per pairing, carried into the defect record's `coverage_evidence`. This exists for module 6, which must set the arms' `max_wall_ms` and `max_steps` against something real: a defect sited at a p90 step depth of 40 in an arm whose sessions stop at step 26 is undetectable for reasons that have nothing to do with detection ability, and the resulting miss would silently depress the true positive rate rather than showing up as an infrastructure problem. Sites below the floor are only usable if the floor itself is revised in this file first, with the revision and its reason added to a `floor_revisions` field inside `control_arm.json` before any such site is selected.
- `control_arm.json`'s recorded target app commit hash equals the commit hash in `probes/coverage_run_provenance.json`. If the app has moved past that commit, the module 0 coverage run is re-executed first; selecting sites against stale coverage recreates the exact staleness problem the coverage-run design exists to remove.
- Site depth is a selection input. Where two candidate sites are otherwise comparable on coverage, prefer the SHALLOWER one: a site's p90 step depth sets its arm's step cap (module 6), and a shallow site costs roughly a third of a deep one to test. Subordinate to coverage quality, never a reason to select a site that serves the study worse.
- Where two candidate sites are otherwise comparable, prefer the one on an otherwise-complete path. The target is a mid-development build with unrelated half-built areas, and the session clip (spec 09) is only usable if the frames show a path whose only defect is the seeded one. A mild preference, subordinate to the study's needs, existing so the clip has usable footage rather than shaping what gets measured.
- Each defect record's `source_file` exists in the target app tree and its `source_anchor` is findable in that file by plain text search.
- Each dose level in `design/dose_scale.json` is used by at least 1 selected defect, and at least 2 distinct defect classes appear in the set.
- Every selected (site, pairing) row in `site_selection_log.csv` maps to a record in `defect_set.candidate.json` whose `pairings` array contains that pairing_id, and every record's `pairings` array is exactly the set of its selected log rows.
- No intent library file changed: record the sha256 of all 4 intent files in `control_arm.json` under `intent_library_sha256`, computed at selection time.

## Permitted downstream changes

- Module 3 implements each candidate defect as a patch; it may adjust `source_file` and `source_anchor` details when the code's actual structure requires it, provided the behavioral location (url_path, element) is unchanged and the adjustment is logged.
- Module 5 (smoke pilot) may use 1 defect from this set, or a dedicated blatant defect at a covered site, for its end-to-end check.
- Module 6 promotes this candidate set (possibly minus defects that failed harness implementation in module 3) into the frozen defect set.
- The set may be revised freely by re-entering this module any time before the module 6 freeze.

## Forbidden changes

- No writes of any kind inside `<engine>`; in particular no authoring, editing, or reordering of intent library files, and no new intents anywhere. A site with insufficient coverage is rejected, never rescued by adding an intent that would reach it.
- No modification of the target application in this module.
- No site selection based on where detection seems likely to succeed; selection criteria are coverage floor, class fit, and dose-scale spanning, all recorded in the log.
- Standing constraints for every study module: runs no test suite, makes no commits to the engine repo, writes no spec-change notes, and modifies no engine code. The definition of done in the engine repo's CLAUDE.md governs engine development and does not apply to study modules.

## Stop condition

Halt the sequence and return to design if fewer than 6 sites pass the coverage floor across at least 2 distinct url_paths, or if the coverage map is so concentrated that the dose arms cannot be assigned to sites without reusing 1 page for more than half the defect set. Either condition means the standing intent library's reach cannot support the designed study and the design (dose arms, defect count, or target choice) must be reconsidered, never the intent library.
