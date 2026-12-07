# Figure captions

**Figure 1. Dead-chip detection by dose and interaction mode, against the predicted ceiling.** For each dose and mode in the module 7 population, the filled dot is the share caught among sessions that reached the chip, and the open circle is the frozen per-session ceiling.
- The emphasized gap is half dose in activation mode: 1 of 19 sessions caught against a predicted 0.629. The ceiling assumed independent clicks, and the click events show personas spacing their retries, an order of magnitude below that assumption.
- At full dose in activation mode, 9 of 19 were caught. In retention mode, none were caught at either dose: 0 of 17 at half dose and 0 of 10 that reached the chip at full dose.
- Detection given a qualifying run is a separate fact: 64 of 64 sessions that produced one were caught, across both doses and all 4 populations.

**Figure 2. Resampling survival by defect, activation-default.** Each cell is the frozen classifier's verdict for one defect in one population.
- Dark cells are hits on the element-level rage-click signal, light cells are hits on a page-level signal that also fired without its defect, and empty cells are misses.
- 6 of 9 survival tests passed; per defect, 2 of 3. The emphasized cell, also an element-level hit, is the half-dead chip's module 7 hit, which rested on 1 session and was reproduced in none of the 3 resampled populations.
- Only the fully dead chip's survivals rest on an element-level signal.

**Figure 3. When each instance was found, relative to its study's close.** Each dot is an instance with a committed source, placed by the commit that recorded it, in days from the point its study passed its own checks. Dots with a number are instances recorded by the same commit.
- 9 instances in the synthetic-user study and 5 in the retrieval study.
- The emphasized dot is the 3 instances an outside audit found after the synthetic-user study had passed its own checks. Every other instance was found during its study.
