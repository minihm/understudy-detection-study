"""Reproduce module 0's recorded ICCs with module 4's estimator, and compute the forward-eligible
values under module 0's own inclusion rule.

    python3 tools/reproduce_icc.py            # prints a table; exits 0 only if every outcome
                                              # reproduces probes/icc.json to 1e-6 (REC-4's tolerance)

MODULE 0'S INCLUSION RULE, read from probes/queries/probe23_coverage_and_icc.py: sessions
within personas within a pairing, keyed (pairing_id, persona_id, variant); retention-default
excluded (m = 1, no within-persona information); EVERY session with a non-null outcome
admitted, so clusters may hold 1, 2 or 3 sessions. That unbalanced design is what the
pre-registered estimator (one-way ANOVA, Donner-Koval correction, Fisher's k0) exists for.

WHY THIS FILE EXISTS (2026-10-03, resolving the carried discrepancy in
probes/icc_forward_eligible.json). Module 4's earlier reproduction of
session_mean_l2l3_confidence gave 0.3098 on 122 clusters against module 0's 0.339 on 147.
The difference was not the estimator: it admitted only COMPLETE clusters of 3, which drops
every persona with a replicate session that made no L2/L3 decision (confidence null). That
restriction was nowhere recorded, and it is not neutral: a session with no L2/L3 call ran
wholly on cached or rule-level decisions, so the sessions dropped are systematically
different from the ones kept. The 3 other outcomes have no nulls, which is why they always
reproduced.
"""

from __future__ import annotations

import collections
import csv
import json
import pathlib
import sys

STUDY = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(STUDY / "analysis"))
import clustered  # noqa: E402

OUTCOMES = ["rage_click_present", "completion_family_outcome", "session_mean_l2l3_confidence"]
TOL = 1e-6


def groups(rows: list[dict], outcome: str, *, include_ab_pair: bool, complete_only: bool = False) -> list[list[float]]:
    g: dict[tuple, list[float]] = collections.defaultdict(list)
    for r in rows:
        if r["pairing_id"] == "retention-default" or (not include_ab_pair and r["pairing_id"] == "ab-pair"):
            continue
        if r[outcome] != "":
            g[(r["pairing_id"], r["persona_id"], r["variant"])].append(float(r[outcome]))
    out = list(g.values())
    return [x for x in out if len(x) == 3] if complete_only else out


def main() -> int:
    rows = list(csv.DictReader((STUDY / "probes/coverage_session_substrate.csv").open()))
    recorded = json.loads((STUDY / "probes/icc.json").read_text())["outcomes"]
    ok = True
    print(f"{'outcome':32} {'module 0':>10} {'reproduced':>11} {'match':>6} | forward-eligible (module 0 rule)   | complete-clusters-only (the unrecorded restriction)")
    for o in OUTCOMES:
        rec = recorded[o]["sessions_within_personas"]["icc_corrected"]
        rep = clustered.icc_oneway(groups(rows, o, include_ab_pair=True))
        fwd = clustered.icc_oneway(groups(rows, o, include_ab_pair=False))
        cmp_ = clustered.icc_oneway(groups(rows, o, include_ab_pair=False, complete_only=True))
        match = abs(rep["icc"] - rec) <= TOL
        ok &= match
        print(f"{o:32} {rec:10.6f} {rep['icc']:11.6f} {str(match):>6} | icc {fwd['icc']:.6f} k {fwd['n_clusters']} n {fwd['n_observations']} k0 {fwd['k0']:.4f} "
              f"| icc {cmp_['icc']:.6f} k {cmp_['n_clusters']}")
    print("REPRODUCES MODULE 0" if ok else "DOES NOT REPRODUCE MODULE 0")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
