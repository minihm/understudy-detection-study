# Ruling: the session rule as meant, and ID-8's reference

**Date:** 2026-10-04. **By:** the founder.

1. **The session rule was being applied more strictly than meant.** The operative clause is the 250K-per-message cached-context threshold. A halt, a ruling and a module's end are permitted break points, not mandatory cuts, and a ruling does not by itself end a session. A session continues while it stays cheap and hands off when it passes 250K, or when the work changes shape enough that a cold read is genuinely better. Dry reads are that case, so they run as fresh subagents or sessions. Restated in `PORTFOLIO_DURABLE.md` section 6.
2. **ID-8's seed check and `tools/determinism_check.py` point at the 0.50 dead control**, `dead_control_home_chip_05`. This is a reference update to a deleted defect, not an assertion change. 40 trials still separate 2 seeds there: at seeds 111 and 222, the predicted sequences differ in 21 of 40 positions. Recorded on ID-8 as `reference_update_2026_10_04`.

Module 6 continues in the session that applied escalation 004's ruling (`93000621`). The next steps are the dry reads of 06, 07 and 08 as fresh subagents, gate condition 3, and the `/saved` reach measurement.
