"""Probe 1 plus the historical heterogeneity output.

Spec: specs/00-probes.md, outputs 1, 2 and 8.

Produces session_outcomes.csv, archetype_distribution.csv and
historical_heterogeneity.json from the historical corpus, read-only.

The ICC is NOT computed here. As of the 2026-09 revision it comes from the
coverage run's within-persona replicates (probe 2), because the historical
corpus cannot produce it: 29 of 32 runs give each persona exactly 1 session,
the 3 ab_pair runs that give 2 have a constant outcome, and pooling across runs
mixes structurally different conditions. complete_verified is retained as a
recorded column only, no longer the ICC vehicle.

Archetype derivation imports the engine's own function; no local regex or
string-splitting derives archetypes (spec 00 forbids reimplementation).

Run:
  PYTHONPATH=<engine> \
  <engine>/.venv/bin/python probe1_historical.py
"""

from __future__ import annotations

import csv
import glob
import json
import os
import statistics
import sys

import duckdb

from sim.analysis.segment import archetype_from_persona_id

ENGINE = "<engine>"
STUDY = "."
STORE_GLOB = f"{ENGINE}/targets/travel-intel/storage*/events.duckdb"
PROBES = f"{STUDY}/probes"

# Engine's completion family (sim/analysis/views/time_to_completion.py).
COMPLETION_FAMILY = {"complete", "complete_verified", "complete_unverified"}

SESSION_COLS = [
    "source_db", "run_id", "run_seed", "session_id", "persona_id",
    "archetype_id", "cluster_key", "has_terminal", "outcome", "complete_verified",
]
ARCH_COLS = [
    "source_db", "run_id", "run_seed", "archetype_id",
    "n_personas", "n_clusters", "n_sessions", "n_sessions_with_terminal",
]


def main() -> int:
    rows = []
    for path in sorted(glob.glob(STORE_GLOB)):
        source_db = os.path.basename(os.path.dirname(path))
        con = duckdb.connect(path, read_only=True)
        seeds = dict(con.execute("SELECT run_id, seed FROM run_manifest").fetchall())
        universe = con.execute("SELECT DISTINCT run_id, session_id FROM events").fetchall()
        terminal_rows = con.execute(
            """
            SELECT run_id, session_id, step_idx,
                   json_extract_string(payload, '$.persona_id') AS persona_id,
                   json_extract_string(payload, '$.outcome') AS outcome
            FROM events WHERE kind = 'session_terminal'
            ORDER BY run_id, session_id, step_idx
            """
        ).fetchall()
        con.close()

        terminal = {}
        for run_id, session_id, _step, persona_id, outcome in terminal_rows:
            terminal[(run_id, session_id)] = (persona_id, outcome)

        for run_id, session_id in universe:
            run_seed = seeds.get(run_id)
            persona_id, outcome = terminal.get((run_id, session_id), (None, None))
            has_terminal = 1 if (run_id, session_id) in terminal else 0
            if persona_id:
                archetype_id = archetype_from_persona_id(persona_id)
                cluster_key = f"{run_seed}:{persona_id}"
            else:
                archetype_id, cluster_key, persona_id = "", "", ""
            rows.append({
                "source_db": source_db,
                "run_id": run_id,
                "run_seed": "" if run_seed is None else run_seed,
                "session_id": session_id,
                "persona_id": persona_id,
                "archetype_id": archetype_id,
                "cluster_key": cluster_key,
                "has_terminal": has_terminal,
                "outcome": outcome or "",
                "complete_verified": 1 if outcome == "complete_verified" else 0,
            })

    rows.sort(key=lambda r: (r["source_db"], r["run_id"], r["session_id"]))
    with open(f"{PROBES}/session_outcomes.csv", "w", newline="\n") as fh:
        w = csv.DictWriter(fh, fieldnames=SESSION_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    # Output 2: archetype distribution.
    groups = {}
    for r in rows:
        if not r["archetype_id"]:
            continue
        k = (r["source_db"], r["run_id"], r["run_seed"], r["archetype_id"])
        acc = groups.setdefault(k, {"p": set(), "c": set(), "n": 0, "t": 0})
        acc["p"].add(r["persona_id"])
        acc["c"].add(r["cluster_key"])
        acc["n"] += 1
        acc["t"] += r["has_terminal"]
    arch = [{
        "source_db": a, "run_id": b, "run_seed": c, "archetype_id": d,
        "n_personas": len(v["p"]), "n_clusters": len(v["c"]),
        "n_sessions": v["n"], "n_sessions_with_terminal": v["t"],
    } for (a, b, c, d), v in groups.items()]
    arch.sort(key=lambda r: (r["source_db"], r["run_id"], r["archetype_id"]))
    with open(f"{PROBES}/archetype_distribution.csv", "w", newline="\n") as fh:
        w = csv.DictWriter(fh, fieldnames=ARCH_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(arch)

    # Output 8: historical heterogeneity, measured on `complete_verified` ALONE.
    #
    # Not the completion family, deliberately. This is historical design evidence,
    # not a study outcome: it constrains how the study is built and is consumed by
    # no part of the detection criterion, so it carries no obligation to track the
    # substrate revision that retired complete_verified as the ICC vehicle. An
    # earlier revision tied it to the live substrate and the numbers stopped
    # reproducing (persona-level 0.2704 against an expected 0.090). The claim was
    # measured first, so the definition matches the claim rather than the reverse.
    #
    # The choice is load-bearing, not cosmetic: folding bare `complete` in triples
    # the persona-level spread while barely moving the run-level one, because
    # `complete` varies far more within a persona across runs. Under the family
    # definition the finding ("between-run heterogeneity dominates") would be false.
    #
    # Only sessions with persona attribution can enter the per-persona side, so the
    # same attributed set is used for both sides: identical filter, identical
    # outcome definition, differing only in the grouping key, which is the whole
    # point of the comparison.
    attributed = [r for r in rows if r["cluster_key"]]

    def rate(group):
        return sum(1 for x in group if x["outcome"] == "complete_verified") / len(group)

    by_run, by_persona = {}, {}
    for r in attributed:
        by_run.setdefault(r["run_id"], []).append(r)
        by_persona.setdefault(r["cluster_key"], []).append(r)
    run_rates = [rate(v) for v in by_run.values()]
    persona_rates = [rate(v) for v in by_persona.values()]

    het = {
        "definition": (
            "spread of the complete_verified rate computed per run and per persona "
            "over the same attributed historical sessions; population standard "
            "deviation in both cases, identical filter and outcome definition on "
            "both sides, differing only in the grouping key"
        ),
        "outcome": "complete_verified",
        "is_study_outcome": False,
        "note": (
            "historical design-evidence measurement, not a study outcome, and not a "
            "reinstatement of complete_verified as the ICC vehicle or as a study "
            "metric; consumed by no part of the detection criterion"
        ),
        "run_level_spread_stdev": statistics.pstdev(run_rates),
        "persona_level_spread_stdev": statistics.pstdev(persona_rates),
        "n_runs": len(run_rates),
        "n_personas": len(persona_rates),
        "n_sessions_attributed": len(attributed),
        "run_rate_min": min(run_rates),
        "run_rate_max": max(run_rates),
        "persona_rate_min": min(persona_rates),
        "persona_rate_max": max(persona_rates),
        "n_runs_at_exactly_zero": sum(1 for x in run_rates if x == 0.0),
        "expected_from_2026_09_diagnosis": {
            "run_level_spread_stdev": 0.319,
            "persona_level_spread_stdev": 0.090,
        },
        "finding": (
            "between-run heterogeneity dominates persona-level variation, which is "
            "why the design compares arms within 1 build state and computes arm "
            "contrasts within persona rather than pooling across runs"
        ),
    }
    exp = het["expected_from_2026_09_diagnosis"]
    het["reproduces_diagnosis"] = (
        abs(het["run_level_spread_stdev"] - exp["run_level_spread_stdev"]) < 0.01
        and abs(het["persona_level_spread_stdev"] - exp["persona_level_spread_stdev"]) < 0.01
    )
    with open(f"{PROBES}/historical_heterogeneity.json", "w", newline="\n") as fh:
        json.dump(het, fh, indent=2)
        fh.write("\n")

    n_term = sum(r["has_terminal"] for r in rows)
    print(json.dumps({
        "n_sessions_discovered": len(rows),
        "n_sessions_with_terminal": n_term,
        "n_sessions_missing_outcome": len(rows) - n_term,
        "archetype_rows": len(arch),
        "run_level_spread_stdev": round(het["run_level_spread_stdev"], 4),
        "persona_level_spread_stdev": round(het["persona_level_spread_stdev"], 4),
        "reproduces_diagnosis": het["reproduces_diagnosis"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
