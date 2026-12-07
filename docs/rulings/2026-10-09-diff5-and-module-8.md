# Ruling: DIFF-5 failed after module 7; module 8 proceeds

**Date:** 2026-10-09. **By:** the founder, in module 7's session (`b4804bba`), on the recommendation laid out there. Recorded before module 8 starts.

## DIFF-5: recorded as a study finding, not returned to design

DIFF-5 failed in both pairings (`runs/assertions_module7.json`). `entry_removal_saved_partial` (k 2 of N 4) cut reach to `/saved` to 0, the same as total (k 4 of 4), against 8 of 19 (activation-default) and 12 of 17 (retention-default) in the control, and `findability_gap` fired at `/saved` at partial as well as at total. The scope axis is a step at k 2, not at k 4: these personas use only the 2 entry points partial removes.

**Ruling:** the failure is recorded and reported as a result about the instrument and the target, not sent back to module 4. Nothing about what counts as a hit changes. The write-up states DIFF-5 as FAIL with these figures. Module 8 is unaffected: it does not test partial (freeze amendment 2), `entry_removal_saved_total` behaved as designed, and the other 3 defects do not touch this axis.

## Module 8: run as frozen, with a cost checkpoint

Module 8 runs as frozen with amendment 2: 3 populations (`rs_reseed_1`, `rs_reseed_2`, `rs_mix`), each a control plus 4 seeded defects at activation-default, n 19; 285 sessions. Expected API cost about 92 dollars (about 30.57 per population), measured per unit from module 7's activation-default actuals: the engine's own token cost plus the travel-intel app's own Haiku calls, at about 0.022 dollars per persona search (inferred from the founder's charges; the app's calls are not in the engine's records).

**Checkpoint:** after the first population, its actual cost is compared with 30.57. More than 15 percent over stops the sequence before the second population, for the founder to decide.
