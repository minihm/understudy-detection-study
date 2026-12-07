# Module 1: Defect taxonomy and dose scale

## Context for a fresh session

The seeded detection study injects defects into a target web application at controlled dose, runs the simulation engine's standing intent library unchanged, and measures whether the engine's findings ledger detects each defect. Dose is defined as failure probability or scope, never as a subjective severity label. This module defines the defect classes, the dose scale, and the machine-readable record format that every later module (site selection, injection harness, detection criterion, freeze manifest) validates against.

Repos and paths:

- Engine repo (read-only): `<engine>`
- Study repo (all outputs go here): `.`
- Target application source: `<sidestreet-app>`, served locally at `http://localhost:3000`. It is the study author's own product, so defects can be injected by construction.

Facts the taxonomy must anchor to:

- The engine's findings ledger assigns each finding a `taxonomy_type` and an evidence locus; finding identity is a UUID over `(app_id, taxonomy_type, evidence_locus)` (engine code: `sim/analysis/findings.py::finding_id_for`). Candidate generators exist for at least: findability gap, abandonment taxonomy, rage click, funnel by segment, confusion topology, complete-unverified rate, acquisition attempted conversion, ab paired delta, time to completion.
- A natural positive control exists: an itinerary preset that did nothing was found in the wild and reproduced at 93 to 100 percent rage click across every persona segment. It calibrates the top of the dose scale (a dose 1.0 dead control is a defect class known to be detectable).
- A known open engine limitation: model output is sometimes invalid JSON (markdown fenced or prose prefixed), reproduced at 4 or 5 of 5 calls on one page. The taxonomy must not include defect classes whose only detection path runs through behavior this limitation masks, unless the class record discloses that dependency.

## Objective

Define a machine-readable defect taxonomy, a dose scale expressed as failure probability or scope, and a JSON schema for defect records, each defect class mapped to the ledger taxonomy_type values expected to fire when it is detected.

## Inputs

- `probes/intent_coverage.csv` and `intent_element_coverage.csv` (module 0 outputs), to keep classes grounded in interactions the standing intents actually perform.
- Read-only query against `<engine>/targets/travel-intel/warehouse.duckdb`: `SELECT DISTINCT taxonomy_type FROM findings_ledger` and `SELECT DISTINCT metric FROM metric_snapshots`, to enumerate the signal vocabulary the ledger can emit.
- Read-only inspection of `<engine>/sim/analysis/findings.py` to list every candidate generator and the evidence locus format each one writes.
- The target application source tree at `<sidestreet-app>`, read-only in this module, to confirm each class is implementable there.

## Outputs

All under `design/`:

1. `defect_taxonomy.json`: an array of defect classes. Each class record has `class_id`, `description`, `mechanism` (what the injected code change does, for example: click handler removed, navigation rerouted, server returns HTTP 500 with probability p, mutation silently dropped, response delayed by fixed ms), `dose_type` (`failure_probability` or `scope`), `expected_taxonomy_types` (nonempty array of ledger taxonomy_type values expected on detection), `detection_dependency_disclosures` (array, may be empty; must name the invalid-JSON limitation where relevant).
2. `dose_scale.json`: the dose levels used study-wide. For `failure_probability`, the ordered levels (for example 0.25, 0.5, 1.0; the exact levels are this module's decision and stay open to revision until the module 6 freeze). For `scope`, the enumerated scope levels with definitions. Includes an `anchor` field recording that dose 1.0 dead-control corresponds to the wild dead-preset positive control at 93 to 100 percent rage click.
3. `defect_record.schema.json`: JSON Schema for a single injectable defect: `defect_id`, `class_id`, `location` (object with `url_path`, `element` (eid or accessible name), `source_file` (path inside the target app repo), `source_anchor` (function or route name)), `dose` (object with `dose_type`, `value`), `seed_slot` (integer; probabilistic doses draw from a seeded RNG, seed supplied by the arm config, never wall clock), `expected_taxonomy_types`, `coverage_evidence` (per-pairing object with `pairing_id`, `n_personas`, `n_archetypes`, `n_visits` from the module 0 coverage-run files; filled in by module 2), `pairings` (nonempty array of pairing ids whose coverage of the site passes module 2's floor), `reachable_only_via` (optional string, present exactly when `pairings` has length 1; see module 2 for the constraint it carries).
4. `defect_record.example.json`: at least 2 example records that validate against the schema, one `failure_probability` class and one `scope` class.

## Done criteria

- All 4 outputs exist at the named paths.
- `defect_record.example.json` validates against `defect_record.schema.json` using a standard JSON Schema validator invoked as a one-off script (record the command in a comment field inside the example file).
- Every `expected_taxonomy_types` value in `defect_taxonomy.json` appears in the ledger signal vocabulary enumerated from the warehouse query or from the candidate generator list in `sim/analysis/findings.py`.
- Every class's `mechanism` names a concrete change implementable in the target app source tree (the record carries at least 1 plausible `source_file` example that exists in `<sidestreet-app>`).
- At least 4 defect classes are defined, and at least 1 is a dead-control class anchored to the positive control.

## Permitted downstream changes

- Module 2 fills `coverage_evidence` and selects concrete defect records.
- Module 3 implements the `mechanism` of each class as patches.
- Module 4 uses `expected_taxonomy_types` in the hit definition.
- The taxonomy, dose levels, and schema may all be revised by returning to this module at any point before the module 6 freeze; after that freeze they are fixed.

## Forbidden changes

- No writes of any kind inside `<engine>`.
- No modification of the target application in this module (design only; the harness in module 3 is the only component that ever patches the app).
- No dose definitions based on subjective severity labels.
- No defect class whose expected signal is absent from the ledger's actual vocabulary (that is a design gap, handled by the stop condition, never papered over by inventing a new engine metric).
- Standing constraints for every study module: runs no test suite, makes no commits to the engine repo, writes no spec-change notes, and modifies no engine code. The definition of done in the engine repo's CLAUDE.md governs engine development and does not apply to study modules.

## Stop condition

Halt the sequence and return to design if a defect class considered essential to the study (in particular any class needed to span the dose scale) has no plausible detection signal in the ledger's existing taxonomy_type vocabulary, or if the warehouse query shows the ledger vocabulary is empty or unreadable. Detection capability gaps are a study result only after the freeze; before the freeze they are design input.
