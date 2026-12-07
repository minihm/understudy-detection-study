# Figure captions

**Figure 1. Dead-chip detection by dose and interaction mode, against the predicted ceiling.** For each dose and mode in the module 7 population, the filled dot is the share caught among sessions that reached the chip, and the open circle is the frozen per-session ceiling.
- The emphasized gap is half dose in activation mode: {{chip05_det}} of {{chip05_n}} sessions caught against a predicted {{ceil05_act}}. The ceiling assumed independent clicks, and the click events show personas spacing their retries, an order of magnitude below that assumption.
- At full dose in activation mode, {{chip10_det}} of {{chip10_n}} were caught. In retention mode, none were caught at either dose: {{ret05_det}} of {{n_retention}} at half dose and {{ret10_det}} of {{ret_reach_chip10}} that reached the chip at full dose.
- Detection given a qualifying run is a separate fact: {{qual_caught}} of {{qual_total}} sessions that produced one were caught, across both doses and all 4 populations.

**Figure 2. Resampling survival by defect, activation-default.** Each cell is the frozen classifier's verdict for one defect in one population.
- Dark cells are hits on the element-level rage-click signal, light cells are hits on a page-level signal that also fired without its defect, and empty cells are misses.
- {{survived}} of {{survival_tests}} survival tests passed; per defect, {{surv_defects}} of {{hit_defects}}. The emphasized cell, also an element-level hit, is the half-dead chip's module 7 hit, which rested on {{chip05_det}} session and was reproduced in none of the 3 resampled populations.
- Only the fully dead chip's survivals rest on an element-level signal.

**Figure 3. When each instance was found, relative to its study's close.** Each dot is an instance with a committed source, placed by the commit that recorded it, in days from the point its study passed its own checks. Dots with a number are instances recorded by the same commit.
- {{inst_p1}} instances in the synthetic-user study and {{inst_p2}} in the retrieval study.
- The emphasized dot is the {{n_audit_found}} instances an outside audit found after the synthetic-user study had passed its own checks. Every other instance was found during its study.
