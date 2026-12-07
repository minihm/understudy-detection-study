# Ruling: module 6 review gate passed, with 4 conditions

**Date:** 2026-10-03. **By:** the founder, in reply to module 6's cold session, which stopped at the gate because no record of it existed (`HANDOFF-MODULE-6.md`, "Gate first"). Recorded verbatim in substance before any module 6 work started.

## Prerequisite, stated as met

Module 5 is green at 18 of 18. REC-4b was verified to fail against the pre-CAL-1 code. Escalation 003 is closed.

## Conditions on module 6

1. **The step caps and the completion outcome are one decision**, set together in output 6 (`freeze/session_budgets.json`). Caps are not set first with a check afterwards of what survives. Already in spec 06 step 1b; named as the condition most to be held.
2. **The completion-outcome near-zero threshold is stated before it is applied**, in `freeze/power_analysis.md`, with the `abandon_decision_present` precedent of 2 of 475 as the reference point. The outcome is dropped in any pairing where it is near zero at the frozen budgets, and the pairings that lost it are recorded.
3. **Module 2's expected finding types for the relocated `silent_save_drop_venue` are resolved before the freeze, not carried into it.** The defect moved from the venue page to `/saved` (2026-10-03), and its expected types were chosen for the old location. This is module 2's decision (`HANDOFF-MODULE-6.md`, carried item 1): module 6 does not make it, and the freeze commit waits on it.
4. **The 6 frozen items are enumerated in the freeze manifest with the pairing plan included, and n is set by the power analysis rather than inherited.** If the required n is unaffordable, the response is fewer defects at proper n, never the designed set underpowered.

## Reporting condition

**The frozen values are reported before the freeze commit, not after.** That is the last point at which anything can change. Module 6 therefore stops before output 11 and reports, and the freeze commit is made only after that report.
