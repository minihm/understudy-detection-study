"""Per-session reach of every defect's site in module 0's coverage sessions, at zero engine spend.

    <engine>/.venv/bin/python -B tools/measure_site_reach.py \
        --out probes/site_reach_per_session.json

Founder ruling on docs/escalations/004 (2026-10-03): measure per-session reach of /saved
before the freeze, rather than assume it, because n for a defect is the number of
REACHING sessions its power needs, divided by reach. Same shape as the 0.25 ceiling error,
where a per-persona figure stood in for a per-session one.

Uses the study's own instrument, analysis/reach.py's reached_site, over module 0's retained
events (probes/coverage-run/storage-<pairing>/events.duckdb, opened read-only through
analysis/load_engine.py). Module 0 ran activation-default at 3 sessions per persona and
retention-default at 1. Reach is a per-SESSION rate either way, which is the unit the arms
consume at sessions_per_persona 1. Writes counts only, never session data.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

STUDY = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(STUDY / "analysis"))
from load_engine import load_sessions  # noqa: E402
from normalize import normalize_element, normalize_locus  # noqa: E402
from reach import reach_zero_by_construction, reached_site  # noqa: E402

# EXPOSURE, beside reach, for the 1 defect whose trigger and observation sit on different
# pages. silent_save_drop_venue is TRIGGERED by the venue page's Save (eid 8bda4ade) and
# OBSERVABLE only on /saved (its record's location and _comment). A session is exposed
# when it Saves on a venue page and visits /saved afterwards. Its route-level reach
# (visited /saved) counts sessions the defect never touched.
EXPOSURE = {"silent_save_drop_venue": {"trigger_url": "/venues/<id>", "trigger_element": "8bda4ade",
                                       "observe_url": "/saved"}}


def exposed(evs: list[dict], rule: dict) -> tuple[bool, bool]:
    """(triggered, triggered then observed)."""
    for i, e in enumerate(evs):
        if e.get("kind") not in ("decision", "click"):
            continue
        if normalize_locus(e.get("url_pattern", "")) != rule["trigger_url"]:
            continue
        if normalize_element(str(e.get("eid", ""))) != rule["trigger_element"]:
            continue
        later = any(x.get("kind") == "ptext" and normalize_locus(x.get("url_pattern", "")) == rule["observe_url"]
                    for x in evs[i + 1:])
        return True, later
    return False, False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=pathlib.Path, required=True)
    a = ap.parse_args()
    defects = json.loads((STUDY / "design" / "defect_set.candidate.json").read_text())["defects"]
    pairings = sorted({p for d in defects for p in d["pairings"]})
    out = {"_written_by": "tools/measure_site_reach.py", "_instrument": "analysis/reach.py reached_site",
           "pairings": {}}
    for pairing in pairings:
        db = STUDY / "probes" / "coverage-run" / f"storage-{pairing}" / "events.duckdb"
        run_id, _app, sessions, n_term = load_sessions(db)
        rows = {}
        for d in defects:
            if pairing not in d["pairings"]:
                continue
            r = [reached_site(evs, d) for evs in sessions.values()]
            rows[d["defect_id"]] = {"url_path": d["location"]["url_path"], "element": d["location"]["element"],
                                    "reached": sum(r), "sessions": len(r), "rate": round(sum(r) / len(r), 4),
                                    "reach_zero_by_construction_in_arms": reach_zero_by_construction(d)}
            if d["defect_id"] in EXPOSURE:
                ex = [exposed(evs, EXPOSURE[d["defect_id"]]) for evs in sessions.values()]
                rows[d["defect_id"]]["exposure"] = {**EXPOSURE[d["defect_id"]],
                                                   "triggered": sum(t for t, _ in ex),
                                                   "triggered_then_observed": sum(o for _, o in ex),
                                                   "sessions": len(ex)}
        out["pairings"][pairing] = {"run_id": run_id, "n_sessions": len(sessions),
                                    "n_terminal": n_term, "defects": rows}
        for did, v in rows.items():
            print(f"{pairing:26s} {did:30s} {v['reached']:3d}/{v['sessions']:<3d} {v['rate']:.3f}")
            if "exposure" in v:
                x = v["exposure"]
                print(f"{'':26s} {'  exposure':30s} triggered {x['triggered']}, then observed "
                      f"{x['triggered_then_observed']} of {x['sessions']}")
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
