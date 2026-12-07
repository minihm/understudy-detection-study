<!-- Reproduced from the Understudy engine repository (private), docs/spec-changes/108-recrawl-the-sidestreet-stategraph.md, as of commit b1123991e0f41627f66391f78f26a1eede66020c (2026-09-23T23:27:31-07:00). Product codenames are replaced by public names (Understudy, Sidestreet); the text is otherwise verbatim. The path above uses the public name too: engine-side paths predate the rename, and this one resolves to the engine file through the rename record in `freeze/MANIFEST.json` (`public_repo_renames`). -->

# Spec-change 108 — recrawl the sidestreet StateGraph

**Status:** EXECUTED 2026-09-23. **The hypothesis this note existed to test is REFUTED, and a different root cause was found and verified.** The recrawl on `b7bc7e8` produced the same 1-node graph: 1 state, 22 edges, every one a self-loop. Spec-change 106's navigation-tolerant `serialize` did not change the outcome, so the serializer defect did not cause the 2026-07-28 graph.

**The real cause is a navigation-commit race in the crawler**, found by reading the click-then-capture sequence and then verified empirically against the live production build rather than inferred: `sim/cartographer/crawler.py` reads `page.url` SYNCHRONOUSLY after `await locator.click()`, with no wait for the navigation to commit. On a client-side-routed application the transition is asynchronous, so the read returns the old URL, the destination pattern equals the source pattern, and the edge is recorded as a self-loop. The destination never enters the frontier, so it is never visited and never becomes a node.

Measured against the target at `24926fd`, at both 0 ms and 1500 ms hydration waits: `Plan` reads `/` and settles at `/itinerary`; `Import` reads `/` and settles at `/import`; `Trip` reads `/` and settles at `/session`. Three real destinations missed deterministically on every crawl. `Discover` is correctly a self-loop, since it is the home tab.

This is a larger finding than the one this note set out to test. **The cartographer cannot map any client-side-routed application**, which is the dominant way web apps are now built. A second target, `bytetrain_app`, also produced a 1-node graph, consistent with the same cause though not re-measured here.

The fix is engine spec-change 109, written as a design candidate and NOT implemented pending founder approval. This note's own outcome is recorded rather than revised: the recrawl was the correct move, it cost approximately nothing, and it converted a suspicion into a verified mechanism. Its null result is what located the real defect.

Original note follows unchanged.

---

**Original status:** approved by the founder 2026-09-22, option (a) of the 3 recorded in the detection study's module 2 halt. Written before implementation. This note is engine work; the study repo is a separate concern and its own specs are amended separately.

## Why this exists

`findability_gap` cannot fire against sidestreet, and the reason is not a threshold.

`sim/analysis/views/findability_gap.py::derive_findability_gap` emits 1 snapshot per state the cartographer knows, valued 1.0 when no persona in the run visited it and 0.0 when one did. Its input is `ctx.known_states`, built by `known_states_from_state_graph` from the StateGraph for a given `graph_version` and role.

The sidestreet StateGraph at `targets/sidestreet/stategraph.duckdb`, `graph_version` `sidestreet-v1`, contains:

- **1 node.** `url_pattern` `/`, role `guest`, `discovery` `crawl`, first seen 2026-07-28.
- **56 edges, every one of them a self-loop** from that node back to itself (`click:Discover`, `click:Saved`, `click:Plan`, `click:Import`, `click:Trip`, 11 `submit:` variants, and so on).

So `known_states` is the single-element set `{"/"}`, and `/` is visited by every persona in every run. Its gap value is therefore 0.0 always, the generator returns no candidate, and no `findability_gap` finding has ever entered the ledger. Measured: 4 metric snapshots and **0 ledger findings across 29 registered runs**.

The metric is not misconfigured and its threshold is not wrong. Its input has 1 row.

## Why this matters beyond one metric

`findability_gap` is the engine's signature measurement. Its own docstring calls it "the signature metric that exists only because the epistemic wall exists (00-CONSTITUTION.md HT-10)". It is the one thing the architecture's central constraint was built to enable: the cartographer knows the map, the personas do not, and the gap between them is the product. That measurement has been silently inert for the entire life of this target.

Nothing in the system surfaces that. A metric whose input is empty reports no gaps, which is indistinguishable from a target that has no gaps. `derive_findability_gap` returns `[]` when `ctx.known_states is None`, which is correct and documented, but a graph with 1 node is not `None`: it is a present, valid, useless input, and it produces a confident empty result. The same shape appears in the study's own history, where a serializer that produced 25 zero-step sessions recorded a run status of `partial`, the same status a run with 24 healthy sessions gets.

## Hypothesis, labeled as one

The crawl that produced this graph ran 2026-07-28 against a development server. Every edge is a self-loop, which means the crawler actuated 56 controls at `/` and never registered a navigation to a different state, even though personas demonstrably reach `/itinerary`, `/saved` and `/venues/<id>` on the same app.

`sim/cartographer/crawler.py:30` imports `serialize` from `sim/serializer/core.py`. That is the same function spec-change 106 found could not survive a target navigating underneath it, measured on this target at 25 of 25 sessions dead at step 0, and afterwards at 24 of 25 sessions requiring exactly 1 serialize retry. The crawler and the persona runner share that function, so the crawler shared the defect and already inherits the fix.

**This is a hypothesis and is not claimed as a finding.** It is testable, and this note is the test. If the recrawl on the fixed engine produces a multi-node graph, the hypothesis is supported and the 1-node graph is explained. If it still produces 1 node, the cause is something else and that is a stronger finding than the current one, because it would mean the cartographer cannot map this target for a reason the serializer fix does not touch.

## What changes

Nothing in engine code. This note authorizes an **execution**, and records its constraints, because the artifact it produces becomes an input to a frozen study item.

1. Recrawl sidestreet on engine commit `b7bc7e8` or later, using the existing `targets/sidestreet/crawl.json` unchanged, against the target app at the designated study commit `24926fd`, served from a **production build** (`next build` then `next start`, never `next dev`). The build mode is not incidental: the 2026-07-28 crawl ran against a dev server, dev-mode React error overlays are real clickable elements, and the study's own coverage run moved to a production build deliberately.
2. Write to a **new `graph_version`**, `sidestreet-v2`. The existing `sidestreet-v1` rows are not deleted, not edited and not overwritten. They are the record of what the instrument produced before the fix, and the study cites them as its before state exactly as it cites `9e47dcc` for the cache finding. Retroactively editing them would be the same error as editing a migration.
3. Record the resulting node count, edge count, distinct `url_pattern` set and the roles covered, alongside the engine commit, target commit and build mode, in the study's own provenance artifact.

## The StateGraph becomes a freeze-manifest input

This is the constraint that makes the recrawl gated rather than routine, and it is the reason this note exists at all instead of someone simply rerunning a crawl.

`findability_gap`'s evidence locus is the bare `url_pattern`, and it is 1 of only 2 candidate generators that put a location in the locus at all. In the detection study it is the sole localizing signal for the entire scope dose axis: an `entry_point_removal` defect at total scope makes its destination unreachable by navigation, the destination stops being visited, and `findability_gap` fires at that destination's `url_pattern`, which is a well-localized hit.

Therefore **which states the StateGraph contains decides what counts as a hit.** A graph that omits `/saved` cannot produce a hit for a defect sited at `/saved`, no matter how completely that defect works. That puts the graph inside the study's frozen set by function, whatever its file location, so:

- The study's module 6 freeze manifest records the StateGraph's `graph_version`, its sha256, and its node count and `url_pattern` set, as part of frozen item (c), the detection criterion.
- **The recrawl runs BEFORE the freeze, never after.** A graph produced or changed after the freeze would change what counts as a hit after the criterion was fixed, which is precisely the after-the-fact adjustment the freeze commit exists to prevent. If the graph changed post-freeze, every detection verdict computed against the old graph would be silently invalid.
- Any later recrawl is a new `graph_version` and a new freeze, not an amendment to this one.

## Determinism and provenance

The crawl is fully mechanical and makes no model calls (the CLI's own `--screenshot-dir` help text states "the crawl is already fully mechanical", zero LLM cost), so this carries engine execution cost of approximately zero and no tier accounting. It is not free in inference terms, and the study's own cost rule applies: both halves are stated or the figure says which half it is.

`crawl.json` is used unchanged, including its `egress_allowlist` of `localhost`, `127.0.0.1` and `api.mapbox.com`, so the outbound safety contract is unaffected.

## What a null result means

If the recrawl on the fixed engine still yields a 1-node graph, this note is not thereby wasted and the study does not stall. That outcome:

- Refutes the serializer hypothesis above, which is recorded as refuted rather than quietly dropped.
- Establishes something stronger about the instrument: the cartographer cannot map this target at all, and the engine's signature metric is unavailable against it for a reason more fundamental than a fixed bug.
- Moves the study to option (b), dropping the scope dose axis and running on failure probability alone, with the write-up stating why. That decision is already scoped and does not need to be rediscovered.

Either way the finding in the study's write-up stands unchanged, because it is about the silence rather than about the cause: a metric whose input is empty reports no gaps, and nothing distinguishes that from a target with no gaps.

## Doc text a resolution must amend

Per CLAUDE.md, a note is not resolved until the affected doc text changes in the same commit.

- `01-ARCHITECTURE.md` §2.2, the crawl and StateGraph section: that a crawl's output is only meaningful with its node count recorded, and that a graph with 1 node is a valid input producing a confident empty result rather than an error.
- `02-COMPONENT-SPECS.md`, the `findability_gap` acceptance text: that the metric's coverage is bounded by the StateGraph it joins against, and that an empty result is not evidence of no gaps.
- `00-CONSTITUTION.md` HT-10, if and only if the recrawl changes what the epistemic wall is understood to deliver in practice. Deferred until the result is known, rather than pre-written.
