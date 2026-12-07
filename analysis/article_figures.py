"""The article's 2 figures, and the data files they are drawn from.

    .venv/bin/python -B analysis/article_figures.py

Presentation only. Each figure is drawn from a committed CSV this script writes, and
analysis/verify_report_figures.py recomputes both CSVs from their sources:
  results/fig_archetype.csv  <- results/per_archetype_detection.csv
  results/fig_timeline.csv   <- results/instances.json + results/commit_record.json (commit times)
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import pathlib
import subprocess
import textwrap

S = pathlib.Path(__file__).resolve().parent.parent
R = S / "results"
POPS = ("control", "rs_reseed_1", "rs_reseed_2", "rs_mix")
POPNAME = {"control": "module 7", "rs_reseed_1": "reseed 1", "rs_reseed_2": "reseed 2", "rs_mix": "archetype mix"}
ARCHS = ("confident_power_user", "first_time_novice", "low_tech_literacy_user", "skeptical_evaluator")


def commit_time(repo, commit):
    # Release (2026-12-07): commit times come from results/commit_record.json, copied from the private development
    # repositories, since the release repository has 1 commit and the other repositories' histories are private.
    t = json.loads((R / "commit_record.json").read_text())["commits"][repo][commit]["committer_time"]
    return dt.datetime.fromisoformat(t).astimezone(dt.timezone.utc)


def archetype_rows():
    src = [r for r in csv.DictReader((R / "per_archetype_detection.csv").open())
           if r["defect_id"] == "dead_control_home_chip_10" and r["pairing_id"] == "activation-default"]
    out = []
    for a in ARCHS:
        for p in POPS:
            r = next((x for x in src if x["population"] == p and x["archetype"] == a), None)
            out.append({"archetype": a, "population": p, "detected": r["rage_on_chip"] if r else "",
                        "n_sessions": r["n_sessions"] if r else "", "in_population": int(r is not None)})
    return out


def timeline_rows():
    d = json.loads((R / "instances.json").read_text())
    close = {k: commit_time(v["repo"], v["commit"]) for k, v in d["study_close"].items()}
    out = []
    for i in d["instances"]:
        t = commit_time(i["found_repo"], i["found_commit"])
        c = close[str(i["piece"])]
        days = (t - c).total_seconds() / 86400
        out.append({"piece": i["piece"], "id": i["id"], "layer": i["layer"], "name": i["name"], "found_commit": i["found_commit"],
                    "found_utc": t.isoformat(), "close_utc": c.isoformat(), "days_from_close": f"{days:.2f}",
                    "when": "after the study passed its own checks" if days > 0 else "during the study"})
    return out


def write_csv(path, rows):
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def draw():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    SURF, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
    COL = {"control": "#2a78d6", "rs_reseed_1": "#eb6834", "rs_reseed_2": "#1baf7a", "rs_mix": "#eda100"}
    plt.rcParams.update({"font.size": 10, "axes.edgecolor": INK2, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
                         "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": SURF, "axes.facecolor": SURF,
                         "savefig.facecolor": SURF})
    OUT = R / "charts"

    rows = list(csv.DictReader((R / "fig_archetype.csv").open()))
    fig, axes = plt.subplots(1, 4, figsize=(11, 3.9), sharey=True)
    for ax, a in zip(axes, ARCHS):
        for k, p in enumerate(POPS):
            r = next(x for x in rows if x["archetype"] == a and x["population"] == p)
            if r["in_population"] == "1":
                det, n = int(r["detected"]), int(r["n_sessions"])
                ax.bar(k, det / n, width=0.7, color=COL[p], edgecolor=SURF, linewidth=2)
                ax.text(k, det / n + 0.03, f"{det}/{n}", ha="center", va="bottom", color=INK2, fontsize=9)
            else:
                ax.text(k, 0.04, "not in\npopulation", ha="center", va="bottom", color=INK2, fontsize=7.5)
        ax.set_xticks(range(len(POPS)), [POPNAME[p].replace(" ", "\n") for p in POPS], fontsize=8)
        ax.set_title(a.replace("_", " "), color=INK, fontsize=10, loc="left")
        ax.set_ylim(0, 1.15)
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("sessions with a rage click on the chip")
    fig.suptitle("The dead chip, by archetype: the first run's shortfall is mostly one archetype", x=0.01, y=0.985, ha="left", color=INK, fontsize=12, fontweight="bold")
    fig.text(0.01, 0.865, textwrap.fill("Dead chip at dose 1.00, activation-default. Each run's decision cache is keyed by archetype, so sessions within an archetype are coupled. Every session reached the chip.", 150), color=INK2, fontsize=9)
    fig.tight_layout(rect=(0, 0, 1, 0.84))
    fig.savefig(OUT / "article_archetypes.png", dpi=150)
    plt.close(fig)

    t = list(csv.DictReader((R / "fig_timeline.csv").open()))
    MARK = {"engine": "o", "study": "s", "analysis": "D"}
    LAY = {"engine": "system under study", "study": "study apparatus", "analysis": "study analysis"}
    fig, ax = plt.subplots(figsize=(11, 4.8))
    ypos = {2: 1.0, 1: 0.0}
    seen = set()
    groups = {}
    for r in t:
        k = (int(r["piece"]), r["layer"], round(float(r["days_from_close"]), 0))
        groups.setdefault(k, []).append(r)
    for (piece, layer, _), g in groups.items():
        x = sum(float(r["days_from_close"]) for r in g) / len(g)
        y = ypos[piece] + {"engine": 0.16, "study": 0.0, "analysis": -0.16}[layer]
        ax.scatter(x, y, s=60 + 25 * (len(g) - 1), marker=MARK[layer], color="#2a78d6" if x <= 0 else "#eb6834", edgecolor=SURF, linewidth=1.2, zorder=3)
        if len(g) > 1:
            ax.annotate(f"{len(g)}", (x, y), xytext=(8, 4), textcoords="offset points", color=INK2, fontsize=9)
    ax.axvline(0, color=INK2, linewidth=1, linestyle=(0, (4, 3)))
    ax.text(0.2, 1.42, "study passed its own checks", color=INK2, fontsize=9)
    ax.set_yticks([0, 1], ["synthetic-user platform", "retrieval engine"])
    ax.set_ylim(-0.5, 1.55)
    ax.set_xlabel("days from the study passing its own checks (negative: found during the study)")
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    n_after = sum(float(r["days_from_close"]) > 0 for r in t)
    h, l = ax.get_legend_handles_labels()
    ax.legend([plt.Line2D([], [], marker=MARK[k], color=INK2, linestyle="") for k in ("engine", "study", "analysis")],
              [LAY[k] for k in ("engine", "study", "analysis")], frameon=False, loc="lower left", fontsize=9)
    ax.set_title("When each instance was found, relative to its study's close", loc="left", color=INK, fontsize=12, fontweight="bold", pad=30)
    ax.text(0, 1.02, textwrap.fill(f"{len(t)} instances with committed sources. Blue: found during the study. Orange: found after it had passed its own checks ({n_after} of {len(t)}, all in the synthetic-user study's analysis layer, found by an outside audit).", 140),
            transform=ax.transAxes, color=INK2, fontsize=9, va="bottom")
    fig.tight_layout()
    fig.savefig(OUT / "article_timeline.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    write_csv(R / "fig_archetype.csv", archetype_rows())
    write_csv(R / "fig_timeline.csv", timeline_rows())
    draw()
    print("article figures written")
