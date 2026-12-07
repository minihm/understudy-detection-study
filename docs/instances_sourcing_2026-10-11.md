# Sourcing ledger for the piece's instances

*2026-10-11. Two read-only passes over committed files and git history: this study (`understudy-detection-study`) plus the Understudy engine repository (`understudy`, private; the 3 notes the article cites are reproduced under `docs/engine-notes/`), and piece two (`sidestreet-ablation-study`). The piece counts only the SOURCED group. "Strict" means it actually happened, on empty, missing or degenerate input, reported as normal, with a committed source. The 4 analysis-layer instances found by this study's audit are in `docs/instances_measurement_reports_otherwise.md`.*

## Piece one: engine defects that blocked the study

| instance | status | source |
|---|---|---|
| Serializer killed 25 of 25 sessions, run status `partial` (spec-change 106) | SOURCED, blocking | engine `docs/spec-changes/106-*.md:19`; engine `9e47dcc` 2026-09-17 |
| Crawler navigation-commit race: StateGraph had 1 node, `findability_gap` could never fire (108, 109) | SOURCED, blocking | engine `108-*.md:3-7`, `109-*.md:21`; engine `b112399`, `591f985`; study `cf68b2a`, `a37f4f3` |
| Persona-level ICC not estimable (105) | PARTIAL: a missing capability, not a defect | engine `105-*.md:104-106`; engine `af2756f` |
| Latched L1 cache (107) | SOURCED as a defect, NOT a blocker (cost only) | engine `107-*.md:44-56`; `b7bc7e8` |
| 050, escalation 001 | NOT a sourced blocking defect (050 is a design constraint; 001 is open, cause unconfirmed) | |

"4 engine defects blocked the study" is **not supported**: 2 clean blockers, 1 partial. The committed state doc says 3 and names 105, 106, 107.

**Wording adopted (founder, 2026-10-11):** "2 engine defects blocked the study outright, and a third made it unaffordable": the session serializer (106), the crawler race (108 and 109), and the latched cache (107). Spec-change 105 was a missing capability rather than a defect.

**A counting error, recorded.** The "four blocking defects" claim was carried in the project's own state doc as a different three (`docs/PIECE_ONE_STATE.md:31`: 105, 106 and 107, written before 108 and 109 existed), and was rounded up to four in conversation without being checked against any source. It surfaced only when this ledger traced each defect to its spec-change note and fix commit. It is a counting error in a piece about counting errors, and it belongs in the record.

**Counting rule (founder, 2026-10-11):** an instance counts only when a committed source records a measurement reporting something other than what it said, with nothing in the system contradicting it. Strict instances only; near-misses are named as near-misses. Count: 9 in piece one (3 engine, 2 study-side, 4 analysis-layer), 5 in piece two (the judge, the latent harness pass rule, and 3 study-side).

## Piece one: a system reporting success on empty input, strict

| instance | side | source |
|---|---|---|
| 25 dead sessions reported `partial`, the status a healthy run gets | engine | engine `106-*.md:23, 81` |
| `findability_gap` reported no gaps for 29 runs on a 1-node graph | engine | engine `108-*.md:38`; study `cf68b2a` |
| Crawl truncated at 120 s printed a clean result | engine | engine `109-*.md:17`; `591f985` |
| `check_done_criteria.py` printed MODULE 4 COMPLETE over a missing baseline refusal | study | `docs/escalations/003-*.md:53`; fix `48107c6` |
| Module 4 passed its done criteria while its code could not read the engine's output | study | `analysis/load_engine.py:10-15`; escalation 003:107 |

Near misses, caught before they produced a wrong result (sourced, not counted as strict): the cache fix would have passed CI silently (engine `107-*.md:11`); `sim report` silent null without StateGraph arguments (escalation 003:94); `detect.py` loading a wrong-shaped baseline as empty (`docs/dry_reads/09.md:22`, amendment 1); `icc_oneway` returning 0.0 on 0/0 (escalation 003:151). Partial fits: `check_budget.py` passed on the wrong session's figures (`tools/check_budget.py:22-29`, escalation 002:39-48); budget checks never wired for modules 1 to 4 (`tools/check_budget.py:11-16`).

## Piece one: other instrument claims

| claim | status | source |
|---|---|---|
| A cache that latches has cost superlinear in session length | SOURCED, engine | engine `107-*.md:48-49`; `docs/PIECE_ONE_STATE.md:92, 100, 120` |
| Localization granularity varies by finding type and nothing reports which | SOURCED | `docs/rulings/2026-10-05-module-6-prefreeze-report.md:46`; `analysis/matching_table.json:58` |

## Piece two, strict instances

| instance | side | when found | source (piece two repo) |
|---|---|---|---|
| Judge failure path returned quality 3, a passing value (1a), and `int(... or 3)` rewrote a surfaced `None` to 3 (1b) | engine | during the study | `docs/FINDINGS.md:9-23`; `c1e7d51`, `066e5ab`, `2a7fafe`; `specs/judge-fix.patch.md` |
| `extracts/` skipped when absent, exclusion set loaded empty, variants identical (finding 11, row 3) | study analysis | during (2026-09-25) | `docs/FINDINGS.md:159, 162`; `1050969`; `docs/M8_PROVISIONAL.md:52` |
| Events instrument dropped empty-id records, written into the fix for the silent skip (FREEZE amendment 4) | study instrumentation | during (2026-09-27) | `docs/FREEZE.md:276-283`; `49c675c` |
| Secondary figure equalled primary for all 8 arms on an empty contribution (finding 17e) | study analysis | during (2026-09-28) | `docs/FINDINGS.md:279`; `480aaa6`, `977aa25` |

Weaker, sourced: finding 17b (`set(dict)` twice), 17c (`load()` capped at 5 runs), 11.4 (counterfactual), 1c (latent). Borderline, sourced: 3, 5 (A3), 14 (cost ceiling on the instrumented fraction, 7.8x), 21, 23, 28.

**Piece two's post-study audit (2026-10-05)** found only near-shape instances in analysis code: finding 23 (a 99 against 96 miscount) and finding 28 (12 of 40 queries silently dropped). Its strict analysis-code instances were found **during** the study, not after it.
