# Ruling: module 6's pre-freeze report (3 answers, 2 records)

**Date:** 2026-10-05. **By:** the founder, on module 6's report of the frozen values before output 11 (session `d95b9b28`). Recorded verbatim in substance.

## Answers

1. **Drop `completion_family_outcome` for retention-default.** The 1 percent threshold was stated before it was applied, which is what makes it binding, and 0 of 18 at the frozen budgets is below 1 percent on its face. That 3 personas cannot resolve a 1 percent threshold cuts the other way: an outcome that cannot clear its own threshold at the frozen n is one the arms cannot interpret either. If it fired in an arm, nothing would separate signal from the variability that gave 9 of 25 in module 0 and 0 of 18 here. Module 0's rate came from a different budget and a 3-sessions-per-persona structure, so preferring it over the rehearsal's measurement at the frozen budgets would be preferring the convenient number over the applicable one. **Activation-default keeps completion.** Retention-default drops it, with the reason and both rates recorded.
2. **Mix-arm run seed 42, confirmed.** 1 factor per arm is the point of having 3 resampling populations. Amend spec 08's wording so the ambiguity does not recur.
3. **Site is url plus element, confirmed.** Detection matches on location, and 2 elements on 1 page are different locations. **Verify that the detection criterion uses the same definition on both sides**, since a site key finer than what detection matches on would let ID-5 pass while detection conflates them.

## Records

- **The target's roughly 10-second search** spends much of a session's steps on product latency rather than persona behavior. It drives retention's 0 percent cache hit rate and its per-session cost. Same family as module 0's background-video finding. Record in spec 10.
- **One pairing at a time is a frozen operating condition**, in `freeze/session_budgets.json`, not a note. 2 in parallel tripled time per step at load 122 on 8 cores, which would change what the arms measure.

Then a fresh session for the freeze commit, per the handoff.

## Applied (session `d95b9b28`, 2026-10-05)

- 1: `freeze/session_budgets.json` (`completion_decision`, `per_defect`) and `freeze/power_analysis.md` section 1. Both rates recorded: module 0's 9 of 25 and 21 of 75, and the rehearsal's 0 of 18 and 1 of 18. The analysis code computes no completion outcome, so no code changes.
- 2: spec 08, the 2 sentences on perturbed-mix configs; `freeze/resampling_plan.json` already records seed 42.
- Records: spec 10, after the first-click gate finding; `freeze/session_budgets.json` `operating_condition`.
- Pre-freeze assertions rerun on the changed files: all 6 PASS; `MANIFEST.json` draft rehashed.

## Answer 3's verification: the definitions DIFFER. Returned to the founder; not resolved here.

`analysis/detect.py` `classify` (lines 87 to 94) matches the 2 locus-localized types, `confusion_topology` and `findability_gap`, on the normalized **url alone**. Those generators put no element in their locus, so for an element-sited defect "the locus match is the strongest statement available". Only `rage_click`, the evidence-localized type, matches on the element. ID-5 keys on url plus element. **For the locus-localized types, ID-5's key is therefore finer than what detection matches on.** That is the case the instruction names.

Where it bears on the frozen set:
- At `/saved`, `server_error_saved_route` (route, expects `confusion_topology`) and `entry_removal_saved_total` (element `e0272bb3`, expects `findability_gap`) are distinct sites under ID-5. Detection would match a `confusion_topology` or `findability_gap` finding at `/saved` to either of them.
- **What currently prevents conflation is the arm plan, not ID-5.** Every arm holds exactly 1 defect (`pairing_plan.json`), so a finding is only ever classified against its own arm's defect. Inside the total arm, a `confusion_topology` at `/saved` scores `near_miss_wrong_type` for total; inside the server-error arm, it scores a hit.
- At `/`, the series pair shares url and element and is declared (`home_chip_series`), so it is unaffected.

Options, for the founder:
- (a) Key ID-5 per localization class: url alone for any defect expecting a locus-localized type. `server_error_saved_route` and the 2 scope defects then collide at `/saved` undeclared, and ID-5 FAILS until they are declared one site (a new `same_site_group`, or extending `saved_nav_entry_scope`) or their expected types change. Its owner on fail is module 4.
- (b) Keep url plus element, and state in `detection_criterion.json` that for locus-localized types detection resolves only to the url, with 1 defect per arm as the guarantee against conflation.

Nothing in `freeze/` assumes either option yet. The freeze commit waits on it.

## Ruling on answer 3's verification: option (b)

**Date:** 2026-10-05. **By:** the founder.

- **Keep ID-5 at url plus element, and state the asymmetry in `freeze/detection_criterion.json`.** Keying ID-5 by url would make the assertion agree with the weaker side of the system and hide the discrepancy, which is the opposite of what an assertion is for. State it instead: `confusion_topology` and `findability_gap` resolve only to the url, and `rage_click` resolves to the element.
- **Make the dependency explicit.** The criterion says that, for those 2 types, the TPR's attribution rests on the 1-defect-per-arm plan, not on the criterion itself. If any future arm ever carries 2 defects at one url, the attribution breaks, and the plan is what has to change.
- **Record it in spec 10 as a refinement** of the finding that 7 of 9 generators encode no location in the evidence locus. It is the same limitation one level finer: of the 3 types that do localize, 2 localize only to the page. The instrument's localization granularity therefore varies by finding type, and nothing in the system reports which granularity a given finding carries.
- **Then a fresh session:** apply, rerun the checks, make the freeze commit, then the follow-up commit with its hash.
