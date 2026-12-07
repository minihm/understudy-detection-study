# Escalation 001 — a crawl of the live target intermittently maps nothing, cause not established

**Status:** OPEN. Written 2026-09-27 during module 3. Recorded under CLAUDE.md's rule that a problem surviving two diagnostic attempts stops and gets written up rather than getting a third guess.

## What happened

Building the harness's behavioral revert check required a baseline crawl of the clean app. Two consecutive crawls returned a degenerate graph, then the same crawl returned the correct one with nothing relevant changed in between.

| run | result | notes |
|---|---|---|
| after `npm run build`, old server process still running | **1 node, 0 edges, 0 actions** | app served HTTP 200 |
| after killing and restarting `next start` | **1 node, 0 edges, 0 actions** | app served HTTP 200 |
| after several read-only diagnostic probes against the app | **5 nodes, 49 edges, 49 actions, 244 s** | byte-identical to the module 2 `travel-intel-v5` graph |

The third result matches `travel-intel-v5` exactly, so the instrument, the app and the config are all capable of producing the right answer. Two earlier runs did not, and no deliberate change separates them.

## What was ruled out, with evidence

- **The app is not broken.** A plain Playwright session against the failing state found 7 links, 19 buttons, 1 searchbox, the nav visible, and **zero console errors**.
- **The serializer is not blind.** `serialize()` against the same page returned 27 elements with the expected eids (`785f3d9f` Discover, `e0272bb3` Saved, `6bcc25b9` Plan), the same eids module 0 recorded.
- **Locator resolution works.** `locator_for_ref` resolved `count() == 1` for all 10 sampled candidates, and 27 elements carried the `data-sim-eid` stamp.
- **Not a stale server serving a replaced build.** Restarting the server did not fix it. The chunks referenced by the served HTML all returned 200 and existed on disk.
- **Not hydration timing.** Serializing at 0, 250, 500, 1000, 2000 and 3000 ms after `goto` returned 24, 26, 26, 26, 26, 26 candidates. Even with no wait there are 24.
- **Not cold-start.** Deliberately restarted the server and serialized the very first hit to a cold route: 24 candidates, identical to the warm second hit.
- **Not the destructive-action guard.** `guarded actions skipped: 0` in every failing run.

## Where the failure actually sits, as far as instrumentation got

Wrapping the crawler's own helpers during a failing run showed the candidate loop **did** execute: `locator_for_ref` was called 24 times, no deny-pattern hit fired, and `actions_taken` stayed 0. Execution therefore reached the `count()` check and no click followed, which leaves exactly two paths: `count()` raised and was swallowed by `except PlaywrightError: continue`, or it returned a value other than 1, for all 24 candidates.

A later run with `count()` and `click()` individually instrumented showed `count() == 1` and `click()` succeeding on the first 3 candidates. So the same code path succeeded and failed on the same app without an identified difference.

## Why this is not being papered over

The harness's whole purpose here is to prove that a reverted app is the same app. That proof is a crawl comparison. An instrument that intermittently maps nothing will, on a bad run, report a reverted app as changed (a false alarm the study can absorb) or a changed app as reverted (a false negative it cannot). The second is the failure that would corrupt every arm after the first, which is exactly what checking this at module 3 was meant to prevent.

## Mitigation now in place, which is containment rather than a fix

`tools/verify_revert_crawl.py` refuses to accept any crawl that is degenerate or truncated, on both the baseline and comparison sides, rather than comparing two possibly-degenerate graphs and reporting agreement. A degenerate crawl is now a loud failure that retries, not a silent input. This means the check cannot produce a false negative from this cause; it can still cost wall clock.

## What would establish the cause

Instrument `except PlaywrightError` in the candidate loop to record the exception rather than discard it, then run crawls until a degenerate one occurs. This is the same defect shape as engine spec-change 106 (an exception discarded, leaving a failure with no diagnostic) and the same shape as this study's standing claim that the system reports success on incomplete input: a crawl that clicks nothing reports `actions taken: 0` and exits 0. Note that the `continue` on a swallowed `count()` failure is pre-existing, not introduced by spec-change 109.

If confirmed it is an engine defect and belongs in a spec-change note, not here. Recorded in the study repo because the study found it and the study is what it currently blocks.

## Consequence for the freeze

Module 6 must not freeze a StateGraph without evidence it is non-degenerate: node count recorded, `unvisited_frontier` 0, and agreement between two independent crawls. That was already required for reproducibility; this escalation makes it required for correctness too.
