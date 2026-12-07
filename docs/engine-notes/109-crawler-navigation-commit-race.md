<!-- Reproduced from the Understudy engine repository (private), docs/spec-changes/109-crawler-navigation-commit-race.md, as of commit 591f985810994e85f1b2a054c7c61f13ee2790f9 (2026-09-25T14:58:39-07:00). Product codenames are replaced by public names (Understudy, Sidestreet); the text is otherwise verbatim. -->

# Spec-change 109 — the crawler reads the destination URL before navigation commits

**Status:** RESOLVED. Approved by the founder 2026-09-24, implemented 2026-09-25 with the doc text this note names amended in the same commit. **Design A was taken** (wait for the navigation to commit, then read), with the timeout as a disclosed constant: `NAVIGATION_COMMIT_TIMEOUT_MS = 750`, which is an order of magnitude above the measured worst-case settle of 75.2 ms on a real target. Designs B and C were not taken; C stays on the record as the fix that would remove the residual timeout entirely, and the gate's verdict below explains why A plus honest reporting was judged sufficient.

**Founder instructions carried into the implementation:** keep the `Saved` case as a required validation case rather than a caveat, because a timing-sensitive fix that passes the 3 known races and still records `Saved` as a self-loop would look like success; and take the loud-on-one-node requirement, as the more generalizable half of the note.

**Gate verdict: APPROVE WITH CHANGES.** 5 blocking findings. 3 were already resolved before the gate reported, because the implementation moved while it was reading; 2 were genuinely new and both changed the design.

1. **The graph is timing-dependent at the timeout boundary (blocking, and the finding that changed the design).** The gate crawled a route committing at ~750 ms twelve times: 10 runs mapped the destination, 2 lost it, recorded as an ordinary self-loop with no signal. A first attempt to resolve this flagged such edges individually as "unconfirmed". **That was wrong, and a debug run proved it:** the fixture's deliberately inert `Stay` control appeared in the flag list alongside the genuinely-too-slow one, because **a timeout cannot distinguish "does not navigate" from "has not navigated yet"** -- both time out identically. Per-edge flags therefore carry no information. Resolved instead by `StateGraphDelta.self_loops_unverified`, a COUNT that bounds how much of the map rests on a negative inference, with the field's own docstring stating plainly that it is not a defect list and that most non-navigating controls land in it. Reproducibility is established empirically, by crawling twice and comparing node and edge sets, which is now the admissible evidence in `02`'s S5 acceptance text and a precondition for freezing a graph.

2. **`url_before` was read after the click (blocking).** The gate demonstrated a wrong-destination flip on multi-change navigation (index to default child, hydration redirect, canonical rewrite): with the read after the click, `url_before` can already hold change 1, so the wait can only be satisfied by change 2, and the crawler records a URL the click never went to and enqueues it. Already resolved before the gate reported, by moving the read above `await locator.click()`, which also removed a full 750 ms burn on every synchronous navigation.

3. **A doc criterion nothing implemented (blocking).** The first amendment asserted that acceptance "requires the graph's node count to be recorded", and nothing recorded it. Resolved by making the delta self-describing (`len(nodes)`, `unvisited_frontier`, `self_loops_unverified`) and rewriting the doc to name what is actually assertable. The gate also found that neither new warning had a test while `02` stated both as acceptance; both now do, plus a test pinning the timeout constant to its measurement.

4. **The note still said DO NOT IMPLEMENT (blocking).** Resolved by this header.

5. **The added latency collided with a non-configurable 120 s wall budget, and truncation was silent (blocking).** Already resolved before the gate reported, and it had bitten for real: on the live target a 30-action crawl ran 135 s against the 120 s `CrawlBudget` default and stopped with 3 already-discovered destinations still on the frontier, saying nothing, so **the fix's own latency truncated the coverage the fix exists to produce.** `CrawlConfig.max_wall_ms` is now configurable (it was pinned to the default with no way to raise it) and `StateGraphDelta.unvisited_frontier` makes truncation loud. That mattered more than the latency: a wall-clock-truncated graph is machine-speed dependent, and this graph is a freeze-manifest input.

**Also taken from the gate, non-blocking:** the `except` narrowed from `PlaywrightError` to `PlaywrightTimeoutError`, since the broader class also covers a failed navigation and a closed or crashed page, and recording either as a true self-loop logs an interpretation as a fact; the claim that the crawler "could not map any client-side-routed application" corrected in `00`, `01`, the test docstrings and the study's write-up, because a SYNCHRONOUSLY-committing client-side route was always mapped correctly and the gate falsified the stronger claim using this change's own fixture; the `> 1 node` assertion replaced as the detector by the presence of the deferred route, since the old one passed pre-109 on a fixture that yielded 2 nodes; the degraded-path ceiling tightened from an unfailable ~8x margin; `_edge`'s src-keying extended so all 6 (source, control) pairs are asserted rather than only those out of the shell; a collision-pair assertion added for the 3 new fixture states, which share a `dom_hash` while differing in `state_id`; and `01-ARCHITECTURE.md`'s stale "state identity = normalized DOM structure hash" line corrected to `(role, url_pattern)`, which the new fixture made actively harmful since a reader implementing the old text would collapse the 3 SPA states into 1 node and reproduce the exact bug.

**Measured outcome on the real target.** sidestreet went from 1 node to 5 (`/`, `/import`, `/itinerary`, `/saved`, `/session`) with 16 real transitions where there had been 0, not truncated, in 234 s. `/saved` and `/itinerary` are now known states, which unblocks the detection study's scope dose axis. `/venues/<id>` remains unmapped, and that is a real limitation rather than a bug: reaching a venue needs a data-dependent search result, not a nav link.

**Known residue, deliberately not fixed.** A route slower than 750 ms is still invisible; `/spa/boundary` in the fixture exists to hold that case and assert it. Dangling edges are newly reachable (an SPA client-only route with no server route fails `_goto_verified`, leaving an edge pointing at a nodeless `state_id`); `sg_edges` has no foreign key and the only test pinning that invariant runs on the server-rendered fixture. Low impact, since `findability_gap` reads nodes only, and recorded here rather than left for a cold reader to rediscover.

Original note follows unchanged.

---

**Original status:** design candidate, awaiting founder review. **DO NOT IMPLEMENT** — no code in this note's scope may change until the founder approves it. This touches the cartographer's state identity and edge recording, so it needs the frontier-review gate before merge. Written 2026-09-23, from the null result of spec-change 108.

## What is wrong

`sim/cartographer/crawler.py` clicks a control and reads the resulting URL in the next statement:

```python
await locator.click()
...
dst_url = page.url
dst_pattern = pattern_fn(dst_url)
```

There is no wait for the navigation to commit. On a client-side-routed application the route transition is asynchronous, so `page.url` still holds the OLD url when it is read. `dst_pattern` therefore equals the source pattern, `state_id_for(role, dst_pattern)` returns the source's own `state_id`, and the edge is written as a **self-loop**. The destination is never enqueued on the frontier, so it is never visited, never serialized, and never becomes a node.

The crawl reports success. It records edges, counts actions, and terminates cleanly. It simply maps nothing.

## Measured, not inferred

Against sidestreet at commit `24926fd`, production build (`next start`, hot-reload endpoint 404), engine `b7bc7e8`. A Playwright probe clicked each nav control and compared the URL read immediately after `click()` against the URL after waiting for it to change.

| control | immediate read (what the crawler uses) | settled | races |
|---|---|---|---|
| `Plan` | `/` | `/itinerary` | yes, at both 0 ms and 1500 ms hydration |
| `Import` | `/` | `/import` | yes, at both |
| `Trip` | `/` | `/session` | yes, at both |
| `Discover` | `/` | `/` | no, correctly a self-loop (home tab) |
| `Saved` | `/saved` | `/saved` | no in the probe, yet the crawl still recorded `click:Saved` as a self-loop |

Three real destinations are missed **deterministically, on every crawl**. The `Saved` row is recorded as measured rather than explained: it resolves synchronously in the probe at a 1500 ms hydration wait and is not locatable at 0 ms, so the crawl's own timing differs from the probe's in a way this note does not claim to have pinned down. Any fix must be validated against `Saved` specifically, because it is the case that would let a timing-sensitive fix look like it worked.

The resulting graph, both in 2026-07-28's `sidestreet-v1` and in the 2026-09-23 recrawl `sidestreet-v2`, is 1 node with every edge a self-loop.

## Why the code looks correct

The `dst_url = page.url` line carries a long comment explaining that the URL must be captured **before** the session-integrity check, because that check navigates the page as part of its work, and that an earlier version which read `page.url` afterwards "mis-enqueued every legitimate destination under the wrong URL".

That reasoning is correct and the bug it fixed was real. Guarding against reading too LATE is what locked in reading too EARLY, and the comment makes the early read look deliberate to anyone reviewing it. This is worth recording for its own sake: the defect is not an oversight, it is the residue of a previous correct fix, and it was protected by that fix's own documentation.

## What it costs

`findability_gap` is the only metric that consumes the StateGraph, and its own docstring calls it "the signature metric that exists only because the epistemic wall exists (00-CONSTITUTION.md HT-10)". With a 1-node graph, `known_states` is `{"/"}`, `/` is visited in every run, its gap value is 0.0 always, and the generator emits no candidate. Measured: **4 metric snapshots and 0 ledger findings across 29 registered runs.**

The generalization is the part that matters beyond this target. **The cartographer cannot map any client-side-routed application.** React, Next.js, Vue and every other SPA framework navigate this way, which is the dominant way web apps are now built. `bytetrain_app` also produced a 1-node graph, consistent with the same cause, though it was not re-measured for this note.

The engine's central architectural claim is that the cartographer knows the map and the personas do not, and that the gap between them is the product. Against an SPA, the cartographer knows 1 state.

## Candidate designs

### A. Wait for the navigation to commit, then read

Replace the bare read with an explicit wait bounded by a short timeout, then read. Playwright's `wait_for_url` with a predicate that the URL changed, catching the timeout and falling back to the current URL, is the direct form. A timeout is not an error: `Discover` legitimately does not navigate, so "URL did not change" must remain a valid, recordable outcome meaning a true self-loop.

Smallest change, directly addresses the measured mechanism. The risk is the timeout constant, which becomes a disclosed threshold and must be justified rather than chosen quietly. It also adds that timeout to every non-navigating action, which on a page with many controls is real wall clock.

### B. Wait for a settled signal rather than a URL change

Wait for `networkidle` or a framework-agnostic readiness signal after the click, then read. More robust to apps that change URL late, and slower, and `networkidle` is unreliable on an app with background polling. This target streams background video, which is exactly the case where `networkidle` may never fire.

### C. Record the edge from the destination's own serialize rather than from `page.url`

The crawler already serializes the destination when it visits it. Deriving the edge's destination from the state actually reached, rather than from a URL read at click time, removes the race from the identity path entirely instead of narrowing the window. Largest change, touches frontier ordering and edge recording, and needs the gate.

**Recommendation for review, not a decision:** A, with the timeout as a disclosed constant and a required regression test on a client-side-routed fixture. C is the more correct fix and should be considered if the gate judges A's timeout to be load-bearing.

## Tests any design must ship

Per CLAUDE.md's collision-pair and degraded-path conventions.

1. **Navigation pair.** Two clicks on one fixture page, 1 that changes the route client-side and 1 that does not. Assert the first records an edge to a DIFFERENT `state_id` and the second records a true self-loop. Current code passes the second and fails the first, which is the whole bug, and a test that only asserts "an edge was recorded" would pass today.
2. **The `Saved` case.** A control whose URL updates synchronously must still be recorded correctly, so a fix cannot work only by slowing everything down.
3. **Multi-node outcome.** A crawl of a client-side-routed fixture yields more than 1 node. The current crawler yields exactly 1 against every SPA, so this is the end-to-end assertion that the graph is no longer degenerate.
4. **Degraded path.** An app whose click genuinely navigates nowhere still terminates, records self-loops, and does not stall for the full timeout on every action, since that is the cost regression design A risks.
5. **Determinism.** Two crawls of the same fixture at the same version produce identical node and edge sets. A fix that makes the graph timing-dependent would be worse than the bug, because a StateGraph is an input to `findability_gap` and, in the detection study, to what counts as a hit.

## A graph with 1 node should not be silent

Separate from the race, and arguably the more transferable half. `derive_findability_gap` returns `[]` when `known_states is None`, which is correct and documented. A graph with 1 node is not `None`: it is a present, valid, useless input that produces a confident empty result, indistinguishable from a target that genuinely has no findability gaps.

This is the third instance of one shape in this project's recent history. A serializer that killed 25 of 25 sessions recorded run status `partial`, the same status a run with 24 healthy sessions gets (spec-change 106). A cache-bypass fix that regressed nothing would have passed CI silently while poisoning every later trend baseline, because regression detectors fire only on regressions (spec-change 107). And now a metric whose input has 1 row reports no gaps.

Whatever design is chosen, a crawl that discovers exactly 1 state should be loud: at minimum a warning at crawl time naming the node count, and a recorded `node_count` that consumers can assert on. A study or report that depends on the graph should be able to refuse rather than silently measure nothing.

## Doc text a resolution must amend

- `01-ARCHITECTURE.md` §2.2: the crawl's edge-recording contract, specifically that a destination identity is only valid once navigation has committed, and that a 1-node result is a reportable condition rather than a normal outcome.
- `02-COMPONENT-SPECS.md`, cartographer S5 and S8: the Tier 1 BFS acceptance criteria, which currently can be satisfied by a crawl that records only self-loops.
- `02-COMPONENT-SPECS.md`, the `findability_gap` acceptance text: that the metric's coverage is bounded by the StateGraph it joins against, and that an empty result is not evidence of no gaps.
- `00-CONSTITUTION.md` HT-10, if the gate judges that what the epistemic wall delivers in practice needs restating once the cartographer can map an SPA.

## For the detection study

The study's scope dose axis is blocked on this, and the study is NOT unblocked by this note alone, since the note is not approved and not implemented. Recorded so the dependency is explicit: `entry_point_removal` at total scope is detectable only through `findability_gap`, that metric is only as good as the graph, and the graph is currently 1 node against this target. If 109 is approved and implemented, the recrawl is rerun under 108's constraints, the resulting graph is recorded in the module 6 freeze manifest because it decides what counts as a hit, and the scope axis proceeds as designed. If 109 is declined, the study takes option (b) and drops the scope axis, stating why.
