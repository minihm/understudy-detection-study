<!-- Reproduced from the Understudy engine repository (private), docs/spec-changes/106-session-failure-diagnostics-and-navigation-tolerant-serialize.md, as of commit 9e47dcca836cba00a16e98751a9f5644fd0686a6 (2026-09-17T17:59:54-07:00). Product codenames are replaced by public names (Understudy, Sidestreet); the text is otherwise verbatim. -->

# Spec-change 106 — session-failure diagnostics, navigation-tolerant serialize, all-sessions-failed run check

**Status:** RESOLVED — approved by the founder, implemented 2026-09-17, and cleared through the frontier-review gate that 03-SPRINT-0-PLAN.md requires for any event-schema change ("frontier review before merge"). Doc text amended in the same commit.

**Gate verdict: APPROVE WITH CHANGES.** Both blocking changes applied before merge, and the first one found a real defect in the implementation rather than in the design:

1. **The schema change was a functional no-op.** `write_event` (`sim/store/writer.py:104-107`) runs every payload through `KIND_SCHEMAS` as `schema.model_validate(payload).model_dump()`, and pydantic's default `extra="ignore"` silently drops undeclared keys. The first cut supplied all 4 diagnostic fields at the write site in `sim/runner/session.py` and declared none of them on `SessionTerminalPayload`, so the store boundary stripped every one: the event log would have stayed exactly as diagnostic-free as before 106, while an end-to-end test passed because it asserted CLI output, exit code and run status and never read a payload back. Verified empirically before accepting. This is the same failure shape as spec-change 094's dx/dy write site — schema and capture tests green, write never wired — and it is a pointed one here, since 106 exists to fix a diagnostic blackout and was itself silently producing none. Fixed: the 4 fields are declared on `SessionTerminalPayload` with defaults, so the entire historical corpus stays valid on read.
2. **A persistence round-trip test.** `test_failure_diagnostics_survive_the_write_path` writes through a real `EventStore` and reads the payload back out of `events.duckdb`. Proven non-vacuous by temporarily removing the declarations, which makes it fail with `KeyError`.
3. (Recommended, taken) `max_length` on the two text fields at the schema boundary, mirroring the write-site bounds, because the boundary is the structural place to enforce a bound and one trusted write site is not.

**Replay hash verified safe from source, not from the review:** `compute_replay_hash` filters `if event.kind != "decision": continue` before anything else and then selects only 5 whitelisted content keys, so `session_terminal` payloads never enter the hash. HT-5 holds and every historical replay hash is unaffected. The gate also ruled that the fields are raw facts rather than logged interpretations (CLAUDE.md's event-sourcing rule), consistent with `setup_error`/`engine_error` already living in this payload, and that `RunSummary.status` gaining `"failed"` is additive and outside the gate's letter (it is a summary row, not an event) with no exhaustive match on status anywhere in the codebase.

The sidecar fallback (`session_failures.jsonl`) was therefore NOT needed and is not implemented; the founder's event-log placement stands as designed.

---

Original note follows, unchanged.

**Original status:** design candidate, awaiting founder review. DO NOT IMPLEMENT — no code in this note's scope may change until the founder approves the note. Written 2026-09-17. Discovered by the seeded detection study's module 0, which lives outside this repo and touches no engine code; the study's own execution is blocked until this lands.

## Why this exists

A coverage run against a real target produced 25 sessions, all of which terminated with `outcome="error"` at `step_count=0` for `$0.0000`. The run's recorded status was `partial`. Nothing anywhere said why, and nothing distinguished this from a run where 24 of 25 sessions succeeded.

The cause was found only by wrapping `sim.runner.session.run_session` at runtime, from outside the repo, to print the exception the orchestrator discards:

```
playwright._impl._errors.Error: Page.evaluate: Execution context was destroyed,
most likely because of a navigation
  sim/serializer/capture.py:106   capture_canvas_count
  sim/serializer/core.py:252      serialize
  sim/runner/session.py:756       run_session
```

Measured against the target (a Next.js app served from a production build), the page performs a burst of main-frame navigations on load and then settles completely:

- navigation times: 0.01s, 0.06s, 0.09s, 0.11s, then nothing for the remaining 25 seconds of observation
- with `service_workers="block"`: 2 navigations instead of 4, so the service worker accounts for half and a client-side route change accounts for the rest

The app is not reload-looping. It settles in 110ms. `serialize()` simply runs inside that window and has its execution context destroyed mid-`evaluate`.

**Three defects, and the first is the one that matters most.** The navigation race cost an afternoon; the diagnostic blackout is what made it cost an afternoon. A platform whose sessions can fail 25 out of 25 while reporting only `outcome="error"` and a status of `partial` cannot be debugged by the person running it, only by someone willing to monkey-patch its internals.

**Generality, because this is not a quirk of one target.** `serialize()` has no tolerance for navigation during capture. Any target that registers a service worker, redirects on load, or hydrates with a client-side route change will kill every session at step 0 and report nothing about why. That is target-agnostic engine behavior (CLAUDE.md's target-agnostic core rule cuts both ways: the defect is in the core, so the fix belongs there too). It plausibly never surfaced because historical runs used `next dev`; the study moved to a production build deliberately, to keep dev-mode React error overlays and HMR stalls out of its rage-click and abandonment signals, and the move exposed this immediately.

## Part 1 (primary): `orchestrator.py:493` stops swallowing

```python
except Exception:  # noqa: BLE001 -- a crashed session must not crash the run (S4)
    return SessionResult(outcome="error")
```

Crash isolation is correct and stays: S4's acceptance bar is "orchestrator crash-safe (session failure never kills run)", and one bad session must never take down 24 good ones. What is wrong is that isolation currently means erasure. The exception type, message, and traceback exist for one stack frame and are then dropped on the floor.

Design: the handler keeps returning rather than raising, and additionally records the failure where a run summary can surface it. The exception's type name, `str(e)`, and a bounded traceback string ride into the session's terminal event payload alongside the existing `outcome`/`step_count`/`persona_id` fields, and the run summary carries a per-run failure breakdown keyed by exception type with counts.

**Event-schema caution, flagged rather than assumed.** Event schemas are frontier-review-gated (CLAUDE.md). Adding fields to the `session_terminal` payload is a schema change and must go through that gate, not ride in on this note's approval. If the gate refuses, the fallback is a sidecar diagnostic written under the run's own `storage_path` (a `session_failures.jsonl` next to `events.duckdb`), which keeps the event schema untouched at the cost of the failure detail not being event-sourced. The founder should decide which; this note recommends the payload fields, because a failure that is not in the event log is a failure the replay cannot see, and HT-9's "measure, measure, measure, then re-derive" argues for the log.

Nothing here logs an interpretation as a fact: the exception type and message are raw facts about what happened, not a judgment about why.

## Part 2: `serialize()` tolerates navigation during capture

`serialize()` (`sim/serializer/core.py:246`) makes five sequential calls against a live page: `new_cdp_session`, `capture_ax_nodes`, `capture_canvas_count`, `capture_aria_hidden_focusable_count`, `capture_missing_alt_count`. Any of them can lose its execution context to a navigation. Only the first has any tolerance today; `capture_canvas_count` (`sim/serializer/capture.py:105-107`) is a bare `await page.evaluate(...)` with no handler, and it is where the observed failure landed.

Design: a bounded retry around the whole of `serialize()`, not around each capture call, since a navigation mid-serialize invalidates the partial result rather than just the one call that noticed. The retry catches the specific Playwright `Error` whose message indicates a destroyed execution context, re-reads the page, and re-serializes, up to a small fixed number of attempts (3 is the proposed default). Anything else propagates unchanged.

**Not a fixed delay, deliberately.** A `wait_for_timeout` before serializing is a guess about how long a target takes to settle: too short and a slow target still races, too long and every step of every session pays for it. Retry-on-the-actual-error is self-tuning, costs nothing on targets that do not navigate, and terminates.

**The retry count is recorded, not hidden.** Each session's serialize-retry total rides into the session's data, so a target that races persistently shows up as a number rather than as unexplained slowness. A target needing retries on most steps is a real fact about that target, and quietly absorbing it would be the same class of mistake as swallowing the exception.

`capture.py` already imports `PlaywrightError` (line 6) and already catches it in `capture_ax_nodes`'s inner loop (line 101), so this extends an existing pattern rather than introducing one.

## Part 3: a run-level check that fails loudly when every session dies at step 0

Today (`sim/runner/orchestrator.py:996`):

```python
status = "completed" if all(r.outcome in _expected_outcomes for r in session_results) else "partial"
```

One failed session out of 25 and 25 failed sessions out of 25 both produce `partial`. The distinction is the difference between a flaky session and a run that never ran.

Design: when every session in a run terminates with `step_count == 0`, that is not a partial run, it is a failed one. The run summary gets a distinct terminal status (proposed `failed`) plus the Part 1 failure breakdown, and `sim run` exits nonzero so a caller, a CI job, or a study module cannot mistake it for data. The threshold is deliberately the unambiguous case (all sessions, zero steps) rather than a tunable percentage, so the check never needs a judgment call about what fraction of failure is acceptable.

This is HT-8's territory: cost and tier accounting are first-class, and "every session produced nothing" is exactly the observability signal HT-8 exists to make impossible to miss.

## Collision-pair and degraded-path tests (CLAUDE.md convention, 2026-07-14)

Part 2 introduces a retry, which is a degraded path, and Part 3 introduces a status distinction, which is a new identity over run outcomes. Both are in scope for the convention.

1. **Degraded-path determinism (Part 2).** A fixture page that navigates once during serialize must produce the byte-identical PText that the same page produces when it does not navigate, and must do so stably across repeated runs. A retry that returns a different serialization than the un-raced path would silently make PText depend on timing, which is a determinism break (HT-5), not a fix.
2. **Retry exhaustion (Part 2).** A fixture page that navigates continuously must exhaust the bounded retry and surface the error through Part 1's diagnostics, not hang and not loop. Asserts termination and that the recorded retry count equals the bound.
3. **Status pair (Part 3).** Two runs that agree on session count and on `partial`-vs-not under today's rule but differ in whether every session had `step_count == 0`: the all-zero run must be `failed` and exit nonzero, the other must stay `partial` and exit zero. This is the pair the current single rule cannot distinguish, which is the whole point of the change.
4. **Diagnostic fidelity (Part 1).** A session failing with a constructed, identifiable exception must surface that exception's type and message in the recorded diagnostics, and the run must still complete its other sessions. Asserts that isolation still isolates while erasure stops.

## Doc text a resolution must amend (CLAUDE.md: a note is not resolved until the doc text changes in the same commit)

Named now so the resolution commit has a checklist; none is amended by this note:

- `00-CONSTITUTION.md` HT-8 (cost observability as first-class): extend to session-failure observability, since a run that spends `$0.00` because every session died is currently indistinguishable in the accounting from a cheap run that worked.
- `01-ARCHITECTURE.md` §2.3 (Orchestrator and Session Runner): the crash-isolation description gains the requirement that isolation preserves diagnostics.
- `02-COMPONENT-SPECS.md` S1 (serializer): navigation tolerance and the retry bound belong in the serializer's contract and its acceptance line, which today tests double-serialize stability on static fixture pages and therefore cannot see this class of failure at all. S4 (runner): the acceptance line "orchestrator crash-safe (session failure never kills run)" gains "and records why each failed session failed"; the run-status vocabulary gains `failed`.
- `03-SPRINT-0-PLAN.md` §CI measurement dashboard: the published per-run metrics gain a session-failure count, so a regression that starts killing sessions shows on the dashboard rather than in a status string nobody reads.

## Study finding, recorded because it is a finding and not only a fix

For the detection study's write-up (its spec 10), stated so it can be lifted:

A synthetic-user platform whose serializer cannot survive a navigation will produce zero-step error sessions against any target that registers a service worker, redirects on load, or hydrates with a client-side route change, and will report nothing about why. This was measured, not inferred: 25 of 25 sessions dead at step 0, `$0.0000` spent, run status `partial`, and the cause recoverable only by wrapping engine internals from outside the repo. It plausibly never surfaced because the historical corpus was produced against `next dev`, where the app registers no service worker and navigates less; the study moved to a production build deliberately, to keep dev-mode error overlays and HMR stalls out of its own rage-click and abandonment signals, and the first production run exposed it immediately.

Two consequences a reader of the study needs. First, the instrument's prior clean record against this target was partly a property of how the target was served, not only of the instrument. Second, and more uncomfortable: a zero-step error session is invisible to every downstream metric in this study's substrate — no rage clicks, no abandon decision, no completion, no confidence — so a target that races the serializer does not produce a detectable finding, it produces an empty arm. Detection studies on this platform must check for all-zero-step arms explicitly rather than reading an empty result as an absence of defects.
