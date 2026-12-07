"""The join between the engine's output and this module's analysis code.

    .venv/bin/python analysis/load_engine.py --events-db <events.duckdb> --warehouse <warehouse.duckdb> \
        --arm-id <id> --pairing-id <id> [--defect <defect_id> ...] --arms-json <arms.json>

Appends 1 arm to `arms.json` (detect.py's input) and writes the arm's per-session events
beside it as `<arm_id>.sessions.json` (reach.py's input). Needs duckdb: run with the study
venv.

WHY THIS FILE EXISTS (founder ruling, 2026-10-01). detect.py and reach.py were written
against fields the engine does not store, and module 4 passed its own done criteria
anyway, because nothing tested the join until module 5's pilot ran:
  1. The warehouse's findings_ledger stores NO evidence_locus. It stores finding_id, which
     is uuid5(NAMESPACE_URL, "{app_id}:{taxonomy_type}:{evidence_locus}") (engine
     sim/analysis/findings.py, finding_id_for), plus the evidence JSON.
  2. Decision events carry no url_pattern. reach.py's element branch requires one.

THE RECONSTRUCTION, and why it is sound rather than plausible.
  1. LOCUS. For each finding, candidate loci are rebuilt from the evidence using the
     engine's own locus formats (LOCUS_FORMATS below, 1 per generator in findings.py).
     A candidate is accepted ONLY if uuid5 of it reproduces the stored finding_id. A hash
     match is not a guess: an accepted locus is the exact string the engine hashed. A
     finding no candidate reproduces is a REFUSAL (LocusUnresolved), never an empty locus,
     because an empty locus scores as an unlocated finding and would turn a real hit into
     a silent miss. Probe A resolved 5 of 5 by this rule.
  2. PAGE. A decision event's url_pattern is taken from the ptext event of the SAME
     (session_id, step_idx). The engine writes 1 ptext then 1 decision per step, so the
     page a decision was taken on is the page that step perceived. A decision with no
     same-step ptext gets no url_pattern, so it can never satisfy reach.py, rather than
     borrowing a neighbouring step's page.

NOT THE TARGET, excluded and counted: a finding whose url locus is a surface outside the
target (about:blank, normalized to "blank") is dropped here and counted per arm in
`n_findings_excluded_not_target` (founder ruling 2026-10-03, A10).

ONE RUN PER WAREHOUSE, refused otherwise (SharedWarehouse). findings_ledger keeps ONE row
per finding_id across every run reported into it, and each upsert overwrites run_id and
evidence (engine Warehouse.upsert_finding). In a warehouse shared by several arms, a
finding emitted by arm A and re-emitted by arm B is attributed to B alone with B's
evidence, so A's findings cannot be recovered. Each (arm, pairing) is therefore reported
into its own warehouse (spec 07, output 3).
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from uuid import NAMESPACE_URL, uuid5

HERE = pathlib.Path(__file__).parent


# Url patterns that are not the target (founder ruling 2026-10-03, escalation 003 A10).
# The engine normalizes about:blank to "blank"; personas make enough judgment calls there,
# before or between navigations, that confusion_topology emitted a finding at "blank" in
# both module 5 probes. A finding about a surface that is not the target says nothing about
# the target, so it is excluded HERE, at the join, and counted, never silently dropped.
NOT_TARGET_URL_PATTERNS = {"blank": "about:blank, the browser's empty page, not part of the target"}
URL_LOCUS_TYPES = {"findability_gap": "", "confusion_topology": "confusion:"}


def not_target(taxonomy_type: str, locus: str) -> str | None:
    prefix = URL_LOCUS_TYPES.get(taxonomy_type)
    if prefix is None or not locus.startswith(prefix):
        return None
    return NOT_TARGET_URL_PATTERNS.get(locus[len(prefix):])


class LocusUnresolved(SystemExit):
    """A ledger finding whose finding_id no candidate locus reproduces."""


class SharedWarehouse(SystemExit):
    """A warehouse holding findings from more than 1 run."""


# The engine's evidence_locus formats, 1 per generator (sim/analysis/findings.py). Each
# takes (taxonomy_type, evidence) and returns the candidate loci it implies. Adding a
# generator to the engine without adding its format here makes its findings refuse to
# load, which is the correct failure: an unknown locus format cannot be matched.
LOCUS_FORMATS = {
    "findability_gap": lambda t, e: [str(e.get("url_pattern", ""))],
    "confusion_topology": lambda t, e: [f"confusion:{e.get('url_pattern', '')}"],
    "rage_click": lambda t, e: [f"rage_click:{e.get('segment', '')}"],
    "funnel_segment_deviation": lambda t, e: [f"funnel:{e.get('segment', '')}:{e.get('outcome', '')}"],
    "complete_unverified_rate": lambda t, e: ["complete_unverified_rate:_all"],
    "acquisition_attempted_conversion": lambda t, e: ["acquisition_attempted_conversion:pre_action_gate"],
}


def locus_candidates(taxonomy_type: str, evidence: dict) -> list[str]:
    fmt = LOCUS_FORMATS.get(taxonomy_type)
    if fmt is not None:
        return fmt(taxonomy_type, evidence)
    # abandonment_taxonomy findings take their taxonomy_type from the classification and
    # their locus is "abandonment:{taxonomy_type}" (findings.py, abandonment candidates).
    if evidence.get("taxonomy_type") == taxonomy_type:
        return [f"abandonment:{taxonomy_type}"]
    return []


def reconstruct_locus(app_id: str, taxonomy_type: str, evidence: dict, finding_id: str) -> str | None:
    for cand in locus_candidates(taxonomy_type, evidence):
        if str(uuid5(NAMESPACE_URL, f"{app_id}:{taxonomy_type}:{cand}")) == str(finding_id):
            return cand
    return None


def _json(v: object) -> dict:
    if isinstance(v, str):
        return json.loads(v)
    return dict(v or {})


def load_findings(warehouse: pathlib.Path, run_id: str, app_id: str) -> tuple[list[dict], dict[str, int]]:
    import duckdb  # noqa: PLC0415

    con = duckdb.connect(str(warehouse), read_only=True)
    try:
        runs = {str(r[0]) for r in con.execute(
            "SELECT run_id FROM findings_ledger UNION SELECT first_seen_run FROM findings_ledger "
            "UNION SELECT run_id FROM runs").fetchall()}
        if runs - {str(run_id)}:
            raise SharedWarehouse(
                f"SharedWarehouse: {warehouse} holds rows from runs {sorted(runs)}; it must hold "
                f"only run {run_id}. The ledger keeps 1 row per finding_id across runs and "
                "overwrites evidence, so per-run findings are unrecoverable from a shared one."
            )
        rows = con.execute("SELECT finding_id, taxonomy_type, evidence FROM findings_ledger").fetchall()
    finally:
        con.close()
    out, unresolved, excluded = [], [], {}
    for fid, ttype, ev in rows:
        e = _json(ev)
        locus = reconstruct_locus(app_id, ttype, e, str(fid))
        if locus is None:
            unresolved.append(f"{ttype}:{fid}")
            continue
        if not_target(ttype, locus):
            excluded[locus] = excluded.get(locus, 0) + 1
            continue
        out.append({"finding_id": str(fid), "taxonomy_type": ttype, "evidence_locus": locus, "evidence": e})
    if unresolved:
        raise LocusUnresolved(
            f"LocusUnresolved: {len(unresolved)} finding(s) whose finding_id no candidate locus "
            f"reproduces: {unresolved}. Refusing rather than loading them unlocated."
        )
    return out, excluded


def load_sessions(events_db: pathlib.Path) -> tuple[str, str, dict[str, list[dict]], int]:
    """Returns (run_id, app_id, events per session in event order, n terminal sessions)."""
    import duckdb  # noqa: PLC0415

    con = duckdb.connect(str(events_db), read_only=True)
    try:
        run_id, config = con.execute("SELECT run_id, config FROM run_manifest").fetchone()
        app_id = _json(config)["app_id"]
        rows = con.execute(
            "SELECT session_id, step_idx, kind, payload FROM events "
            "WHERE kind IN ('ptext', 'decision') ORDER BY session_id, event_id"
        ).fetchall()
        n_terminal = con.execute(
            "SELECT COUNT(DISTINCT session_id) FROM events WHERE kind = 'session_terminal'"
        ).fetchone()[0]
    finally:
        con.close()
    page: dict[tuple[str, int], str] = {}
    for sid, step, kind, payload in rows:
        if kind == "ptext":
            page[(str(sid), step)] = _json(payload).get("url_pattern", "")
    sessions: dict[str, list[dict]] = {}
    for sid, step, kind, payload in rows:
        p = _json(payload)
        ev = {"kind": kind, "step_idx": step}
        if kind == "ptext":
            ev["url_pattern"] = p.get("url_pattern", "")
        else:
            ev.update(eid=p.get("eid"), target_name=p.get("target_name"))
            if (str(sid), step) in page:
                ev["url_pattern"] = page[(str(sid), step)]
        sessions.setdefault(str(sid), []).append(ev)
    return str(run_id), app_id, sessions, int(n_terminal)


def build_arm(events_db: pathlib.Path, warehouse: pathlib.Path, arm_id: str, pairing_id: str,
              defects: list[dict]) -> tuple[dict, dict[str, list[dict]]]:
    run_id, app_id, sessions, n_terminal = load_sessions(events_db)
    findings, excluded = load_findings(warehouse, run_id, app_id)
    arm = {"arm_id": arm_id, "pairing_id": pairing_id, "run_id": run_id,
           "n_sessions": n_terminal, "defects": defects, "findings": findings,
           "excluded_not_target": excluded, "n_findings_excluded_not_target": sum(excluded.values())}
    return arm, sessions


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--events-db", type=pathlib.Path, required=True)
    ap.add_argument("--warehouse", type=pathlib.Path, required=True)
    ap.add_argument("--arm-id", required=True)
    ap.add_argument("--pairing-id", required=True)
    ap.add_argument("--defect", action="append", default=[], help="defect_id; omit for a control arm")
    ap.add_argument("--defect-set", type=pathlib.Path,
                    default=HERE.parent / "design" / "defect_set.candidate.json")
    ap.add_argument("--arms-json", type=pathlib.Path, required=True)
    a = ap.parse_args()
    by_id = {d["defect_id"]: d for d in json.loads(a.defect_set.read_text())["defects"]}
    missing = [d for d in a.defect if d not in by_id]
    if missing:
        raise SystemExit(f"unknown defect_id(s) {missing}")
    arm, sessions = build_arm(a.events_db, a.warehouse, a.arm_id, a.pairing_id,
                              [by_id[d] for d in a.defect])
    doc = json.loads(a.arms_json.read_text()) if a.arms_json.exists() else {"arms": []}
    if any(x["arm_id"] == a.arm_id for x in doc["arms"]):
        raise SystemExit(f"arm {a.arm_id} is already in {a.arms_json}")
    doc["arms"].append(arm)
    a.arms_json.parent.mkdir(parents=True, exist_ok=True)
    a.arms_json.write_text(json.dumps(doc, indent=1, default=str) + "\n")
    (a.arms_json.parent / f"{a.arm_id}.sessions.json").write_text(json.dumps(sessions) + "\n")
    print(f"{a.arm_id}: run {arm['run_id']}, {arm['n_sessions']} sessions, "
          f"{len(arm['findings'])} findings, all loci reproduce their finding_id; "
          f"{arm['n_findings_excluded_not_target']} excluded as not the target {arm['excluded_not_target'] or ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
