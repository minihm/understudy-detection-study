# Module 3: Injection harness

## Context for a fresh session

The seeded detection study injects defects into a target web application at controlled dose and measures whether the simulation engine detects them. This module builds the harness that applies and reverts those defects deterministically. The harness is also half of the study's second artifact: a reusable seeded-defect methodology (taxonomy, dose definitions, injection harness, analysis notebook) releasable so someone else can run it against their own agent system.

Repos and paths:

- Engine repo (read-only for the entire study): `<engine>`
- Study repo (all outputs go here): `.`
- Target application source: `<sidestreet-app>`, a git repository, served locally at `http://localhost:3000`. The study author owns this application; patching it is in scope by design. It is the only repository any study module ever modifies, and only through this harness.

Location decision, stated explicitly: the harness lives in the study repo at `harness/`. The engine repo has a CI-enforced target-agnostic rule that requires anything app-specific to live under the engine's `targets/<app>/` directory; that rule is a convention of the engine repo, enforced by the engine's own CI, and it governs engine code. The engine repo is fully read-only for this study, so nothing of the harness can go there, and because the harness lives outside the engine repo, the engine's target-agnostic rule does not govern it; it was never CI-enforced outside the engine repo to begin with. The harness still honors the rule's intent for reusability's sake: everything app-specific (the patches, the app path, the serve command) lives in config and patch files under `harness/patches/` and `harness/harness_config.json`, and the harness driver code itself contains nothing specific to travel-intel.

Determinism requirement carried over from the engine's design: probabilistic doses (failure probability p) must be implemented with a seeded RNG whose seed arrives from the arm configuration, never from wall clock or unseeded randomness, so 2 runs of the same arm with the same seed produce the same failure pattern.

## Objective

Build a config-driven harness that applies any defect record from the candidate defect set to the target application as a patch, verifies the patched app serves, and reverts to a byte-identical clean tree, with every apply and revert logged.

## Inputs

- `design/defect_set.candidate.json`, `design/defect_record.schema.json`, `design/control_arm.json` (modules 1 and 2).
- The target application git repository at `<sidestreet-app>` (the harness records its clean commit hash before any apply).
- The app's local serve procedure (whatever currently serves it at `http://localhost:3000`; discover it from the app repo's own docs, for example `PIPELINE_RUNBOOK.md` in the app root, and record it in `harness_config.json`).

## Outputs

All under `harness/`:

1. `harness_config.json`: app repo path, clean commit hash, serve command, health check URL, patch directory path.
2. `patches/<defect_id>.patch`: 1 unified-diff patch file per defect in the candidate set, implementing that defect's mechanism at its recorded location and dose. Probabilistic doses read their seed from an environment variable or config file named in the patch and documented in `harness_config.json` (`SIM_STUDY_DEFECT_SEED` unless a better fit emerges; record the final name).
3. `inject.py`: CLI with subcommands `apply --defect <id> [--seed <int>]`, `revert`, `verify`, `status`. `apply` refuses to run on a dirty app tree. `revert` restores the clean commit and `verify` confirms the tree is byte-identical to the recorded clean commit (git status clean plus `git rev-parse HEAD` equal to the recorded hash). `verify` after `apply` confirms the patch landed (the changed file differs) and the app answers its health check URL. `inject.py` operates only on the app repo named in `harness_config.json`; it must not shell out to, read from, or reference the engine repo at `<engine>` in any way. The engine repo status capture required by the done criteria is the module runner's job (see that criterion), so a correct `inject.py` contains no engine path and cannot trip this spec's own no-app-specific-mentions grep check.
4. `apply_log.jsonl`: append-only log, 1 line per harness operation with timestamp, operation, defect_id, seed, resulting app tree state.
5. `README.md`: usage, the location-decision paragraph from this spec's context restated for a cold reader of the released artifact, and the exact revert-verification procedure.

## Done criteria

- For every defect in `defect_set.candidate.json`: `inject.py apply --defect <id>` succeeds on a clean tree, `verify` passes, `revert` then `verify` passes, and a subsequent `git status --porcelain` in the app repo prints nothing. The full apply-verify-revert-verify cycle is executed once per defect and each cycle appears in `apply_log.jsonl`.
- For at least 1 probabilistic defect: 2 apply-and-exercise passes with the same seed produce the same failure pattern on a scripted request sequence, and a different seed produces a different pattern; the 3 observations are recorded in `apply_log.jsonl` entries. This is a determinism check on the harness itself, executed as ad hoc requests, and is separate from any engine test suite.
- **Revert is verified BEHAVIORALLY, not only by file comparison** (founder instruction, 2026-09-25). A byte-identical source tree is not evidence that the served application reverted, and on this target it provably is not: `next start` serves a prebuilt, gitignored `.next/`, so a source patch changes nothing served until a rebuild and a revert changes nothing served until another one. The harness therefore rebuilds after every apply and every revert, and the revert is confirmed by a CRAWL EQUIVALENCE CHECK: a Tier 1 crawl of the reverted, rebuilt app must produce the same node set and the same edge set as a crawl of the clean app taken before any defect was applied. Node and edge sets, not timestamps or `first_seen` values, which are wall-clock by design. This is checked once per defect, after that defect's revert, and recorded in `apply_log.jsonl`. Catching a non-reverting app here is the entire point: discovered at module 7 it would mean every arm after the first ran against a polluted build, and the contrast that the whole study rests on would be silently wrong.
- **The build mutates a tracked file, and this is handled explicitly rather than worked around.** `web/package.json`'s `prebuild` script rewrites `web/public/sw.js`, replacing the service-worker cache version with `Date.now()` on every build. That is wall-clock dependent, so no 2 builds can produce a byte-identical tree on their own. This is exactly the case spec 03's own stop condition names ("the app build process rewrites tracked files"), and it does NOT halt the sequence, because the churn is unrelated to any defect: it happens identically on a clean build. The harness restores `web/public/sw.js` from the clean commit after every build, so the tracked tree is byte-identical, and records in `harness_config.json` that the BUILT output is not byte-reproducible for this reason. The crawl-equivalence check above is what makes that safe: it is a behavioral guarantee where a byte guarantee is unavailable. Any OTHER tracked file that the build mutates is a halt, since that would be residue the harness does not understand.
- **`git status --porcelain` is compared, not required to be empty.** The app repo carries pre-existing untracked files (portfolio drafts, eval scratch, logs) that predate this study and are not the harness's to remove. The criterion is that the porcelain output is IDENTICAL before and after, and that it contains no tracked modifications (no ` M`, ` A`, ` D`, ` R` entries). Recorded as a reading of the spec rather than a silent relaxation: "prints nothing" was written before the app's real working tree was inspected.
- `inject.py apply` on an already-patched or dirty tree exits nonzero without changing the tree.
- The engine repo's git status is untouched: `git -C <engine> status --porcelain` output is identical before and after this module's work (capture both in `apply_log.jsonl`). This capture is performed by the module runner, meaning whoever executes this spec end to end, around the harness's invocation; it is study discipline, and deliberately a capability `inject.py` itself never has, per the `inject.py` output entry above.
- No file in `harness/` outside `patches/` and `harness_config.json` mentions travel-intel or any app-specific path (check by grep; this is the reusability property of the released artifact).

## Permitted downstream changes

- Modules 5, 7, and 8 invoke the harness to build arms; they may add new `apply_log.jsonl` entries.
- Patch files may be revised freely before the module 6 freeze when module 2's set is revised or an implementation detail needs adjusting; each revision updates the patch file in place and is noted in `apply_log.jsonl`.
- After the freeze, patches may change only in ways that keep the defect's behavioral location and dose exactly as frozen (for example, rebasing a patch after an unrelated app change); any such change is logged with a diff of the patch itself.

## Forbidden changes

- No writes of any kind inside `<engine>`.
- The harness never edits the engine's intent library, run configs, or any engine artifact.
- No defect implementation that changes behavior outside its declared location (a patch touching routes or elements beyond the record's `url_path` and `element` is invalid; fix the patch or send the site back to module 2).
- No unseeded randomness in any injected code path.
- No changes to defect doses or locations from inside this module; those belong to module 2 before the freeze and to nobody after it.
- Standing constraints for every study module: runs no test suite, makes no commits to the engine repo, writes no spec-change notes, and modifies no engine code. The definition of done in the engine repo's CLAUDE.md governs engine development and does not apply to study modules.

## Stop condition

Halt the sequence and return to design if any defect in the candidate set cannot be implemented as a patch confined to its declared location, if revert cannot be made byte-identical (for example, the app build process rewrites tracked files), or if the app cannot be served reliably from a patched tree. Each of these breaks an assumption the study design rests on and is resolved in design, never by loosening the harness's verification.
