"""Assertion ID-7 (design/assertions.json): every defect in the set has a patch, and the patch implements the
dose its record declares. Precondition, not a module 5 check.

    python3 tools/check_patches.py

Exits 0 when every line passes, 1 otherwise. Run it before ANY module applies a patch
(5, 7, 8) and after any change to design/defect_set.candidate.json or harness/patches/.

WHY THIS EXISTS. The 2026-09-29 dose restructure changed the defect set and left the
patches implementing it behind: 3 defects had no patch, 1 patch carried the old dose, and
1 patch implemented a defect that no longer existed. Nothing checked that the set and the
patches agreed, so they drifted apart silently, and the drift was found only when a cold
session tried to apply a probe (docs/escalations/003). A defect set is only as frozen as
the thing that checks its implementation exists.

WHAT IS CHECKED, per defect:
  - harness/patches/<defect_id>.patch exists.
  - The patch's SEEDED DEFECT header names this defect_id.
  - failure_probability doses: every __simShouldFail(<p>) CALL the patch adds passes a
    numeric literal equal to the record's dose value, and there is at least 1. This reads
    the code that runs, not a comment.
  - scope doses: the header declares the record's level_id, k and N. This is a
    DECLARATION check only. Whether the patch actually withholds the entry on k of N
    surfaces is behavioral, and that is DIFF-2's job, not this file's.
And over the whole directory: no patch exists for a defect that is not in the set.
"""

from __future__ import annotations

import json
import pathlib
import re
import sys

STUDY = pathlib.Path(__file__).resolve().parent.parent
# The FROZEN set once module 6's freeze exists, the candidate before it (escalation 005,
# Part C; dry reads 07 #17, 08 #18): after the freeze, a check against the candidate would
# check a file nothing is held to.
DEFECTS = (STUDY / "freeze" / "defect_set.json") if (STUDY / "freeze" / "defect_set.json").exists() \
    else STUDY / "design" / "defect_set.candidate.json"
PATCHES = STUDY / "harness" / "patches"

CALL = re.compile(r"__simShouldFail\(\s*([^)]*?)\s*\)")
DEF = re.compile(r"function\s+__simShouldFail\(")


def added_lines(text: str) -> list[str]:
    return [ln[1:] for ln in text.splitlines() if ln.startswith("+") and not ln.startswith("+++")]


def check(record: dict) -> list[str]:
    """Returns the list of failures for one defect; empty means pass."""
    did = record["defect_id"]
    path = PATCHES / f"{did}.patch"
    if not path.exists():
        return [f"no patch at {path.relative_to(STUDY)}"]
    lines = added_lines(path.read_text())
    fails = []

    headers = [ln for ln in lines if "SEEDED DEFECT" in ln]
    if not headers:
        fails.append("no SEEDED DEFECT header in the patch")
    for h in headers:
        m = re.search(r"SEEDED DEFECT ([A-Za-z0-9_]+)", h)
        if not m or m.group(1) != did:
            fails.append(f"header names {m.group(1) if m else '?'!r}, record is {did!r}")

    dose = record["dose"]
    if dose["dose_type"] == "failure_probability":
        calls = [a for ln in lines if not DEF.search(ln) for a in CALL.findall(ln)]
        if not calls:
            fails.append("no __simShouldFail(...) call added: the dose is not in the code")
        for arg in calls:
            try:
                value = float(arg)
            except ValueError:
                fails.append(f"__simShouldFail({arg}) is not a numeric literal")
                continue
            if value != float(dose["value"]):
                fails.append(f"code dose {value} != record dose {dose['value']}")
    elif dose["dose_type"] == "scope":
        want = f"Scope {dose['level_id']}, k={dose['k']} of N={dose['n']}"
        for h in headers:
            if want not in h:
                fails.append(f"header does not declare {want!r}")
    else:
        fails.append(f"unknown dose_type {dose['dose_type']!r}: cannot be checked, so FAIL")
    return fails


def main() -> int:
    records = json.loads(DEFECTS.read_text())["defects"]
    ids = {r["defect_id"] for r in records}
    ok = True
    for r in records:
        fails = check(r)
        ok &= not fails
        print(f"{'ok  ' if not fails else 'FAIL'} {r['defect_id']}" + "".join(f"\n       {f}" for f in fails))
    for p in sorted(PATCHES.glob("*.patch")):
        if p.stem not in ids:
            ok = False
            print(f"FAIL orphan patch {p.name}: implements no defect in the set")
    print(f"ID-7 {'PASS' if ok else 'FAIL'}: {len(records)} defects, "
          f"{len(list(PATCHES.glob('*.patch')))} patches")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
