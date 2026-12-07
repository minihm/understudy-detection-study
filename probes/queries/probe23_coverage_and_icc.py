"""Module 0, probes 2 and 3: substrate table, ICC, coverage map.

Spec: specs/00-probes.md, outputs 3, 4, 5, 9.

Reads ONLY the coverage run's own event stores under probes/coverage-run/.
Writes nothing inside the engine repo. No model calls; pure local computation.

Run:
  PYTHONPATH=<engine> \
  <engine>/.venv/bin/python probe23_coverage_and_icc.py
"""

from __future__ import annotations

import csv
import glob
import json
import os
import statistics
import sys
from collections import defaultdict

import duckdb

from sim.analysis.segment import archetype_from_persona_id

STUDY = "."
COV = f"{STUDY}/probes/coverage-run"
PROBES = f"{STUDY}/probes"

COMPLETION_FAMILY = {"complete", "complete_verified", "complete_unverified"}
DIVERGENCE = 0.02

OUTCOMES = [
    "rage_click_present",
    "completion_family_outcome",
    "time_to_completion_ms",
    "session_mean_l2l3_confidence",
]


# --------------------------------------------------------------------------- ICC

def anova_icc(groups: list[list[float]]) -> dict:
    """One-way random-effects ANOVA ICC, Donner-Koval correction for unbalanced
    clusters; design effect via Fisher's k0. Point estimates reported as computed,
    never truncated at 0 (spec 00 pins this)."""
    groups = [g for g in groups if g]
    k = len(groups)
    n = sum(len(g) for g in groups)
    if k < 2:
        return {"status": "not_computable", "reason": f"fewer than 2 clusters (k={k})"}
    if n == k:
        return {"status": "not_computable",
                "reason": f"every cluster holds 1 observation; within variance undefined (k={k})"}
    grand = sum(sum(g) for g in groups) / n
    means = [sum(g) / len(g) for g in groups]
    ssb = sum(len(g) * (m - grand) ** 2 for g, m in zip(groups, means))
    ssw = sum(sum((x - m) ** 2 for x in g) for g, m in zip(groups, means))
    msb = ssb / (k - 1)
    msw = ssw / (n - k)
    k0 = (n - sum(len(g) ** 2 for g in groups) / n) / (k - 1)
    mbar = n / k
    dc, du = msb + (k0 - 1) * msw, msb + (mbar - 1) * msw
    if dc == 0 or du == 0:
        return {"status": "not_computable", "reason": "zero total variance; outcome constant"}
    ic, iu = (msb - msw) / dc, (msb - msw) / du
    return {
        "status": "computed",
        "icc_corrected": ic, "icc_uncorrected": iu,
        "estimates_diverge": abs(ic - iu) > DIVERGENCE, "divergence_threshold": DIVERGENCE,
        "k0": k0, "mean_cluster_size_arithmetic": mbar,
        "design_effect": 1 + (k0 - 1) * ic,
        "n_clusters": k, "n_observations": n, "msb": msb, "msw": msw, "grand_mean": grand,
        "cluster_size_min": min(len(g) for g in groups),
        "cluster_size_max": max(len(g) for g in groups),
    }


# ------------------------------------------------------------------- extraction

def extract(path: str, pairing: str) -> tuple[list[dict], list[dict], list[dict]]:
    """Returns (substrate rows, coverage rows, element rows) for one pass."""
    con = duckdb.connect(path, read_only=True)

    terminal = con.execute("""
        SELECT session_id, run_id, step_idx,
               json_extract_string(payload,'$.persona_id'),
               json_extract_string(payload,'$.outcome'),
               json_extract_string(payload,'$.variant')
        FROM events WHERE kind='session_terminal'""").fetchall()

    # keys are stringified: DuckDB returns session_id as UUID objects, and every
    # lookup below uses str(session_id). Keying these by the raw UUID silently
    # returned None for every session and emptied time_to_completion_ms entirely.
    first_ts = {str(k): v for k, v in con.execute(
        "SELECT session_id, min(ts_ms) FROM events GROUP BY 1").fetchall()}
    term_ts = {str(k): v for k, v in con.execute(
        "SELECT session_id, max(ts_ms) FROM events WHERE kind='session_terminal' GROUP BY 1").fetchall()}

    # rage clicks: maximal run of >=3 consecutive clicks, same eid, same state_hash
    clicks = defaultdict(list)
    for sid, eid, sh in con.execute("""
            SELECT session_id, json_extract_string(payload,'$.eid'), state_hash
            FROM events WHERE kind='click' ORDER BY session_id, step_idx""").fetchall():
        clicks[str(sid)].append((eid, sh))
    rage = set()
    for sid, seq in clicks.items():
        prev, run = None, 0
        for cur in seq:
            if cur == prev and cur[0] is not None:
                run += 1
            else:
                run = 1
            prev = cur
            if run >= 3:
                rage.add(sid)
                break

    abandoned = {str(r[0]) for r in con.execute("""
        SELECT DISTINCT session_id FROM events WHERE kind='decision'
        AND json_extract_string(payload,'$.action')='abandon'""").fetchall()}

    conf = defaultdict(list)
    for sid, c in con.execute("""
            SELECT session_id, TRY_CAST(json_extract_string(payload,'$.confidence') AS DOUBLE)
            FROM events WHERE kind='decision'
            AND json_extract_string(payload,'$.tier') IN ('L2','L3')""").fetchall():
        if c is not None:
            conf[str(sid)].append(c)

    # coverage: join each decision to the ptext url_pattern at the same step
    url_at = {(str(s), i): u for s, i, u in con.execute("""
        SELECT session_id, step_idx, json_extract_string(payload,'$.url_pattern')
        FROM events WHERE kind='ptext'""").fetchall()}

    decisions = con.execute("""
        SELECT session_id, step_idx,
               json_extract_string(payload,'$.persona_id'),
               json_extract_string(payload,'$.intent_id'),
               json_extract_string(payload,'$.eid'),
               json_extract_string(payload,'$.target_name')
        FROM events WHERE kind='decision'""").fetchall()
    con.close()

    # substrate, one row per session
    sub = []
    for sid, rid, _st, pid, outcome, variant in terminal:
        sid = str(sid)
        arche = archetype_from_persona_id(pid) if pid else ""
        t0, t1 = first_ts.get(sid), term_ts.get(sid)
        completed = outcome in COMPLETION_FAMILY
        sub.append({
            "pairing_id": pairing, "run_id": str(rid), "session_id": sid,
            "persona_id": pid or "", "archetype_id": arche, "variant": variant or "",
            "replicate_ordinal": "",          # filled below, derived not logged
            "rage_click_present": 1 if sid in rage else 0,
            "completion_family_outcome": 1 if completed else 0,
            "time_to_completion_ms": (t1 - t0) if (completed and t0 is not None and t1 is not None) else "",
            "session_mean_l2l3_confidence": (sum(conf[sid]) / len(conf[sid])) if conf.get(sid) else "",
            "outcome": outcome or "",
        })

    # derived replicate ordinal: the engine does not write replicate_index into any
    # event payload (event schemas are frontier-gated, spec-change 105 kept them
    # untouched), so this is a deterministic ordinal over each persona's sessions,
    # NOT the engine's own index. ICC only needs the grouping, which persona_id gives.
    by_persona = defaultdict(list)
    for r in sub:
        by_persona[(r["run_id"], r["persona_id"], r["variant"])].append(r)
    for rows in by_persona.values():
        for i, r in enumerate(sorted(rows, key=lambda x: x["session_id"])):
            r["replicate_ordinal"] = i

    # coverage rows
    # Coverage is keyed on the BASE intent, not the slot-resolved intent_cache_key.
    # The floor establishes that a site is reliably reachable by enough distinct
    # personas and archetypes, and reachability is a property of the site and the
    # mode, not of which slot value a persona happened to draw. Keying on the
    # resolved id split one path into 8 rows of 3-12 personas because 8 search terms
    # resolved, which measures slot diversity and reads as thin coverage.
    # Slot diversity is still real information for module 2, so the resolved ids are
    # retained per site as n_slot_variants.
    cov = defaultdict(lambda: {"visits": 0, "personas": set(), "arche": set(),
                               "depths": [], "slots": set()})
    ele = defaultdict(lambda: {"actions": 0, "personas": set()})
    for sid, step, pid, intent, eid, tname in decisions:
        sid = str(sid)
        url = url_at.get((sid, step))
        if url is None or not pid:
            continue
        a = archetype_from_persona_id(pid)
        base = (intent or "").split(":")[0]
        c = cov[(pairing, base, url)]
        c["visits"] += 1; c["personas"].add(pid); c["arche"].add(a); c["depths"].append(step)
        if intent:
            c["slots"].add(intent)
        key = eid or tname
        if key:
            e = ele[(pairing, base, url, key)]
            e["actions"] += 1; e["personas"].add(pid)

    cov_rows = [{
        "pairing_id": p, "intent_id": i, "url_path": u,
        "n_visits": v["visits"], "n_personas": len(v["personas"]),
        "n_archetypes": len(v["arche"]), "n_slot_variants": len(v["slots"]),
        "median_step_depth": int(statistics.median(v["depths"])),
        "p90_step_depth": int(sorted(v["depths"])[min(len(v["depths"]) - 1,
                                                      int(0.9 * len(v["depths"])))]),
    } for (p, i, u), v in cov.items()]
    ele_rows = [{
        "pairing_id": p, "intent_id": i, "url_path": u, "eid_or_target_name": k,
        "n_actions": v["actions"], "n_personas": len(v["personas"]),
    } for (p, i, u, k), v in ele.items()]
    return sub, cov_rows, ele_rows


def main() -> int:
    subs, covs, eles = [], [], []
    for path in sorted(glob.glob(f"{COV}/storage-*/events.duckdb")):
        pairing = os.path.basename(os.path.dirname(path)).replace("storage-", "")
        a, b, c = extract(path, pairing)
        subs += a; covs += b; eles += c
        print(f"  {pairing:26s} {len(a):4d} sessions  {len(b):4d} coverage rows  {len(c):5d} element rows")

    subs.sort(key=lambda r: (r["pairing_id"], r["persona_id"], r["session_id"]))
    covs.sort(key=lambda r: (r["pairing_id"], r["url_path"]))
    eles.sort(key=lambda r: (r["pairing_id"], r["url_path"], r["eid_or_target_name"]))

    def write(name, rows, cols):
        with open(f"{PROBES}/{name}", "w", newline="\n") as fh:
            w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
            w.writeheader(); w.writerows(rows)

    write("coverage_session_substrate.csv", subs, list(subs[0].keys()))
    write("intent_coverage.csv", covs, list(covs[0].keys()))
    write("intent_element_coverage.csv", eles, list(eles[0].keys()))

    # ---- ICC per outcome, 2 levels -------------------------------------------
    REPLICATED = {r["pairing_id"] for r in subs
                  if len([x for x in subs if x["pairing_id"] == r["pairing_id"]
                          and x["persona_id"] == r["persona_id"]]) > 1}
    icc = {"estimator": {
        "name": "one-way random-effects ANOVA, Donner-Koval correction for unbalanced clusters",
        "cluster_size_term": "Fisher's k0",
        "design_effect_formula": "1 + (k0 - 1) * icc_corrected",
        "point_estimates_truncated_at_zero": False,
    }, "outcomes": {}, "notes": {}}

    for out in OUTCOMES:
        def val(r):
            v = r[out]
            return None if v == "" else float(v)
        # level 1: sessions (replicates) within personas, within a pairing
        g1 = defaultdict(list)
        for r in subs:
            if r["pairing_id"] == "retention-default":
                continue                       # m=1, contributes no within-persona info
            v = val(r)
            if v is not None:
                g1[(r["pairing_id"], r["persona_id"], r["variant"])].append(v)
        # level 2: personas within segments, unit = persona mean
        pm = defaultdict(list)
        for r in subs:
            v = val(r)
            if v is not None:
                pm[(r["pairing_id"], r["persona_id"])].append(v)
        g2 = defaultdict(list)
        for (p, pid), vals in pm.items():
            g2[archetype_from_persona_id(pid)].append(sum(vals) / len(vals))

        icc["outcomes"][out] = {
            "primary": out == "rage_click_present",
            "sessions_within_personas": anova_icc(list(g1.values())),
            "personas_within_segments": anova_icc(list(g2.values())),
        }

    icc["notes"] = {
        "retention_contributes_no_within_persona_replication": True,
        "replicate_index_not_in_event_payloads": (
            "spec-change 105 deliberately kept replicate_index out of event schemas "
            "(frontier-gated); coverage_session_substrate.csv carries a derived "
            "replicate_ordinal instead. ICC needs only the persona grouping, which "
            "persona_id supplies."),
        "n_sessions": len(subs),
        "n_pairings": len({r["pairing_id"] for r in subs}),
    }
    with open(f"{PROBES}/icc.json", "w", newline="\n") as fh:
        json.dump(icc, fh, indent=2); fh.write("\n")

    print(f"\n  wrote substrate ({len(subs)}), coverage ({len(covs)}), elements ({len(eles)}), icc.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
