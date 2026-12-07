# Cost accounting

*Written 2026-09-22, after module 0's real cost came in at 115 dollars against an engine-reported 40.49.*

Every cost figure in this study states both halves or says it cannot. There are two halves and only one of them was ever instrumented.

- **Engine spend.** Model calls the simulation engine makes during runs. Recorded per session, per run, per pairing. Accurate for what it covers, and it is a lower bound even there: it excludes ladder retries and cache-write tokens.
- **Inference spend.** Model calls made by the CLI sessions that design, execute, debug and review the study. Never instrumented until now. It was roughly 65 percent of module 0's total.

## Module 0, reconstructed

Window 2026-09-15 to 2026-09-18 UTC, from the study's first session through module 0's close at study commit `10ab52e`. Reconstructed from the CLI transcripts, main session plus all 5 subagents, with `tools/inference_cost.py`.

| half | spend | share |
|---|---|---|
| engine-reported | 40.49 | 35.2% |
| inference | 74.51 | 64.8% |
| **total** | **115.00** | |

### Where the inference spend went

| activity | weighted tokens | share | est. |
|---|---|---|---|
| main CLI session, routine execution | 49.39M | 85.3% | 63.57 |
| Fable design agent, specs 00-10 | 7.21M | 12.5% | 9.28 |
| gate review, spec-change 105 | 0.67M | 1.2% | 0.87 |
| cold-execution test of spec 00 | 0.35M | 0.6% | 0.45 |
| gate review, 105 seed and cache correctness | 0.19M | 0.3% | 0.24 |
| Fable design agent that died early | 0.06M | 0.1% | 0.08 |
| **total** | **57.88M** | | **74.51** |

**Routine execution dominated, and nothing else came close.** The three candidate explanations were all wrong. Design rewrites were 12.5 percent. Both gate reviews together were 1.5 percent, which is 1.11 dollars for the pass that caught a functional no-op fix and forced the structural resolution of spec-change 107. The dead agent cost 8 cents. None of the things that felt expensive were expensive.

### What actually drives the cost

| component | weighted tokens | share |
|---|---|---|
| cache write | 28.18M | 48.7% |
| cache read | 26.84M | 46.4% |
| output | 2.86M | 4.9% |
| input | negligible | 0.0% |

**Cache traffic is 95 percent of inference spend. Output is 5 percent.** Across 789 assistant messages the average message re-read **340,203 tokens** of cached context.

The consequence is that inference cost is very close to `turns x context size`, and almost unrelated to how much work a turn produces. A turn that writes 1 line and a turn that writes 400 lines cost nearly the same, because both pay to re-read the same context. Module 0 was expensive because it ran 528 main-session turns against a large and growing context, not because any individual thing in it was costly.

This also explains why the ratio was invisible. The engine's cost rises with sessions run. Inference cost rises with turns taken, which is driven by debugging, re-derivation and correction. Module 0 had a serializer failure that killed 25 sessions, an ICC that came back negative, a cost model that had to be rebuilt after a budget change, and 3 engine spec-changes. Every one of those is turns.

## Will modules 3 through 8 carry the same ratio

No, and not in the reassuring direction.

Engine spend for the arms projects at 37 to 68 dollars total across modules 7 and 8. Inference spend does not scale with that number at all. It scales with turns, and modules 3, 4 and 5 are build-and-debug modules, which is the exact profile that made module 0 expensive. Modules 7 and 8 are mostly waiting on the engine, so their inference cost should be low per unit of wall clock, provided nothing goes wrong.

The honest projection is that **inference will be a larger share of the remaining work than it was in module 0**, because the engine half of the remaining work is small and well understood while the build half is neither. That is a reason to bound inference explicitly rather than to assume it follows the engine number.

## The bound, and how it is enforced

**Measure.** `tools/inference_cost.py` reports weighted tokens for any window, where weighted tokens convert everything to input-token equivalents using the rate structure this project's own model configs already use: output 5x input, cache read 0.1x, 1-hour cache write 2x, 5-minute cache write 1.25x. Weighted tokens are measured and exact.

**Calibrate.** 1.287 dollars per weighted megatoken, derived by dividing module 0's known non-engine spend by its measured weighted tokens. This is a calibration against one known total, not a published price, and the tool labels it as such. Re-derive it whenever a real invoice total is available for a bounded window. The measured half stays visible when the calibrated half drifts.

**Budget per module, in weighted tokens rather than dollars**, so the number does not silently change meaning when the calibration is re-derived. Record the budget before the module starts, alongside the engine budget, and state both halves.

| module | engine budget | inference budget | basis |
|---|---|---|---|
| 3 harness | 0 | 15M | build-and-debug, no runs. Module 0's build-heavy days ran 8 to 14M per day. |
| 4 criterion and analysis code | 0 | 20M | the largest pure-build module, with a fixture suite and the baseline protocol. |
| 5 smoke pilot | ~2 | 12M | small n, but 2 probes and a real chance of a halt. |
| 6 freeze | 0 | 8M | assembly and hashing, little debugging. |
| 7 detection arms | 37 to 68 | 10M | mostly waiting on the engine. Rises sharply if an arm fails. |
| 8 resampling arms | included above | 6M | same configs, different seeds. |
| 9 and 10 analysis and write-up | 0 | 15M | chart and prose iteration. |

**THE TABLE ABOVE IS SUPERSEDED. It is kept because it is the evidence for the finding below.**

Those budgets were written and never wired. Modules 1 through 4 then consumed **41.97M weighted tokens against 35.0M budgeted**, a 20 percent overrun, and nothing halted, for two reasons that are both worse than the overrun. No code evaluated the condition, so it existed as prose and was indistinguishable from absent. And modules 1 and 2 had no budget line at all, so half the modules were not merely unchecked but unbudgeted.

Engine spend across those same 4 modules was **exactly 0.00 dollars**: no persona session was run in any of them. A cost control that looked only at the engine half would have reported a perfect score while 100 percent of real spend went unmeasured. That is the same omission that let module 0 land at 115 dollars against a 40.49 dollar report, in a form where the unmeasured half was not merely larger but the entire amount.

## Live budgets, and the check that enforces them

`tools/inference_budget.json` holds the budgets and the measured actuals. `tools/check_budget.py` evaluates them and **exits 1 on a halt**, verified firing. Run at every module boundary, both halves, without being asked:

```
python3 tools/check_budget.py --report
python3 tools/check_budget.py --module 5 --since <date> --engine-usd <measured>
```

The engine half must be passed explicitly. Omitting it prints that an unmeasured half is not a passing half, which is the whole lesson stated at the point of use.

**Budgets rescaled from the observed rate, not the original estimates.** Average cache read per message rose from 340,203 in module 0 to 444,283 across modules 1 through 4, a factor of 1.306, because the same work costs more as a session's context grows. Every remaining budget is the original scaled by that factor: module 5 15.7M, module 6 10.4M, module 7 13.1M, module 8 7.8M, modules 9 and 10 19.6M.

That factor describes work done INSIDE a long session, which makes session length the largest remaining cost lever in the study, ahead of anything in the specs. Module 5 runs in a fresh context to test exactly that, and its cost is reported separately so the two regimes can be compared.

## Spend to date, both halves

| | inference | engine | total |
|---|---|---|---|
| module 0 | 74.51 | 40.49 | 115.00 |
| modules 1 to 4 | 54.02 | 0.00 | 54.02 |
| **to date** | **128.51** | **40.49** | **169.00** |

**Inference is 76 percent of total spend**, and it was the half nothing was counting.

**Gate reviews are the cheapest thing in the study and have caught the most.** Recorded because the first reading of these numbers pointed the wrong way. Both frontier-gate reviews together cost **1.11 dollars against a 74.51 dollar total**, 1.5 percent. Between them they caught a spec-change 106 fix that was a functional no-op passing its own tests, and forced spec-change 107's structural resolution; a third gate on 109 then found 5 blocking issues including a timing dependence demonstrated over 12 runs and a determinism test that was structurally incapable of catching it. The instinct to economize on frontier-tier use was aimed at the 12.5 percent that design work cost while the actual driver was turns times context at 85 percent. **Batching is the lever; the gate is not.** Every CLAUDE.md-gated change continues to get an independent fresh-context review.

**Levers, derived from the composition rather than guessed.** Since cost is turns times context, the two things that reduce it are fewer turns and smaller context per turn. Batching independent tool calls into one turn helps. Re-reading a large spec on every turn is the single most expensive habit available, at 340K tokens of cache read per message. Spawning a subagent for a bounded question is cheap, and the numbers above make that case plainly: the gate reviews cost 1.11 dollars combined and one of them caught a fix that did nothing.

## Standing rule

Every cost figure states both halves or says which half it is. The engine's own reported number is never presented as a total. Where inference spend has not been measured for a window, that is stated rather than omitted, and the figure is labeled a lower bound.
