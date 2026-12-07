"""Module 3 done criterion: the same seed produces the same failure pattern.

Exercises the dose-0.50 dead control and records, per click, whether the defect fired.
(The dose-0.25 level it used through 2026-10-03 was dropped, docs/escalations/004; the
reference moved to 0.50 on 2026-10-04 by founder ruling. The 0.25 measurement below is
kept as the record of that run.)
Two passes at one seed must produce an identical sequence; a different seed must produce a
different one.

WHY THE PAGE IS LOADED ONCE AND NOT PER CLICK. The injected oracle advances a counter that
lives at module scope in the bundle, so it RESETS on every page load. A first version of
this script navigated fresh before each click, which meant every trial drew the same value
and the recorded "pattern" was a constant. That version would have passed the same-seed
test for entirely the wrong reason, and would have failed the different-seed test only by
luck. The pattern only exists within a single page lifetime, so all clicks happen in one.

WHAT THE RECORDED SEQUENCE IS, AND WHAT IT IS NOT. Each entry is 1 when a click produced
no `/api/` request. That happens for TWO reasons, and this script cannot separate them:
the defect fired, or the click toggled an already-active chip off, which the handler does
by design without querying.

So the count of 1s IS NOT A DOSE MEASUREMENT. Measured here at a nominal dose of 0.25, the
sequence came back 15 of 24, which is over 4 standard deviations above what 0.25 alone
would produce, and the alternating shape of the sequence is the toggle. Reporting that as
"the defect fired 62 percent of the time" would have been a plausible, badly wrong number
produced by a check that passed. Recorded here rather than quietly relabeled, because it
is the same failure this study keeps documenting: the observable signal of success sits
upstream of the thing that could be wrong.

WHAT THIS CHECK DOES ESTABLISH, which is exactly the module 3 criterion and no more: the
sequence is REPRODUCIBLE under one seed, DIFFERS under another, and is NOT CONSTANT. The
oracle is demonstrably in the loop, since changing only the seed changes the sequence. The
sequence does not need to be predictable for that claim, only reproducible.

DOSE CALIBRATION IS A SEPARATE CHECK and belongs to module 5's assertion DIFF-3, which
must use a signal that isolates the defect from the handler's own semantics. Counting
requests per click cannot do it. A usable signal is the one the defect actually suppresses
and the toggle does not, evaluated on a fresh chip each time so no click is ever a toggle.
"""

from __future__ import annotations

import asyncio
import json
import pathlib
import subprocess
import sys

STUDY = pathlib.Path(__file__).resolve().parent.parent
APP_WEB = pathlib.Path("<sidestreet-app>/web")
ENV_FILE = APP_WEB / ".env.production"
DEFECT = "dead_control_home_chip_05"  # was dead_control_home_chip_025 (dropped 2026-10-03); reference update 2026-10-04
CHIP = "Coffee & work"
CLICKS = 24

sys.path.insert(0, "<engine>")
from playwright.async_api import async_playwright  # noqa: E402


async def observe() -> list[int]:
    """1 = no API request followed the click. See the module docstring: this is NOT
    the same as "the defect fired", because a toggle-off also produces no request."""
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        page = await browser.new_page()
        hits: list[str] = []
        page.on("request", lambda r: hits.append(r.url) if "/api/" in r.url else None)

        await page.goto("http://localhost:3000/", wait_until="load")
        await page.wait_for_timeout(1500)
        chip = page.get_by_role("button", name=CHIP)
        if await chip.count() != 1:
            raise SystemExit(f"the {CHIP!r} chip did not resolve to exactly 1 element")

        pattern = []
        for _ in range(CLICKS):
            before = len(hits)
            await chip.click()
            await page.wait_for_timeout(700)
            pattern.append(1 if len(hits) == before else 0)
        await browser.close()
        return pattern


def rebuild_with_seed(seed: int) -> None:
    """The seed reaches the browser at BUILD time, so changing it is a full cycle."""
    subprocess.run([sys.executable, "harness/inject.py", "revert", "--defect", DEFECT],
                   cwd=STUDY, capture_output=True)
    ENV_FILE.write_text(f"NEXT_PUBLIC_SIM_STUDY_DEFECT_SEED={seed}\n")
    r = subprocess.run([sys.executable, "harness/inject.py", "apply", "--defect", DEFECT,
                        "--seed", str(seed)], cwd=STUDY, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"apply failed for seed {seed}:\n{r.stdout}{r.stderr}")


async def main() -> int:
    runs: dict[str, list[int]] = {}
    try:
        for label, seed in (("A1", 111), ("A2", 111), ("B", 222)):
            rebuild_with_seed(seed)
            runs[label] = await observe()
            quiet = sum(runs[label])
            print(f"  seed {seed} ({label}): no-request clicks {quiet}/{CLICKS} "
                  f"(NOT a dose estimate, see docstring)  "
                  f"{''.join(str(x) for x in runs[label])}")

        same = runs["A1"] == runs["A2"]
        differs = runs["A1"] != runs["B"]
        # A constant sequence would pass `same` trivially and says nothing about
        # determinism, so it is rejected explicitly. This is the failure mode the
        # per-click reload in the first version of this script would have produced.
        varies = len(set(runs["A1"])) > 1
        print()
        print(f"  same seed, identical sequence      : {'ok' if same else 'FAIL'}")
        print(f"  different seed, different sequence : {'ok' if differs else 'FAIL'}")
        print(f"  sequence is not constant           : {'ok' if varies else 'FAIL'}"
              f"  (a constant sequence would pass the first check meaninglessly)")

        passed = same and differs and varies
        with (STUDY / "harness/apply_log.jsonl").open("a") as fh:
            fh.write(json.dumps({
                "op": "determinism-check", "defect_id": DEFECT, "clicks": CLICKS,
                "seed_111_run1": runs["A1"], "seed_111_run2": runs["A2"],
                "seed_222": runs["B"], "same_seed_identical": same,
                "different_seed_differs": differs, "sequence_varies": varies,
                "passed": passed,
            }, sort_keys=True) + "\n")
        return 0 if passed else 1
    finally:
        ENV_FILE.unlink(missing_ok=True)
        subprocess.run([sys.executable, "harness/inject.py", "revert", "--defect", DEFECT],
                       cwd=STUDY, capture_output=True)


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
