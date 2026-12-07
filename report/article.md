# A pass on nothing: what two measurement studies found in their own instruments

*Draft, 2026-10-11. Study repo with specs, frozen pre-registration, analysis code and every figure's source. Measured against private systems at stated commits. Every number in this piece is recomputed from its source by `analysis/verify_report_figures.py`.*

---

## The shape

A measurement usually reports a pass, a zero, a normal status or a finding at a location, and usually the report is accurate. This piece is about the cases where the report says something the measurement did not establish and nothing in the system contradicts it: a health check that passes because the thing it checks never ran, a metric that reports no problems because its input was empty, or a detector that fires because nobody arrived and is read as having found something broken.

I ran two pre-registered studies of two systems I own: Sidestreet, a local discovery engine with layered retrieval, and Understudy, a platform that sends synthetic users through a web app and turns what they do into findings. Neither study set out to look for this, and both found it repeatedly, in the system under study and in the study's own apparatus.

**The count.** An instance counts only when a committed source records a measurement reporting something it did not establish, with nothing in the system contradicting it. Near misses, caught before they produced a wrong result, are named as near misses and not counted. Under that rule the synthetic-user study has 9 instances and the retrieval study has 5. Each is listed below with its source, and the ledger (`docs/instances_sourcing_2026-10-11.md`) lets a reader check every one.

The worked example below comes from the synthetic-user study. It was built specifically to tell real findings from artifacts, under a pre-registration, with sealed baselines and resampled populations, and the shape still got through.

## The worked example: a dead control and an empty room

The study asked whether synthetic-user findings can be trusted. It seeded 5 known defects into the Sidestreet web app at controlled doses, ran the platform's standing set of user intents unchanged, and checked what the platform found. Then it reran the hits under resampled persona populations.

**The element-level signal.** One defect was a chip on the home page that does nothing when clicked. The platform's rage-click signal fires when a persona clicks the same element repeatedly without the page changing, and it records which element. In the first run it caught 9 of 19 sessions; in every resampled population it caught 18 of 19. No rage click on that chip appeared in any arm where the chip worked. The signal resolves to the element it names, and it is the only signal in the study that held up this way.

**The page-level signals.** The other two localizing signals report a page, and both fired without their defect. The platform's "users cannot find this page" signal fired at the Saved page in an arm where every entry point to that page was intact, and 0 of 17 sessions arrived there. What it measures is that nobody arrived within the session's step budget, and it cannot tell that apart from a page whose entry points are gone. The platform's confusion signal fired at the same page in an arm with nothing wrong there. Under the frozen criterion both score as detections. Of 8 scoreable runs in the first population, 4 were hits, and 2 of them stand on the element-level signal. The other 2 rest on a page that personas did not reach.

**Interaction mode.** In the platform's retention mode, 10 of 17 sessions reached the same dead chip and none of them rage-clicked it. Those personas clicked it a median of 1 time and moved on. The same defect was detected in one interaction mode and invisible in the other, so a miss in retention mode means that no persona in that mode behaved in a way the signal can see, and it says nothing about the defect.

**The denominator.** The first run's 9 of 19 reads as a per-session rate. Each run keeps its own decision cache, keyed by persona archetype, so sessions within an archetype replay each other's decisions, and 19 sessions carry closer to 3 independent units. The shortfall against the resampled populations was mostly one archetype: 1 of 7 in the first run, 7 of 7 under a new seed. This is the clustering error the design was built to avoid, and it arrived through a cache rather than through the place the power analysis was looking.

By archetype, dead chip at full dose, activation mode (sessions with a rage click on the chip, of sessions in that archetype):

| archetype | module 7 | reseed 1 | reseed 2 | archetype mix |
|---|---|---|---|---|
| `confident_power_user` | 1 of 7 | 7 of 7 | 6 of 7 | not in population |
| `first_time_novice` | 3 of 6 | 6 of 6 | 6 of 6 | 5 of 6 |
| `low_tech_literacy_user` | 5 of 6 | 5 of 6 | 6 of 6 | 6 of 6 |
| `skeptical_evaluator` | not in population | not in population | not in population | 7 of 7 |

**The half-dead control.** At a dose of half the clicks failing, the rage-click rule's arithmetic predicted a per-session ceiling of 0.629. The observed rate was 0.05, 1 of 19 sessions. Personas did keep clicking, but they spaced their retries with other actions, and across 93 sessions 1 produced the 3 consecutive unchanged clicks the rule needs.

![Figure 1. Dead-chip detection by dose and interaction mode, against the predicted ceiling](figures/fig1_detection_vs_ceiling.svg)

![Figure 2. Resampling survival by defect](figures/fig2_survival_grid.svg)

The data behind every figure above was in the study's own run records, and nothing in the study's outputs flagged any of it.

## The evidence: the instances, with sources

| study | where | instance | found | source |
|---|---|---|---|---|
| Understudy (synthetic-user platform) | system under study | 25 dead sessions reported partial, the status a healthy run gets | during the study | `understudy-detection-study/docs/engine-notes/106-session-failure-diagnostics-and-navigation-tolerant-serialize.md` (reproduced from the private `understudy` repository, commit `9e47dcc`) |
| Understudy (synthetic-user platform) | system under study | findability_gap reported no gaps on a 1-node graph | during the study | `understudy-detection-study/docs/engine-notes/108-recrawl-the-sidestreet-stategraph.md` (reproduced from the private `understudy` repository, commit `b112399`) |
| Understudy (synthetic-user platform) | system under study | a crawl truncated by the wall budget printed a clean result | during the study | `understudy-detection-study/docs/engine-notes/109-crawler-navigation-commit-race.md` (reproduced from the private `understudy` repository, commit `591f985`) |
| Understudy (synthetic-user platform) | study apparatus | the done-criteria checker printed MODULE 4 COMPLETE over a missing refusal | during the study | `understudy-detection-study/docs/escalations/003-module-5-missing-patches-and-later-module-inputs.md` |
| Understudy (synthetic-user platform) | study apparatus | module 4 passed its done criteria while its code could not read the engine's output | during the study | `understudy-detection-study/docs/instances_sourcing_2026-10-11.md`, exhibit `understudy-detection-study/analysis/load_engine.py` |
| Understudy (synthetic-user platform) | study analysis | a signal firing on nobody-arrived read as detection | after the study passed its own checks | `understudy-detection-study/docs/instances_measurement_reports_otherwise.md` |
| Understudy (synthetic-user platform) | study analysis | a per-session denominator that is really per-archetype | after the study passed its own checks | `understudy-detection-study/docs/instances_measurement_reports_otherwise.md` |
| Understudy (synthetic-user platform) | study analysis | a frozen reach rule unapplied, with nothing reporting it | after the study passed its own checks | `understudy-detection-study/docs/instances_measurement_reports_otherwise.md` |
| Understudy (synthetic-user platform) | study analysis | a large share of the study's own API cost uncounted | during the study | `understudy-detection-study/docs/instances_measurement_reports_otherwise.md` |
| Sidestreet (retrieval engine) | system under study | the judge's failure path returned a passing quality score | during the study | `sidestreet-ablation-study/docs/FINDINGS.md` |
| Sidestreet (retrieval engine) | system under study | the harness pass rule treated an unscored query as a pass (latent) | during the study | `sidestreet-ablation-study/docs/FINDINGS.md` |
| Sidestreet (retrieval engine) | study apparatus | missing extract files skipped, so the variants came out identical | during the study | `sidestreet-ablation-study/docs/FINDINGS.md` |
| Sidestreet (retrieval engine) | study apparatus | the events fix dropped empty-id records | during the study | `sidestreet-ablation-study/docs/FREEZE_AMENDED.md` |
| Sidestreet (retrieval engine) | study apparatus | a secondary figure equalled the primary for all 8 arms | during the study | `sidestreet-ablation-study/docs/FINDINGS.md` |

2 engine defects blocked the synthetic-user study outright, the session serializer and the crawler race, and a third, a decision cache that latched, made it unaffordable. A fourth item often listed with them was a missing capability rather than a defect. Both blockers are also instances of the shape: a run of sessions that all died reported the same status as a healthy run, and a page-finding metric working from an empty map reported no problems for every run it ever scored.

In the retrieval study the clearest instance was the engine's judge: when its own call failed it returned a quality score of 3, and the pass rule was a score of 3 or above, so every failed judgment was counted as a pass.

## Found during, and found after

![Figure 3. When each instance was found, relative to its study's close](figures/fig3_found_during_after.svg)

**Instances appeared in both studies' own analysis code. The retrieval study caught its own while it was running; the synthetic-user study passed every check it had, and an outside audit then found 3 of its 4 analysis-layer instances.** The retrieval study's were a skipped file that made two variants come out identical, and a fix for that skip that silently dropped records of its own. The synthetic-user study's checks included a figure verifier that recomputed every number from source, and the audit, run cold and read-only, found the nobody-arrived signal, the per-archetype denominator, and a frozen rule that reach be reported separately from detection, which the analysis never applied. The fourth analysis-layer instance was cost, and it surfaced from billing.

The app under test answers each persona search with its own model calls, billed to the same account and recorded by nothing in the study. For the resampling module that came to about 36 dollars, 42% of that module's API cost, and it was noticed only because the account was reloaded more often than the reported spend could explain. A study of a measurement instrument did not notice a large share of its own cost, because nothing was instrumented to report it.

The ledger also records a counting error made while this piece was being prepared. The project's own state document listed 3 engine defects found by the study, a different set. In conversation that became 4 defects that each blocked the study outright, and nobody checked it against a source until the ledger traced each defect to its fix. The sourced number is 2, with a third that made the study unaffordable, and the error is recorded in the ledger.

## What the remedy looks like, applied

The study report's decision section, written by the author on 2026-10-11, applies the remedy to this platform. The causal piece proceeds to design, with its paid runs gated on 2 instrument conditions:

- **Trust is bounded by what the detector demonstrably sees.** Every session that produced a qualifying behavior was caught, 64 of 64, so the decision trusts element-level detections in activation mode at full dose and findings reproduced across reseeds.
- **Page-level signals are not trusted on their own.** They get an arrival precondition in finding evaluation, or are demoted to advisory permanently if that change is not small.
- **A miss in retention mode is a blind spot of the instrument,** and is never read as evidence that nothing is wrong.
- **Pre-computed detection ceilings need a behaviorally measured retry model** before they are used again.
- **The per-archetype cache coupling is resolved before the causal piece's arms are paid for,** fixed or bounded by extending that piece's planned A/A comparison.
- **Escalation 001 gets a halting assertion now,** so an unexplained crawl failure stops a run loudly, and its diagnosis waits until it next fires behind that guard.
- **The resampling axis is claimed as a validity filter.** It removed the half-dead chip's single-session hit, and its one apparent new catch dissolved under audit.

Each of these makes a measurement carry enough of its own context that an empty input cannot be read as a result.

## What this does not show

- **Two systems, one owner.** Both systems are mine, and both studies were designed and audited by the same person working with the same tools. The shape may be more common in systems built this way than in general.
- **Every verdict rests on one run** per arm and pairing. Run-to-run variance is unmeasured.
- **Synthetic personas only.** No human ground truth for the synthetic-user study.
- **The count is a floor.** It includes only instances someone wrote down with a source. The rule excludes anything that was never noticed, which is the category the shape predicts is largest.
