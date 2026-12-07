"""The write-up's figures, in the house style. Every plotted number is recomputed from
committed sources, written to report/figures/figure_data.json, and rendered to SVG.

    .venv/bin/python -B analysis/house_figures.py

Style (piece three's figures/make_figures.py): house tokens by CSS variable name, with
fallbacks for standalone viewing; one hue; at most one emphasized mark per figure
(var(--accent)); var(--font-mono) for all text; recessive grid; one axis; selective
direct labels; a native <title> hover on every data mark.

analysis/verify_report_figures.py recomputes the data and re-renders each SVG, and fails
if a committed file differs.
"""
from __future__ import annotations

import csv
import json
import pathlib
import sys
from xml.sax.saxutils import escape

S = pathlib.Path(__file__).resolve().parent.parent
R = S / "results"
OUT = S / "report/figures"
DATA = OUT / "figure_data.json"

STYLE = """<style>
  .ink { fill: var(--ink, #1d1c1a); }
  .muted { fill: var(--ink-muted, #55524c); }
  .accent { fill: var(--accent, #8e3041); }
  .linefill { fill: var(--line, #dfddd7); }
  .nofill { fill: none; }
  .stroke-ink { stroke: var(--ink, #1d1c1a); }
  .stroke-muted { stroke: var(--ink-muted, #55524c); }
  .stroke-line { stroke: var(--line, #dfddd7); }
  .stroke-accent { stroke: var(--accent, #8e3041); }
  .grid { stroke: var(--line, #dfddd7); stroke-width: 1; }
  .axis { stroke: var(--ink-muted, #55524c); stroke-width: 1; }
  text { font-family: var(--font-mono, ui-monospace, SFMono-Regular, Menlo, monospace); font-size: 12px; }
  .tick { font-size: 11px; }
  .value { font-size: 11px; }
</style>"""


def text_box(x, y, s, size, anchor="start", dx=0):
    """The box a mono label occupies, at 0.6em per character: (x0, y0, x1, y1)."""
    w = len(s) * 0.6 * size
    x0 = x + dx - {"start": 0, "middle": w / 2, "end": w}[anchor]
    return (x0, y - 0.8 * size, x0 + w, y + 0.2 * size)


def vline(cls, x, y0, y1, boxes, extra=""):
    """A vertical line from y0 to y1, split so it passes no label in boxes (3px clear)."""
    cuts = sorted((b[1] - 3, b[3] + 3) for b in boxes if b[0] - 3 <= x <= b[2] + 3 and b[1] - 3 < y1 and b[3] + 3 > y0)
    out, y = [], y0
    for a, b in cuts:
        if a > y:
            out.append(f'<line class="{cls}" x1="{x:.1f}" y1="{y:g}" x2="{x:.1f}" y2="{a:g}"{extra}/>')
        y = max(y, b)
    if y < y1:
        out.append(f'<line class="{cls}" x1="{x:.1f}" y1="{y:g}" x2="{x:.1f}" y2="{y1:g}"{extra}/>')
    return out


def rows(name):
    return list(csv.DictReader((R / name).open()))


def compute() -> dict:
    ss = rows("sessions.csv")
    f1 = rows("f1_qualified_verdicts.csv")
    ceil = json.loads((S / "freeze/defect_set.json").read_text())["_predicted_detection_ceiling"]["per_session_correction_2026_10_03"]["ceiling_by_dose_per_session"]
    det = []
    for d, dose in (("dead_control_home_chip_05", "0.50"), ("dead_control_home_chip_10", "1.00")):
        for p, mode in (("activation-default", "activation"), ("retention-default", "retention")):
            x = [r for r in ss if r["population"] == "control" and r["arm_id"] == d and r["pairing_id"] == p]
            reached = sum(int(r["reached_chip"]) for r in x)
            caught = sum(int(r["rage_on_chip"]) for r in x)
            det.append({"dose": dose, "mode": mode, "sessions": len(x), "reached": reached, "caught": caught,
                        "qualifying": sum(1 for r in x if int(r["max_chip_run"]) >= 3),
                        "observed": round(caught / reached, 4) if reached else None, "ceiling": ceil[dose][p]})
    surv = []
    for d, name in (("dead_control_home_chip_05", "dead chip 0.50"), ("dead_control_home_chip_10", "dead chip 1.00"),
                    ("server_error_saved_route", "server error /saved"), ("entry_removal_saved_total", "entry removal, total")):
        cells = []
        for p in ("control", "rs_reseed_1", "rs_reseed_2", "rs_mix"):
            r = next(x for x in f1 if x["population"] == p and x["defect_id"] == d and x["pairing_id"] == "activation-default")
            st = "element" if r["f1_status"].startswith("stands") else "page" if r["f1_status"].startswith("qualified") else "miss"
            cells.append({"population": p, "status": st})
        surv.append({"defect": d, "label": name, "cells": cells})
    tl = [{"piece": int(r["piece"]), "id": r["id"], "layer": r["layer"], "days": float(r["days_from_close"])} for r in rows("fig_timeline.csv")]
    return {"source": "results/sessions.csv, results/f1_qualified_verdicts.csv, freeze/defect_set.json, results/fig_timeline.csv",
            "detection": det, "survival": surv, "timeline": tl}


def svg(w, h, title, desc, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="t d">\n'
            f'<title id="t">{escape(title)}</title><desc id="d">{escape(desc)}</desc>\n{STYLE}\n' + "\n".join(body) + "\n</svg>\n")


def fig1(d):
    x0, x1, top, step = 230, 720, 34, 46
    X = lambda v: x0 + (x1 - x0) * v
    b, labels = [], []
    for i, r in enumerate(d["detection"]):
        y, obs = top + i * step, r["observed"] or 0.0
        labels.append(text_box(X(obs), y - 10, f'{r["caught"]} of {r["reached"]}', 11, "start" if obs < 0.1 else "middle", 4 if obs < 0.1 else 0))
        if r["ceiling"] < 0.99:
            labels.append(text_box(X(r["ceiling"]) + 9, y + 4, f'ceiling {r["ceiling"]:.3f}', 11))
    for t in (0, 0.25, 0.5, 0.75, 1.0):
        b += vline("grid", X(t), 18, top + 4 * step - 12, labels)
        b.append(f'<text class="tick muted" x="{X(t):.1f}" y="{top + 4 * step + 4}" text-anchor="middle">{t:.2f}</text>')
    b.append(f'<text class="tick muted" x="{(x0 + x1) / 2:.1f}" y="{top + 4 * step + 22}" text-anchor="middle">share of sessions that reached the chip and were caught</text>')
    for i, r in enumerate(d["detection"]):
        y = top + i * step
        obs = r["observed"] or 0.0
        emph = r["dose"] == "0.50" and r["mode"] == "activation"
        b.append(f'<text class="ink" x="{x0 - 14}" y="{y + 4}" text-anchor="end">{r["dose"]}, {r["mode"]}</text>')
        b.append(f'<g class="mark"><line class="{"stroke-accent" if emph else "stroke-line"}" stroke-width="{3 if emph else 2}" x1="{X(obs):.1f}" y1="{y}" x2="{X(r["ceiling"]):.1f}" y2="{y}"/>')
        b.append(f'<circle class="nofill stroke-muted" stroke-width="1.5" cx="{X(r["ceiling"]):.1f}" cy="{y}" r="5"><title>predicted ceiling {r["ceiling"]:.3f}</title></circle>')
        b.append(f'<circle class="{"accent" if emph else "ink"}" cx="{X(obs):.1f}" cy="{y}" r="5"><title>observed {r["caught"]} of {r["reached"]} that reached the chip</title></circle></g>')
        b.append(f'<text class="value muted" x="{X(obs):.1f}" y="{y - 10}" text-anchor="{"start" if obs < 0.1 else "middle"}" dx="{4 if obs < 0.1 else 0}">{r["caught"]} of {r["reached"]}</text>')
        if r["ceiling"] < 0.99:
            b.append(f'<text class="value muted" x="{X(r["ceiling"]) + 9:.1f}" y="{y + 4}">ceiling {r["ceiling"]:.3f}</text>')
    return svg(740, top + 4 * step + 32, "Dead-chip detection by dose and interaction mode, against the predicted ceiling",
               "Dot chart, module 7 population. Filled dots: observed share caught of sessions that reached the chip. Open circles: the frozen per-session ceiling. "
               + "; ".join(f'{r["dose"]} {r["mode"]}: {r["caught"]} of {r["reached"]}, ceiling {r["ceiling"]:.3f}' for r in d["detection"]), b)


def fig2(d):
    x0, top, cw, ch = 176, 40, 140, 40
    pops = ("module 7", "reseed 1", "reseed 2", "archetype mix")
    lab = {"element": "hit, element", "page": "hit, page signal", "miss": "miss"}
    b = [f'<text class="tick muted" x="{x0 + k * cw + cw / 2:.1f}" y="{top - 12}" text-anchor="middle">{p}</text>' for k, p in enumerate(pops)]
    for i, row in enumerate(d["survival"]):
        y = top + i * ch
        b.append(f'<text class="ink" x="{x0 - 12}" y="{y + ch / 2 + 4:.1f}" text-anchor="end">{escape(row["label"])}</text>')
        for k, c in enumerate(row["cells"]):
            x = x0 + k * cw
            emph = row["defect"] == "dead_control_home_chip_05" and c["population"] == "control"
            cls = {"element": "ink", "page": "linefill", "miss": "nofill"}[c["status"]]
            stroke = "" if c["status"] != "miss" else ' class="nofill stroke-line" stroke-width="1"'
            if emph:
                stroke = ' class="nofill stroke-accent" stroke-width="2"'
            rect = (f'<rect x="{x + 3}" y="{y + 3}" width="{cw - 6}" height="{ch - 6}"' + (stroke if stroke else f' class="{cls}"') +
                    f'><title>{escape(row["label"])}, {pops[k]}: {lab[c["status"]]}</title></rect>')
            b.append(rect)
            txt = "ink" if emph else "muted" if c["status"] in ("miss", "page") else "linefill"
            b.append(f'<text class="value {txt}" x="{x + cw / 2:.1f}" y="{y + ch / 2 + 4:.1f}" text-anchor="middle">{lab[c["status"]]}</text>')
    return svg(x0 + 4 * cw + 10, top + 4 * ch + 12, "Resampling survival by defect, activation-default",
               "Grid. Dark cells: hits on the element-level rage-click signal. Light cells: hits on a page-level signal that also fired without its defect. Empty cells: misses. "
               "The emphasized cell is the half-dead chip's module 7 hit, resting on 1 session, which no resampled population reproduced.", b)


def fig3(d):
    x0, x1, lo, hi = 230, 720, -24, 2
    X = lambda v: x0 + (x1 - x0) * (v - lo) / (hi - lo)
    ys = {2: 50, 1: 110}
    n_after = sum(1 for r in d["timeline"] if r["days"] > 0)
    note = text_box(X(0) - 6, ys[1] + 26, f"{n_after} found by the audit", 11, "end")
    b = []
    for t in (-20, -15, -10, -5, 0):
        b += vline("grid", X(t), 24, 136, [note])
        b.append(f'<text class="tick muted" x="{X(t):.1f}" y="152" text-anchor="middle">{t}</text>')
    b.append(f'<text class="tick muted" x="{(x0 + x1) / 2:.1f}" y="170" text-anchor="middle">days from the study passing its own checks</text>')
    b.append(f'<line class="axis" x1="{X(0):.1f}" y1="18" x2="{X(0):.1f}" y2="140" stroke-dasharray="4 3"/>')
    for piece, name in ((2, "retrieval engine"), (1, "synthetic-user platform")):
        b.append(f'<text class="ink" x="{x0 - 14}" y="{ys[piece] + 4}" text-anchor="end">{name}</text>')
    groups = {}
    for r in d["timeline"]:
        groups.setdefault((r["piece"], round(r["days"], 0)), []).append(r)
    for (piece, _), g in sorted(groups.items()):
        x = sum(r["days"] for r in g) / len(g)
        after = x > 0
        rad = 5 + 1.5 * (len(g) - 1)
        b.append(f'<circle class="{"accent" if after else "ink"}" cx="{X(x):.1f}" cy="{ys[piece]}" r="{rad:.1f}"><title>{len(g)} instance(s) found {abs(x):.1f} days {"after" if after else "before"} the close: {", ".join(r["id"] for r in g)}</title></circle>')
        if len(g) > 1:
            b.append(f'<text class="value muted" x="{X(x):.1f}" y="{ys[piece] - rad - 5:.1f}" text-anchor="middle">{len(g)}</text>')
    b.append(f'<text class="value muted" x="{X(0) - 6:.1f}" y="{ys[1] + 26}" text-anchor="end">{n_after} found by the audit</text>')
    return svg(740, 180, "When each instance was found, relative to its study's close",
               f'Strip chart of {len(d["timeline"])} instances with committed sources, by days from the study passing its own checks. '
               f'{n_after} were found after, all in the synthetic-user study, by an outside audit.', b)


def render(d):
    return {"fig1_detection_vs_ceiling.svg": fig1(d), "fig2_survival_grid.svg": fig2(d), "fig3_found_during_after.svg": fig3(d)}


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    d = compute()
    DATA.write_text(json.dumps(d, indent=2) + "\n")
    for name, text in render(d).items():
        (OUT / name).write_text(text)
    print("3 figures ->", OUT)
