"""Module 9 charts. Presentation only: reads results/*.csv and computes nothing but
power.power_at_n over a range of n for the power curve, at the rates power_curve.csv records.

    .venv/bin/python -B analysis/charts.py
"""
from __future__ import annotations

import csv
import json
import pathlib
import sys
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

S = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(S / "analysis"))
import power  # noqa: E402

R = S / "results"
OUT = R / "charts"
OUT.mkdir(exist_ok=True)
SURF, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
SERIES = {"control": "#2a78d6", "rs_reseed_1": "#eb6834", "rs_reseed_2": "#1baf7a", "rs_mix": "#eda100"}
MARK = {"control": "o", "rs_reseed_1": "s", "rs_reseed_2": "D", "rs_mix": "^"}
LABEL = {"control": "module 7 population", "rs_reseed_1": "reseed 1", "rs_reseed_2": "reseed 2", "rs_mix": "archetype mix"}
HIT, MISS = "#2a78d6", "#f0efec"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": INK2, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF})


def rows(name):
    return list(csv.DictReader((R / name).open()))


def style(ax, title, sub):
    sub = textwrap.fill(sub, 95)
    ax.set_title(title, loc="left", color=INK, fontsize=12, fontweight="bold", pad=10 + 13 * (sub.count("\n") + 1))
    ax.text(0, 1.02, sub, transform=ax.transAxes, color=INK2, fontsize=9, va="bottom")
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


# 1. per-session detection rate against dose (rage_click on the chip, activation-default)
t = [r for r in rows("tpr_by_dose.csv") if r["quantity"] == "a_per_session_rage_click" and r["pairing_id"] == "activation-default"]
fig, ax = plt.subplots(figsize=(7.5, 4.6))
offs = {"control": -0.06, "rs_reseed_1": -0.02, "rs_reseed_2": 0.02, "rs_mix": 0.06}
for pop in SERIES:
    pts = sorted((float(r["dose"]), float(r["rate"]), float(r["ci95_lo"]), float(r["ci95_hi"])) for r in t if r["population"] == pop)
    xs = [p[0] + offs[pop] for p in pts]
    ax.errorbar(xs, [p[1] for p in pts], yerr=[[p[1] - p[2] for p in pts], [p[3] - p[1] for p in pts]], fmt=MARK[pop], ms=8,
                color=SERIES[pop], ecolor=SERIES[pop], elinewidth=2, capsize=0, label=LABEL[pop], mec=SURF, mew=1.5)
ax.set_xticks([0.5, 1.0], ["0.50\n(chip dead on half of clicks)", "1.00\n(chip dead on every click)"])
ax.set_xlim(0.3, 1.2)
ax.set_ylim(-0.03, 1.05)
ax.set_ylabel("sessions detected (rage click on the chip)")
ax.legend(frameon=False, loc="upper left", fontsize=9)
for r in t:
    if r["population"] == "control":
        ax.annotate(f"{int(r['detected'])}/{r['n_sessions']}", (float(r["dose"]) - 0.06, float(r["rate"])), xytext=(-30, 0),
                    textcoords="offset points", color=INK2, fontsize=9, va="center")
style(ax, "Detection rate against dose", "Per-session TPR, activation-default, 95% persona-bootstrap interval (seed 20261006) that does not account for archetype coupling through the decision cache. Retention-default: 0 of 10 sessions that reached the chip at dose 1.00, 0 of 17 at 0.50.")
fig.tight_layout()
fig.savefig(OUT / "tpr_by_dose.png", dpi=150)
plt.close(fig)

# 2. power curve
pc = [r for r in rows("power_curve.csv") if r["pairing_id"] == "activation-default" and r["achieved_power_at_frozen_n"]]
fig, ax = plt.subplots(figsize=(7.5, 4.6))
ns = list(range(2, 201))
for r, col in zip(pc, ("#2a78d6", "#eb6834")):
    p0, p1, icc = float(r["p0_control"]), float(r["p1_realized"]), float(r["icc"])
    pw = [power.power_at_n(n, p0, p1, icc, 1.0)["power"] for n in ns]
    ax.plot(ns, pw, color=col, linewidth=2)
    n80 = int(r["sessions_to_80pct"])
    ax.annotate(f"dose {r['dose']}: p1 {p1:.2f}, 80% at n {n80}", (min(n80, 195), 0.8), xytext=(6, -16 if col == "#2a78d6" else 8),
                textcoords="offset points", color=INK2, fontsize=9)
ax.axhline(0.8, color=INK2, linewidth=1, linestyle=(0, (4, 3)))
ax.axvline(19, color=INK2, linewidth=1, linestyle=(0, (1, 3)))
ax.text(20, 0.03, "frozen n 19", color=INK2, fontsize=9)
ax.set_xlabel("sessions per arm")
ax.set_ylabel("power")
ax.set_ylim(0, 1.02)
style(ax, "Sessions needed to detect the dead chip", "power.py at the realized per-session rates, ICC 0.555, k0 1 (1 session per persona), activation-default")
fig.tight_layout()
fig.savefig(OUT / "power_curve.png", dpi=150)
plt.close(fig)

# 3. false positives per seeded arm, beside the sealed baseline size
f = rows("fpr_control.csv")
fp = [r for r in f if r["row"] == "seeded_arm_false_positives"]
base = [r for r in f if r["row"].startswith("baseline")]
defects = ["dead_control_home_chip_05", "dead_control_home_chip_10", "server_error_saved_route", "entry_removal_saved_total"]
short = {"dead_control_home_chip_05": "dead chip 0.50", "dead_control_home_chip_10": "dead chip 1.00",
         "server_error_saved_route": "server error /saved", "entry_removal_saved_total": "entry removal total"}
wrapped = {k: v.replace(" ", "\n", 1) for k, v in short.items()}
fig, ax = plt.subplots(figsize=(8.5, 4.6))
w = 0.19
for i, pop in enumerate(SERIES):
    vals = []
    for d in defects:
        arm = d if pop == "control" else f"{d}__{pop}"
        vals.append(sum(int(r["n_false_positives"]) for r in fp if r["population"] == pop and r["arm_id"] == arm and r["pairing_id"] == "activation-default"))
    xs = [j + (i - 1.5) * (w + 0.02) for j in range(len(defects))]
    bars = ax.bar(xs, vals, width=w, color=SERIES[pop], label=LABEL[pop], edgecolor=SURF, linewidth=2)
    for x, v in zip(xs, vals):
        ax.text(x, v + 0.05, str(v), ha="center", va="bottom", color=INK2, fontsize=8)
ax.set_xticks(range(len(defects)), [wrapped[d] for d in defects])
ax.set_ylabel("false positives in the seeded run")
ax.legend(frameon=False, ncol=4, loc="upper left", fontsize=9)
ax.set_ylim(0, max(int(r["n_false_positives"]) for r in fp) + 1.5)
bsz = {r["population"]: r["n_false_positives"] for r in base if r["pairing_id"] == "activation-default"}
style(ax, "False positives in seeded arms, activation-default",
      "Against each population's own sealed baseline (sizes " + ", ".join(f"{LABEL[p]} {bsz[p]}" for p in SERIES) + "). Control-arm FPR is 0 by construction.")
fig.tight_layout()
fig.savefig(OUT / "fpr_control.png", dpi=150)
plt.close(fig)

# 4. resampling survival grid
sv = rows("resampling_survival.csv")
summ = json.loads((R / "resampling_survival_summary.json").read_text())
cols = [("module_7_verdict", "module 7"), ("rs_reseed_1", "reseed 1"), ("rs_reseed_2", "reseed 2"), ("rs_mix", "archetype mix")]
order = [d for d in defects if any(r["defect_id"] == d for r in sv)] + ["entry_removal_saved_partial"]
fig, ax = plt.subplots(figsize=(7.5, 3.9))
for yi, d in enumerate(order):
    r = next(x for x in sv if x["defect_id"] == d)
    for xi, (k, _) in enumerate(cols):
        v = r[k]
        hit = v == "hit"
        ax.add_patch(plt.Rectangle((xi + 0.04, yi + 0.06), 0.92, 0.88, color=HIT if hit else MISS, linewidth=0))
        txt = {"hit": "hit", "miss": "miss", "near_miss_wrong_type": "near miss"}.get(v, "not run")
        ax.text(xi + 0.5, yi + 0.5, txt, ha="center", va="center", color="#ffffff" if hit else INK2, fontsize=9, fontweight="bold" if hit else None)
ax.set_xlim(0, len(cols))
ax.set_ylim(len(order), 0)
ax.set_xticks([i + 0.5 for i in range(len(cols))], [c[1] for c in cols])
ax.set_yticks([i + 0.5 for i in range(len(order))], [short.get(d, "entry removal partial") for d in order])
ax.tick_params(length=0)
for s in ax.spines.values():
    s.set_visible(False)
_sub = textwrap.fill(f"{summ['survived_arm_level']} of {summ['tests']} survivals of the {len(summ['baseline_hits'])} module 7 hits ({summ['survival_share']:.0%}). "
        "Only the dead-chip hits stand on an element-level signal; entry removal and the mix server-error hit rest on page-level signals that also fired without their defect, each on 1 run.", 80)
ax.set_title("Resampling survival, activation-default", loc="left", color=INK, fontsize=12, fontweight="bold", pad=48)
ax.text(0, 1.03, _sub, transform=ax.transAxes, color=INK2, fontsize=8.5, va="bottom")
fig.tight_layout()
fig.savefig(OUT / "resampling_survival.png", dpi=150)
plt.close(fig)
print("4 charts ->", OUT)
