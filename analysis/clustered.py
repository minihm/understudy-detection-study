"""Clustered-variance estimation and paired arm contrasts.

Two estimation paths, and the whole point of this module's structure is that they do NOT
share a design effect.

    python3 analysis/clustered.py --sessions <csv> --seed 42

THE k0 RULE, which spec 06 states and assertion CAL-1 enforces.

The ICC is a property of the POPULATION and the OUTCOME. It does not change with the
study's design. What changes with the sampling structure is the DESIGN EFFECT,
`1 + (k0 - 1) * ICC`, and k0 belongs to whatever unit is actually being aggregated. There
is therefore no single design effect for this study, and any function here that returned
one would be wrong by construction.

    coverage run, 3 sessions per persona   k0 3.00        design effect 2.238
    a rate WITHIN one arm (m = 1)          k0 1.00        design effect 1.00
    a rate POOLED across arms sharing seed k0 = n_arms    1 + (n_arms - 1) * ICC
    the paired arm contrast                not applicable, see below

The paired contrast takes no design effect at all, and this is the part most likely to be
got wrong. Within a pairing every detection arm shares one run seed, so the same synthetic
individuals appear in all of them and the contrast is a within-persona difference.
Differencing removes the between-persona component entirely, which is precisely the
component a high ICC says is large. A high ICC therefore makes the paired contrast MORE
efficient, not less. Its precision comes from resampling personas, not from inflating a
variance.

Every function that computes a clustered quantity RETURNS its own icc and k0 alongside the
estimate, and `describe()` prints them. That is so CAL-1 can assert the pairing rather
than trusting a comment.
"""

from __future__ import annotations

import argparse
import csv
import json
import pathlib
import random
import statistics
import sys

BOOTSTRAP_RESAMPLES = 2000


class IccNotEstimable(ValueError):
    """Raised instead of returning an ICC the data cannot support (founder ruling 2026-10-03,
    CAL-1). Until then icc_oneway reported status 'computed' with icc 1.0 when every cluster
    had 1 member, by forcing the within-cluster mean square to 0.0, and icc 0.0 for 0/0: an
    unestimable quantity reported as a value, the study's own failure shape inside its
    estimator. It now refuses, the way clustered_rate refuses an unknown structure."""


class ClusterKeyMismatch(Exception):
    """Raised, never swallowed, when two arms' cluster keys do not match exactly.

    A paired contrast between arms whose personas are not the same individuals is
    undefined. Silently dropping the non-matching keys would produce a number that looks
    like a paired contrast and is not one, so this refuses loudly instead. Spec-change
    105's retention validator uses the same refuse-at-load posture.
    """


def cluster_key(row: dict) -> str:
    """The composite key, always. Bare persona_id is never a cluster unit.

    The same persona_id string under 2 run seeds is 2 different individuals, which matters
    specifically for the resampling arms, since those change seeds on purpose. Assertion
    ID-4 checks that nothing in this study uses the bare id.
    """
    return f"{row['run_seed']}:{row['persona_id']}"


# --- ICC, the population property ------------------------------------------------


def icc_oneway(groups: list[list[float]]) -> dict:
    """One-way random-effects ANOVA with the Donner-Koval correction for unbalanced
    clusters, and Fisher's k0 as the cluster-size term. Pinned to module 0's estimator so
    the realized ICC and the probe ICC are the same quantity computed the same way."""
    groups = [g for g in groups if g]
    k = len(groups)
    if k < 2:
        raise IccNotEstimable(f"{k} cluster(s): an ICC needs at least 2")
    n = sum(len(g) for g in groups)
    if n - k <= 0:
        raise IccNotEstimable(
            f"{k} clusters and {n} observations leave no within-cluster degrees of freedom "
            "(every cluster has 1 member), so the within-cluster variance does not exist")
    sizes = [len(g) for g in groups]
    grand = sum(sum(g) for g in groups) / n
    msb_num = sum(len(g) * (statistics.fmean(g) - grand) ** 2 for g in groups)
    msb = msb_num / (k - 1)
    msw_num = sum(sum((x - statistics.fmean(g)) ** 2 for x in g) for g in groups)
    dfw = n - k
    msw = msw_num / dfw
    # Fisher's k0: the Donner-Koval cluster-size term for unbalanced designs. Reduces to
    # the common size when balanced, which is why module 0's m=3 run reported exactly 3.00.
    k0 = (n - sum(s * s for s in sizes) / n) / (k - 1) if k > 1 else float(len(groups[0]))
    denom = msb + (k0 - 1) * msw
    if denom == 0:
        raise IccNotEstimable("no variance between or within clusters: the ICC is 0/0")
    icc = (msb - msw) / denom
    return {
        "status": "computed", "icc": icc, "k0": k0, "msb": msb, "msw": msw,
        "n_clusters": k, "n_observations": n, "grand_mean": grand,
    }


def design_effect(icc: float, k0: float) -> float:
    """`1 + (k0 - 1) * ICC`. Takes BOTH factors as arguments, always.

    There is deliberately no module-level design effect constant and no default k0. A
    caller must state which sampling structure it is asking about, which is the whole
    content of the k0 rule.
    """
    return 1.0 + (k0 - 1.0) * icc


# --- path 1: the paired arm contrast --------------------------------------------


def paired_contrast(control: list[dict], seeded: list[dict], outcome: str, *, seed: int) -> dict:
    """Within-persona difference between 2 arms that share a run seed.

    Asserts the cluster keys match BEFORE computing anything. An unmatched key means the
    2 arms are not the same individuals, so there is no pairing to contrast.
    """
    c = {cluster_key(r): float(r[outcome]) for r in control if r.get(outcome) not in (None, "")}
    s = {cluster_key(r): float(r[outcome]) for r in seeded if r.get(outcome) not in (None, "")}
    if set(c) != set(s):
        only_c, only_s = sorted(set(c) - set(s))[:3], sorted(set(s) - set(c))[:3]
        raise ClusterKeyMismatch(
            f"paired contrast refused: cluster keys differ. "
            f"{len(set(c) - set(s))} only in control (e.g. {only_c}), "
            f"{len(set(s) - set(c))} only in seeded (e.g. {only_s}). "
            "A paired contrast between arms of different run seeds is undefined by design."
        )
    keys = sorted(c)
    diffs = [s[k] - c[k] for k in keys]
    mean = statistics.fmean(diffs) if diffs else 0.0

    rng = random.Random(seed)
    boots = []
    for _ in range(BOOTSTRAP_RESAMPLES):
        pick = [diffs[rng.randrange(len(diffs))] for _ in range(len(diffs))]
        boots.append(statistics.fmean(pick))
    boots.sort()
    lo = boots[int(0.025 * len(boots))]
    hi = boots[int(0.975 * len(boots)) - 1]
    return {
        "estimator": "paired within-persona difference, persona bootstrap",
        "outcome": outcome, "n_personas": len(keys), "mean_difference": mean,
        "ci95": [lo, hi], "bootstrap_resamples": BOOTSTRAP_RESAMPLES, "seed": seed,
        # Stated rather than omitted so CAL-1 can assert it: the paired contrast takes NO
        # design effect. Differencing removes the between-persona component, which is the
        # component the ICC describes, so a high ICC helps this estimate.
        "design_effect": None,
        "design_effect_rationale": (
            "not applicable. Within-persona differencing removes the between-persona "
            "component; precision comes from resampling personas, not from inflating a "
            "variance by 1 + (k0 - 1) * ICC."
        ),
    }


# --- path 2: clustered rates ----------------------------------------------------


def clustered_rate(rows: list[dict], outcome: str, *, structure: str, icc: float, seed: int) -> dict:
    """A rate with a cluster bootstrap over the composite key, and the k0 of the stated
    sampling structure.

    `structure` is required and has no default. "within_arm" means each persona
    contributes 1 session, so k0 is 1.00 and the design effect is 1.00.
    "pooled_across_arms" means a persona recurs once per pooled arm, so k0 is the mean
    number of observations per persona and the design effect is real.
    """
    if structure not in ("within_arm", "pooled_across_arms"):
        raise ValueError(f"structure must be stated explicitly, got {structure!r}")
    groups: dict[str, list[float]] = {}
    for r in rows:
        if r.get(outcome) in (None, ""):
            continue
        groups.setdefault(cluster_key(r), []).append(float(r[outcome]))

    values = [x for g in groups.values() for x in g]
    rate = statistics.fmean(values) if values else 0.0
    # `icc` is the MEASURED ICC, supplied by the caller and required, with no default
    # (CAL-1: every path multiplies the SAME measured ICC by its OWN k0). This function
    # used to estimate an ICC from its own rows, which within one arm is not estimable
    # and was reported as a value; it no longer estimates one.

    if structure == "within_arm":
        k0 = 1.0
        note = ("sessions_per_persona is 1, so each persona contributes exactly 1 session "
                "to this arm. k0 is 1 and the design effect is 1.00, no inflation.")
    else:
        sizes = [len(g) for g in groups.values()]
        n = sum(sizes)
        k = len(sizes)
        k0 = (n - sum(s * s for s in sizes) / n) / (k - 1) if k > 1 else 1.0
        note = ("a persona recurs once per pooled arm, so k0 is the Fisher cluster-size "
                "term over the pooled observations and the design effect is real.")

    keys = sorted(groups)
    rng = random.Random(seed)
    boots = []
    for _ in range(BOOTSTRAP_RESAMPLES):
        pick = [groups[keys[rng.randrange(len(keys))]] for _ in range(len(keys))]
        flat = [x for g in pick for x in g]
        boots.append(statistics.fmean(flat) if flat else 0.0)
    boots.sort()
    return {
        "estimator": "clustered rate, cluster bootstrap over {run_seed}:{persona_id}",
        "outcome": outcome, "rate": rate, "n_clusters": len(keys), "n_observations": len(values),
        "ci95": [boots[int(0.025 * len(boots))], boots[int(0.975 * len(boots)) - 1]],
        "bootstrap_resamples": BOOTSTRAP_RESAMPLES, "seed": seed,
        "sampling_structure": structure, "icc": icc, "k0": k0,
        "design_effect": design_effect(icc, k0), "k0_rationale": note,
    }


def describe(result: dict) -> str:
    """Print the estimate WITH its icc and k0. CAL-1 asserts on this output."""
    if result.get("design_effect") is None:
        return (f"{result['outcome']}: {result['estimator']}\n"
                f"  estimate {result.get('mean_difference', result.get('rate')):.6f}  "
                f"ci95 [{result['ci95'][0]:.6f}, {result['ci95'][1]:.6f}]\n"
                f"  design effect: none. {result['design_effect_rationale']}")
    return (f"{result['outcome']}: {result['estimator']}\n"
            f"  estimate {result.get('rate', result.get('mean_difference')):.6f}  "
            f"ci95 [{result['ci95'][0]:.6f}, {result['ci95'][1]:.6f}]\n"
            f"  structure {result['sampling_structure']}  icc {result['icc']:.6f}  "
            f"k0 {result['k0']:.4f}  design effect {result['design_effect']:.6f}\n"
            f"  {result['k0_rationale']}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sessions", type=pathlib.Path, required=True)
    ap.add_argument("--outcome", default="rage_click_present")
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--icc", type=float, required=True, help="the MEASURED ICC; required, no default (CAL-1)")
    ap.add_argument("--out", type=pathlib.Path)
    args = ap.parse_args()
    rows = list(csv.DictReader(args.sessions.open()))
    by_arm: dict[str, list[dict]] = {}
    for r in rows:
        by_arm.setdefault(r.get("arm_id", "all"), []).append(r)

    out = {"outcome": args.outcome, "seed": args.seed, "within_arm": {}, "pooled": None}
    for arm, arows in sorted(by_arm.items()):
        res = clustered_rate(arows, args.outcome, structure="within_arm", icc=args.icc, seed=args.seed)
        out["within_arm"][arm] = res
        print(f"\n[{arm}] " + describe(res))
    if len(by_arm) > 1:
        res = clustered_rate(rows, args.outcome, structure="pooled_across_arms", icc=args.icc, seed=args.seed)
        out["pooled"] = res
        print("\n[pooled] " + describe(res))
    if args.out:
        args.out.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
