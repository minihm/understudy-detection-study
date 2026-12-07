# Can synthetic user findings be trusted? A seeded detection study

## The question and the decision it informs

The simulation platform runs synthetic personas against a web app and turns what they do into findings: rage clicks, confusion, pages nobody can find. Every other claim about the platform rests on whether those findings mean anything. This study asks that directly. We seeded known defects into a real app at controlled doses, ran the platform's standing intent library unchanged, and counted what it found (axis 1). Then we resampled the persona population and checked whether the findings held (axis 2).

The decision it informs is whether the platform's findings can be acted on for the author's own products, and for which kinds of defect and at what session counts.

## Pre-registration

Everything that decides a verdict was frozen and committed before any study arm ran: the defect set with its doses and locations, the pairing plan, the detection criterion, n per arm, the analysis code (by sha256), the stopping rule and the resampling plan. The tables, survival computation and power curve were written afterwards in `analysis/build_m9.py` (sha256 `6bb38d35c553`), which calls the frozen code for every statistic and computes no verdict.

| | |
|---|---|
| Freeze commit | `0cc392433bb471d577b6feaa5fa79d0200091eaa` |
| Freeze timestamp (UTC) | `2026-10-06T02:40:44+00:00` |
| Pushed to a private remote (UTC) | `2026-10-06T02:46:33Z` |

The freeze is git-dated only: its timestamp rests on the commit date and its push to a private remote, and no OpenTimestamps or other independent attestation exists for `0cc3924`.

### Deviations from the pre-registration

- **DIFF-5 failed and the halt was overridden.** The spec's rule for a failed assertion was to halt and return to design. After seeing the DIFF-5 figures, and before module 8 started, the author ruled to record the failure as a finding and proceed (`docs/rulings/2026-10-09-diff5-and-module-8.md`). No verdict changed, and the direction was conservative: the instrument's output at partial scope was the same finding as at total scope, and the frozen type list scores it a near miss, not a hit. The same ruling added a cost stop to module 8 that the frozen stopping rule does not contain; it did not fire.
- **Amendment 1** fixed defects the cold dry reads of the analysis and write-up specs found before any arm ran: it pinned the sealed baseline's shape, made a wrong shape raise instead of loading empty, and froze the bootstrap seed at 20261006. Classification logic is unchanged.
- **Amendment 2** dropped the 3 resampling arms of the one defect that cannot be a hit by construction. It was committed during module 7, after 8 of its 10 detection runs had finished (10 of 12 module 7 runs, counting both control runs), before any verdict was computed and before any resampling data existed.
- **The probes ran on an earlier engine.** The ICC and the click budgets behind the dose ceilings were measured under engine commit `9e47dcc`, before the decision-cache change; the arms ran on `591f985`.

## Design

**Defects.** 5 defects on a single target, the author's own discovery app at commit `24926fd`, each injected by a patch through one harness and reverted between arms. Dose is a failure probability or a scope, defined without severity labels.

| defect | what is broken | dose |
|---|---|---|
| `dead_control_home_chip_05` | the "Coffee & work" chip on the home page does nothing | fails on 50% of clicks |
| `dead_control_home_chip_10` | the same chip | fails on 100% of clicks |
| `server_error_saved_route` | the Saved page returns a server error | every request |
| `entry_removal_saved_total` | entry points to the Saved page removed | 4 of 4 |
| `entry_removal_saved_partial` | entry points to the Saved page removed | 2 of 4 |

**Blindness.** Defects sit only on paths the standing intent library already covers, and the coverage map was produced before any site was chosen. The ordering is visible in the commit history:

| step | commit | timestamp |
|---|---|---|
| Coverage run closed | `10ab52e` | `2026-09-19T00:53:30+00:00` |
| Candidate defect set first committed | `cf68b2a` | `2026-09-23T02:12:44+00:00` |
| Freeze | `0cc3924` | `2026-10-06T02:40:44+00:00` |

The coverage run used run seed 42 against the same target commit, served from a production build, never a dev server.

**Arms and n.** Every defect ran at 2 intent-and-mode pairings, activation-default at n 19 and retention-default at n 17, with 1 session per persona, and each (arm, pairing) ran exactly once. A control arm ran the same pairings on the unpatched build. All arms in a pairing share run seed 42, so the same synthetic individuals appear in the control and every seeded arm. Detection (module 7) ran 216 sessions. Resampling (module 8) ran 285 more, all at activation-default.

**Clustering, and where it actually entered.** Rage-click behavior clusters within a persona: ICC 0.555, measured before the design was set. Within an arm at 1 session per persona the formal cluster size is 1 and the design effect is 1.00, and that arithmetic does not reach the clustering that mattered here. Each run keeps its own decision cache, keyed by archetype, so a session replays decisions that earlier sessions of its archetype already made. Sessions within an archetype are coupled, and with 3 archetypes per arm a per-session count of 19 carries closer to 3 independent units on the paths the cache serves. This is the clustering the brief warned about, arriving through the cache rather than the ICC. Every per-session figure below is reported beside its per-archetype breakdown.

**The criterion.** A defect is a hit in a run when a finding of an expected type lands at its location; where a finding's evidence can localize it, evidence decides. The control arm's findings were sealed as a per-pairing baseline before any seeded arm ran, and seeded-arm findings that match it are not false positives. Each resampled population sealed its own baseline the same way. The frozen criterion reports reach (did a session arrive at the defect's site) separately from detection, and so does this report.

## Results, axis 1: detection

**What the page-level signals can and cannot tell apart.** Of the 3 signal types that localize, 2 report a page rather than an element, and both fired without their defect. `findability_gap` at `/saved` fired in an arm with every entry point to `/saved` intact, where 0 of 17 sessions reached the page: it fires on nobody-arrived and cannot distinguish that from entry-points-gone. `confusion_topology` at `/saved` fired in an arm with no defect there. Every verdict rests on 1 run. The only verdicts that survive this intact come from `rage_click` on the dead chip, which resolves to the element through the evidence of the sessions involved, and no rage click on the chip appeared in any arm without the dead chip. Source: `results/f1_qualified_verdicts.csv`.

Run-level verdicts from the frozen classifier, module 7, with that qualification applied:

| defect | activation-default | retention-default |
|---|---|---|
| `dead_control_home_chip_05` | hit, stands (element) | miss |
| `dead_control_home_chip_10` | hit, stands (element) | miss |
| `server_error_saved_route` | miss | miss |
| `entry_removal_saved_total` | hit, qualified (page signal fired without its defect) | hit, qualified (page signal fired without its defect) |
| `entry_removal_saved_partial` | not scoreable (near miss) | not scoreable (near miss) |

4 of 8 scoreable runs were hits; the 2 partial-scope runs cannot be hits by construction, since that defect's only expected type carries no location. Of the 4 hits, 2 stand on an element-level signal and 2 rest on a page-level signal that also fires without the defect.

Detection is reported as 2 quantities that are never averaged. Only rage-click findings name the sessions they came from, so the dead-chip defects have a per-session rate; 3 of the 5 defects can only be scored run by run.

![Detection rate against dose](../results/charts/tpr_by_dose.png)

At activation-default, all 19 sessions reached the fully dead chip and 9 were caught (47%, interval 26% to 68% from a persona bootstrap that does not account for archetype coupling). Each resampled population caught 18 of 19. By archetype:

| archetype | module 7 | reseed 1 | reseed 2 | archetype mix |
|---|---|---|---|---|
| `confident_power_user` | 1 of 7 | 7 of 7 | 6 of 7 | not in population |
| `first_time_novice` | 3 of 6 | 6 of 6 | 6 of 6 | 5 of 6 |
| `low_tech_literacy_user` | 5 of 6 | 5 of 6 | 6 of 6 | 6 of 6 |
| `skeptical_evaluator` | not in population | not in population | not in population | 7 of 7 |

The gap between module 7 and the resampled populations sits mostly in `confident_power_user`. Source: `results/per_archetype_detection.csv`.

**The same defect is detected or invisible depending on interaction mode.** At retention-default, 10 of 17 sessions reached the fully dead chip, and none of those 10 rage-clicked it. Those personas clicked the chip a median of 1 time per session and moved on, where activation-default personas clicked it on nearly every step (a median of 82 in module 7). Nothing in the design predicted this: the instrument's sensitivity depends on the mode personas run in, in a way the ceiling arithmetic cannot see. Source: `results/chip_click_behavior.csv`.

**The half-dead chip, against its ceiling.** The rage-click rule fires on a run of 3 or more consecutive clicks on one element in an unchanged state, so the dose sets a ceiling computable in advance: 0.629 per session at activation-default and 0.512 at retention-default, frozen with the defect set. The observed rate was 0.05 in module 7, 1 of 19 sessions, and 0 in every resampled population, with all 19 module 7 sessions reaching the chip. The shortfall comes from persona behavior: personas clicked the half-dead chip a median of 18 to 31 times per session at activation-default, so they did keep trying, but they spaced their retries with other actions: across all 93 sessions on the half-dead chip, 1 produced a run of 3 in an unchanged state. Persona retry behavior therefore sits an order of magnitude below the ceiling's independent-click assumption. Source: `results/chip_click_behavior.csv`.

![Power curve](../results/charts/power_curve.png)

At the realized rates, detecting the fully dead chip with 80% power takes 12 sessions per arm, and the frozen n gives 0.99 power. For the half-dead chip the point estimate is 145 sessions, but it rests on 1 detected session: at the top of its interval the figure is 45, and at the bottom, where the realized rate equals the control's, it is undefined. Source: `results/power_curve.csv`.

**Server error.** Missed in both pairings, with reach intact: 11 of 19 and 11 of 17 sessions arrived at `/saved`, so the miss is not a budget artifact.

**False positives.** A false positive here means a seeded-arm finding absent from its population's single control run, so it measures difference from 1 run, not instrument error. Counts per seeded run: 9 across the 10 module 7 seeded runs, and 1, 5 and 3 in the 3 resampled populations. `findability_gap` at `/itinerary` was counted as one in 5 runs while appearing in 2 of the 3 resampled baselines: a recurring finding the module 7 control run happened not to emit. The control arm's false positive rate is 0 by construction; the sealed baseline sizes stand in as an unadjudicated upper bound, 2 findings per pairing for module 7. Source: `results/fpr_control.csv`.

![False positives in seeded arms](../results/charts/fpr_control.png)

**Partial scope.** The instrument's output for the partial entry removal was the same `findability_gap` at `/saved` as for the total removal. The verdicts differ only because the frozen type list for partial omits that type.

## Results, axis 2: resampling survival

Each module 7 hit at activation-default was rerun under 3 resampled populations: 2 reseeds of the same archetypes with new jitter seeds, and 1 perturbed archetype mix. A hit survives a population when the frozen classifier scores the same defect a hit there.

**6 of 9 survival tests passed (67%).** The 3 that failed are all the same defect, the half-dead chip, whose module 7 hit was 1 session; per defect, 2 of 3 survived. The frozen criterion scores a hit on its evidence, and the baseline governs only false positives, so a resampled control cannot excuse a survival by design. None of the 3 resampled baselines carried a finding at any seeded location, so the alternative explanation, that the new population produces the finding with or without the defect, fails on this data by inspection.

![Resampling survival](../results/charts/resampling_survival.png)

Of the survivals, only the fully dead chip's stand on an element-level signal. The full entry removal's survivals rest on `findability_gap` at `/saved`, which fires on nobody-arrived, each on 1 run. The archetype mix also scored a hit on the Saved page server error, which the original population missed, but that hit rests on `confusion_topology` at `/saved`, which fired as a false positive in an arm with no defect there, on 1 run. It is not evidence for axis 2.

Two constraints govern how far this generalizes. First, the decision cache is keyed by archetype and the model-tier prompts see only the archetype-level persona, so jitter reseeding perturbs only rule-level decisions, think-time and input dynamics. Second, the mix arm kept run seed 42, so 12 of its 19 personas are the same individuals as module 7's.

## Summary tables

### Findings: detection by dose and interaction mode, and resampling survival

The table covers the dead chip in the module 7 population. A qualifying run is the rage-click rule's trigger: 3 or more consecutive clicks on the chip in an unchanged state. The predicted ceiling is the frozen per-session value computed from the rule and an independent-click assumption.

| dose | mode | sessions | reached the chip | qualifying runs | caught | observed per-session rate (of reached) | predicted ceiling | run verdict |
|---|---|---|---|---|---|---|---|---|
| 0.50 | activation | 19 | 19 | 1 | 1 | 0.05 | 0.629 | hit, stands (element) |
| 0.50 | retention | 17 | 17 | 0 | 0 | 0.00 | 0.512 | miss |
| 1.00 | activation | 19 | 19 | 9 | 9 | 0.47 | 1.000 | hit, stands (element) |
| 1.00 | retention | 17 | 10 | 0 | 0 | 0.00 | 1.000 | miss |

Observed sits below predicted at both doses, and furthest below at 50%: the ceiling assumed independent clicks, and the click events show personas spacing their retries with other actions, an order of magnitude below that assumption. Detection given a qualifying run is a separate fact: across both doses and all 4 populations, 64 of 64 sessions that produced a qualifying run were caught, and no session was caught without one. Source: `results/sessions.csv` (`max_chip_run`, `rage_on_chip`).

Resampling survival, activation-default, by defect:

| defect | module 7 | reseed 1 | reseed 2 | archetype mix |
|---|---|---|---|---|
| `dead_control_home_chip_05` | hit, stands (element) | miss | miss | miss |
| `dead_control_home_chip_10` | hit, stands (element) | hit, stands (element) | hit, stands (element) | hit, stands (element) |
| `server_error_saved_route` | miss | miss | miss | hit, qualified (page signal) |
| `entry_removal_saved_total` | hit, qualified (page signal) | hit, qualified (page signal) | hit, qualified (page signal) | hit, qualified (page signal) |

6 of 9 survival tests passed (67%); per defect, 2 of 3. The 3 failures are all the half-dead chip, whose module 7 hit was 1 session. Only the fully dead chip's survivals stand on an element-level signal. Source: `results/resampling_survival_summary.json`, `results/f1_qualified_verdicts.csv`.

### Engine defect ledger

Every engine spec-change the study raised, and the engine items modules 7 and 8 left open. The open rows are what the author's fix-or-defer decision is made against.

| item | what | status |
|---|---|---|
| spec-change `105` | persona-level ICC not estimable: no within-persona replication | a missing capability rather than a defect; added at engine `af2756f` |
| spec-change `106` | sessions died on a navigating target, and a run of dead sessions reported the status a healthy run gets | fixed at engine `9e47dcc` |
| spec-change `107` | the decision cache latched, at a per-step cost superlinear in session length | fixed at engine `b7bc7e8` |
| spec-change `108` | recrawl of the 1-node StateGraph | the hypothesis it tested was refuted, and it found the real cause, fixed by spec-change `109` |
| spec-change `109` | crawler read the destination before navigation committed; a truncated crawl printed a clean result | fixed at engine `591f985` |
| modules 7 and 8 | page-level signals (`findability_gap`, `confusion_topology`) fire on nobody-arrived | OPEN; decided 2026-10-11 (Min): fix with an arrival precondition in finding evaluation, or demote page signals to advisory permanently if that fix is not small |
| modules 7 and 8 | the per-run decision cache, keyed by archetype, couples sessions within an archetype | OPEN; decided 2026-10-11 (Min): resolve before the causal piece’s arms are paid for, fixed or bounded by extending that piece’s planned A/A comparison |
| modules 7 and 8 | rage-click records only each session's first incident | deferred 2026-10-11 (Min): presence-based outcomes unaffected; revisit if a count-based outcome is ever needed |
| escalation `001` | a crawl intermittently maps 1 node and 0 actions | OPEN, cause unconfirmed; decided 2026-10-11 (Min): halting assertion now, diagnosis deferred until it next fires behind that guard |

## Limitations

- **One run per (arm, pairing).** Every verdict rests on a single run. Run-to-run variance is unmeasured and confounded with the defect, and the historical corpus says it is large: the spread of the completion rate per run was 0.319 against 0.090 per persona. Within-persona pairing removes persona effects and leaves run effects in place.
- **Page-level signals fire without their defect** (Results, axis 1).
- **Sessions are coupled by archetype** through the decision cache (Design).
- **Single, self-owned target.** One app, owned by the author, studied under a clean-room rule.
- **Synthetic personas only.** No human ground truth. The baseline's findings are each either a real pre-existing defect or a false positive of the instrument.
- **Thresholds are the engine's,** pinned by engine commit `591f985` and checked before every run.
- **A known engine defect.** On one page the engine's model calls return invalid JSON most of the time. The study's sources do not name the page, so the study cannot say whether it bears on either defect site; it can suppress `confusion_topology`.
- **Rage-click records only each session's first incident.** In 1 session the first incident fell on another control, so a later rage on the chip went uncounted.
- **Realized ICC is not estimated.** At 1 session per persona the ICC cannot be estimated from arm data.
- **Most runs hit a budget limit.** The share of sessions per run that ended at the step or wall-clock limit varied little, from 84% to 100% across all runs, so it barely discriminates arms; it is also why `findability_gap` fires on nobody-arrived.
- **The scope axis is a step (DIFF-5).** Removing 2 of 4 entry points to the Saved page cut reach to 0, exactly like removing all 4: the control reached it in 8 of 19 sessions at activation-default and 12 of 17 at retention-default.
- **The target calls a model itself,** and the study did not count it (Spend).
- **Metrics outside the frozen registry.** The paired contrasts, achieved power and the covariates are reported but are not in the frozen metrics registry.

## What was decided

*Min, 2026-10-11.*

The study was run to decide whether findings from synthetic persona populations can back real product decisions, and specifically whether the causal piece and the customer and UX branch could be built on this instrument. The decision is to proceed with the causal piece’s design now and to gate its paid runs on 2 instrument conditions, because the study certified detection within a boundary rather than everywhere.

The boundary comes from the summary tables. Every session that produced a qualifying behavior was caught and no session was caught without one, 64 of 64 across both doses and all 4 populations, so the detector itself earned trust, and the boundary comes from what personas actually produce: they produced the behavior reliably only in activation mode at full dose, 9 of 19 sessions; at half dose activation produced 1 qualifying run in 19 sessions, and retention mode produced none at either dose. Page-level signals fired where no session had arrived in one case, and in an arm with no defect present in another. I therefore trust element-level detections in activation mode at full dose and any finding reproduced across reseeds; I do not trust page-level signals on their own, any finding resting on a single session, or the absence of detection in retention mode, which is a blind spot of the instrument and never evidence that nothing is wrong. Pre-computed detection ceilings remain usable only with a behaviorally measured retry model, since the independence assumption behind them was off by an order of magnitude at half dose.

The resampling axis, the study’s novel contribution, served as a validity filter. All 3 of its failures were the half-dead chip, whose original hit rested on a single session, and removing that finding is the function the axis was designed for. Its one apparent new catch, a server-error hit in the archetype mix, dissolved under audit when the page-level signal behind it turned out to fire in an arm with no defect there, so the axis’s demonstrated value is as a validity filter and the write-up claims nothing more for it.

For the engine, the decisions by item: the nobody-arrived behavior of page-level signals gets the cheap fix, an arrival precondition in finding evaluation, or page signals are demoted to advisory permanently if that fix is not small. The per-archetype decision cache coupling must be resolved before the causal piece’s arms are paid for, either fixed or bounded by extending that piece’s planned A/A comparison, because the paired design and the ICC-based power analysis both assume session independence within arms and this coupling is a known channel against it. The rage-click recorder keeping only each session’s first incident is deferred, since presence-based outcomes are unaffected. Escalation 001, the intermittent 1-node crawl with an unconfirmed cause, gets a halting assertion now so that an unexplained instrument failure stops a run loudly instead of corrupting it quietly, and its diagnosis is deferred until it next fires behind that guard.

## Spend

Engine API spend on persona decisions, from the engine's own records, was 95.25 dollars across modules 7 and 8: 41.98 for the module 7 runs analyzed, 50.29 for module 8, and 2.98 for 2 module 7 runs stopped by the operator and rerun. The modules ran against an engine budget of 141.00 dollars (55.00 for module 7 and 86.00 for module 8). The total is a lower bound on the study's API cost, because the target's own model calls are uncounted: about 36 dollars more for module 8, and by billing about the same for module 7.

The app under test answers each persona search with its own model calls, billed to the same account and recorded by nothing in the study. Module 8's persona searches, counted from the event stores at a per-search rate inferred from billing, come to about 36 dollars, 42% of module 8's API cost. Module 7's searches were not counted at all; billing puts them at about the same. A study of a measurement instrument did not notice a large share of its own cost, because nothing was instrumented to report it.

## Sources

Every figure in this report is written from `results/figure_registry.json` and recomputed from its source by `analysis/verify_report_figures.py`. The charts in this report are module 9's internal figures (PNG, `results/charts/`), kept as produced and drawn from the CSVs named in their subtitles; they are not rebuilt in the house style. The article's figures are rebuilt in the house style under `report/figures/`, and the verifier re-renders them from source.
