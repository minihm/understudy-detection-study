"""Two power functions, both fully parameterized. Module 6 supplies the closing values.

    python3 analysis/power.py --mode clustered-rate --p0 0.0 --p1 0.4 --icc 0.555 --k0 1.0
    python3 analysis/power.py --mode paired --delta 0.3 --sd 0.5 --rho 0.555

NEITHER FUNCTION HAS A DEFAULT ICC OR k0, and that is deliberate. A default would let a
caller inherit one sampling structure's design effect into another, which is exactly the
error assertion CAL-1 exists to catch. Both factors are required arguments and both are
echoed in the result.
"""

from __future__ import annotations

import argparse
import json
import math
import sys

Z_ALPHA_TWO_SIDED = {0.05: 1.959963984540054, 0.01: 2.5758293035489004}
Z_POWER = {0.80: 0.8416212335729143, 0.90: 1.2815515655446004}


def clustered_rate_n(p0: float, p1: float, icc: float, k0: float, *,
                     alpha: float = 0.05, power: float = 0.80) -> dict:
    """Sessions needed per arm to detect p1 against p0 under clustering.

    The design effect is computed from the icc and k0 the CALLER supplies, and both are
    returned so the pairing is inspectable rather than implied.
    """
    if p1 == p0:
        raise ValueError("p1 must differ from p0")
    za, zb = Z_ALPHA_TWO_SIDED[alpha], Z_POWER[power]
    pbar = (p0 + p1) / 2
    n_iid = ((za * math.sqrt(2 * pbar * (1 - pbar)) + zb * math.sqrt(
        p0 * (1 - p0) + p1 * (1 - p1))) ** 2) / ((p1 - p0) ** 2)
    deff = 1.0 + (k0 - 1.0) * icc
    return {
        "mode": "clustered_rate", "p0": p0, "p1": p1, "alpha": alpha, "power": power,
        "n_sessions_per_arm_iid": math.ceil(n_iid),
        "icc": icc, "k0": k0, "design_effect": deff,
        "n_sessions_per_arm": math.ceil(n_iid * deff),
        "_note": ("design_effect is 1 + (k0 - 1) * icc with the caller's own k0. At k0 1.0 "
                  "it is 1.0 and this reduces to the independent-sample size, which is the "
                  "correct answer for a within-arm rate at 1 session per persona."),
    }


def paired_contrast_n(delta: float, sd: float, rho: float, *,
                      alpha: float = 0.05, power: float = 0.80) -> dict:
    """Personas needed to detect a within-persona difference of `delta`.

    Takes no design effect. The paired difference's variance is 2*sd^2*(1 - rho), so a
    HIGHER within-persona correlation makes this estimate MORE precise, which is the
    opposite of how a design effect works and the reason the two paths are separate
    functions rather than one with a flag.
    """
    za, zb = Z_ALPHA_TWO_SIDED[alpha], Z_POWER[power]
    var_diff = 2.0 * (sd ** 2) * (1.0 - rho)
    n = ((za + zb) ** 2) * var_diff / (delta ** 2)
    return {
        "mode": "paired_contrast", "delta": delta, "sd": sd, "rho": rho,
        "alpha": alpha, "power": power,
        "variance_of_difference": var_diff,
        "n_personas": math.ceil(n),
        "design_effect": None,
        "_note": ("no design effect applies. Differencing removes the between-persona "
                  "component, so a higher rho REDUCES the variance of the difference and "
                  "increases precision."),
    }


def power_at_n(n: int, p0: float, p1: float, icc: float, k0: float, *, alpha: float = 0.05) -> dict:
    """Inverse mode: power achieved at a given n."""
    za = Z_ALPHA_TWO_SIDED[alpha]
    deff = 1.0 + (k0 - 1.0) * icc
    n_eff = n / deff
    se = math.sqrt(p0 * (1 - p0) / n_eff + p1 * (1 - p1) / n_eff)
    if se == 0:
        return {"power": 1.0, "icc": icc, "k0": k0, "design_effect": deff}
    z = abs(p1 - p0) / se - za
    return {
        "power": 0.5 * (1 + math.erf(z / math.sqrt(2))), "n_sessions": n,
        "n_effective": n_eff, "icc": icc, "k0": k0, "design_effect": deff,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["clustered-rate", "paired", "power-at-n"], required=True)
    for f in ("p0", "p1", "icc", "k0", "delta", "sd", "rho"):
        ap.add_argument(f"--{f}", type=float)
    ap.add_argument("--n", type=int)
    a = ap.parse_args()
    if a.mode == "clustered-rate":
        r = clustered_rate_n(a.p0, a.p1, a.icc, a.k0)
    elif a.mode == "paired":
        r = paired_contrast_n(a.delta, a.sd, a.rho)
    else:
        r = power_at_n(a.n, a.p0, a.p1, a.icc, a.k0)
    print(json.dumps(r, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
