# Escalation 006: the 2 resampling proposals held back from escalation 005's ruling

**Status:** RULED 2026-10-04 (`docs/rulings/2026-10-04-escalation-006.md`): both accepted as revised; module 8 86.00; ceiling 130.00 to 141.00. Originally OPEN. Written 2026-10-04 in module 6's session `93000621`, at the founder's request (`docs/rulings/2026-10-04-escalation-005.md`, Part B): the 2 proposals I held least firmly, each with its reasoning and sent separately, before the freeze. `freeze/resampling_plan.json` waits on both. **Looking closer changed both proposals.** Each section says what I proposed in escalation 005 and what I propose now.

---

## Proposal 1: the perturbed archetype mix

**What it is for.** Axis 2 asks whether a detection survives a different persona population. The reseed arms answer that for new individuals drawn from the same 3 archetypes. The mix arm is the only arm that changes **who** the personas are.

**What the engine allows** (read-only, `sim/persona/population.py`, `sim/persona/archetypes.py`):
- A population is `archetype_ids` plus `n`, always split equally. There are no weights.
- A repeated id collides on persona id and seed.
- So the only expressible perturbation is **which archetypes are in the list**.

There are 6 archetypes. Module 0 covered 3:

| archetype | viewport, input | literacy | in module 0 |
|---|---|---|---|
| confident_power_user | 1440x900, mouse | 0.8–1.0 | yes |
| first_time_novice | 1280x800, mouse | 0.3–0.5 | yes |
| low_tech_literacy_user | 1024x768, mouse | 0.1–0.3 | yes |
| skeptical_evaluator | **1440x900, mouse** | 0.7–0.9 | no |
| accessibility_constrained_user | 1280x800, mouse | 0.5–0.8 | no |
| impatient_mobile_user | **390x844, touch, 3g** | 0.5–0.8 | no |

**Escalation 005 proposed** dropping `confident_power_user`, leaving the 2 low-literacy archetypes. **I no longer recommend it.** It is a subset of the original population, not a different one. It also has a predictable direction: removing the most capable users enriches the arm for the personas most likely to struggle visibly, which would tend to make detections survive for a reason unrelated to robustness. A pre-registered perturbation should not have a known direction favouring the result.

**Proposed now: replace `confident_power_user` with `skeptical_evaluator`**, giving `[skeptical_evaluator, first_time_novice, low_tech_literacy_user]` at n 19.
- **Same device.** It has the identical viewport, input and network as the archetype it replaces, so every device-dependent fact in the study still holds: the nav layout, and therefore the scope counts N 4, k 2 and k 4 (DIFF-6, measured at desktop widths), and the `/saved` route. The perturbation is in disposition, not device.
- **Literacy is close** (0.7–0.9 against 0.8–1.0). The swap does not tilt the population toward or away from struggling users, so it has no built-in direction.
- **The cost is that it has no module 0 reach evidence.** That is acceptable because reach is measured in the arm itself (`reached_site`) and reported separately from detection. If reach collapses in the mix arm, survival there is reported as unreadable, not as a non-survival.

**Rejected:**
- `impatient_mobile_user`: at 390 px the target (branch `feature/mobile-layout`) renders a different layout, so the nav entries the scope defects remove may not exist as counted. That changes the defect, not just the population.
- `accessibility_constrained_user`: a reasonable alternative. It is second because its behavioral differences may interact with how controls are found, which confounds the scope defects specifically.
- Reordering the same 3: this only moves the remainder persona, so it is not a perturbation.

---

## Proposal 2: whether the resampling arms get their own control

**Escalation 005 proposed no resampled control**, with module 7's baseline serving and the gap stated as a limitation. **I now recommend adding them.**

**Why a control matters here.**
- Survival is "the frozen criterion still classifies the defect a hit", and `detect.py`'s evidence-over-identity rule scores a hit without consulting the baseline. So survival is computable without a control.
- But a hit for a locus-localized type (`confusion_topology` or `findability_gap` at `/saved`) means "a finding of that type at that location appeared". A different population can produce one at `/saved` with no defect present. Novices may simply be less confident there.
- Module 7's control cannot rule that out, because it ran different individuals (seed 42) and, for the mix arm, different archetypes. Without a control at the resampling seed, a "surviving" detection cannot be told apart from a population baseline artifact. That is the false-positive shape this study exists to measure, inside its own headline number.

**Why it is cheaper than it looks.**
- A control is per **population and pairing**, not per defect. Every defect's `__rs_reseed_1` arm shares run seed 4201, so they are the same individuals, and 1 control at 4201 serves all 5 defects. The same holds for reseed 2 and the mix.
- That is **3 control units at activation-default, n 19: 57 sessions**, or 14.25 at the 0.25 ceiling.
- It also restores the paired contrast in module 8 (same individuals in control and seeded arms), which module 4's estimator needs and module 8 otherwise lacks.

**The cost:**
- Module 8 grows from 285 to 342 sessions, 85.50 at 0.25 against the 75.00 just set. The budget would need to rise to about **86.00**, committed before the rehearsal.
- It also adds 3 baselines that module 8 must seal before its seeded arms, the same gate module 7 uses.
- REC-6 (now module 9) would read the arm-level comparison against these controls, which settles dry read 08 finding 13.

**If you prefer not to raise module 8's budget:** add only the mix-arm control (19 sessions, 4.75). The mix arm is where the population changes most, so it is where a baseline artifact is likeliest. The reseed arms keep the module 7 baseline, as a stated limitation.
