"""Done-criteria test of the join between the engine's output and module 4's code.

Run by check_done_criteria.py under the study venv (needs duckdb). Prints one line per case,
"ok   <label>" or "FAIL <label>", and exits 0 only when every case passes.

THE DATABASES ARE BUILT FROM THE ENGINE'S OWN DDL, read at test time from the engine repo
(the migration .sql files and warehouse.py's _SCHEMA), never from a copy written here.
Module 4's detection code was written against fields the engine does not store and passed
its own criteria, because its tests used fixtures shaped like what the code expected. A
test whose schema is a hand-written copy can drift the same way; reading the engine's
DDL cannot. Reading is all it does: the engine repo is read-only for this study.
"""

from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
import tempfile
from uuid import NAMESPACE_URL, uuid4, uuid5

import duckdb

sys.dont_write_bytecode = True  # keep the tracked analysis/__pycache__ untouched
HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
import load_engine as LE  # noqa: E402
import reach  # noqa: E402

ENGINE = pathlib.Path("/Users/minihm/Downloads/simulapp")
fails: list[str] = []


def chk(ok: bool, label: str) -> None:
    print(f"  {'ok  ' if ok else 'FAIL'} {label}")
    if not ok:
        fails.append(label)


def engine_events_db(path: pathlib.Path) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(str(path))
    for sql in sorted((ENGINE / "sim/store/migrations").glob("*.sql")):
        con.execute(sql.read_text())
    return con


def engine_warehouse(path: pathlib.Path) -> duckdb.DuckDBPyConnection:
    src = (ENGINE / "sim/analysis/warehouse.py").read_text()
    schema = re.search(r'_SCHEMA = """(.*?)"""', src, re.S).group(1)
    con = duckdb.connect(str(path))
    con.execute(schema)
    return con


def fid(app: str, ttype: str, locus: str) -> str:
    return str(uuid5(NAMESPACE_URL, f"{app}:{ttype}:{locus}"))


APP = "travel-intel"
tmp = pathlib.Path(tempfile.mkdtemp(prefix="join-"))
run, s1, s2 = uuid4(), uuid4(), uuid4()

ev = engine_events_db(tmp / "events.duckdb")
ev.execute("INSERT INTO run_manifest (run_id, config, version_vector, seed, started_at) VALUES (?, ?::JSON, '{}'::JSON, 42, now())",
           [run, json.dumps({"app_id": APP})])
rows = [  # (event_id, session, step, kind, payload)
    (1, s1, 0, "ptext", {"url_pattern": "/"}),
    (2, s1, 0, "decision", {"eid": "77f79eb5", "target_name": "Coffee & work"}),
    (3, s1, 1, "ptext", {"url_pattern": "/saved"}),
    (4, s1, 1, "decision", {"eid": "e0272bb3", "target_name": "Saved"}),
    (5, s1, 2, "session_terminal", {"outcome": "budget_abandon"}),
    (6, s2, 0, "ptext", {"url_pattern": "/saved"}),
    (7, s2, 1, "decision", {"eid": "e0272bb3", "target_name": "Saved"}),  # no same-step ptext
    (8, s2, 2, "session_terminal", {"outcome": "abandon"}),
]
for eid, sid, step, kind, pl in rows:
    ev.execute("INSERT INTO events (event_id, run_id, session_id, step_idx, ts_ms, stream, kind, state_hash, payload) "
               "VALUES (?, ?, ?, ?, 0, 2, ?, 'h', ?::JSON)", [eid, run, sid, step, kind, json.dumps(pl)])
ev.close()

findings = [  # 2 rage_clicks differing only in segment: the collision pair for the locus rebuild
    ("rage_click", "rage_click:explorer", {"segment": "explorer", "incident_by_session": {str(s1): {"eid": "77f79eb5"}}}),
    ("rage_click", "rage_click:novice", {"segment": "novice", "incident_by_session": {}}),
    ("findability_gap", "/saved", {"url_pattern": "/saved"}),
    ("funnel_segment_deviation", "funnel:novice:abandon", {"segment": "novice", "outcome": "abandon"}),
    ("confusion_topology", "confusion:/saved", {"url_pattern": "/saved"}),
]
NOT_TARGET = [("confusion_topology", "confusion:blank", {"url_pattern": "blank"})]


def write_wh(path: pathlib.Path, items, run_id=run, extra_run=None) -> None:
    wh = engine_warehouse(path)
    for ttype, locus, e in items:
        wh.execute("INSERT INTO findings_ledger VALUES (?, ?, ?, 'mechanical', ?::JSON, ?, ?, 'new', now())",
                   [fid(APP, ttype, locus), run_id, ttype, json.dumps(e), run_id, run_id])
    if extra_run is not None:
        wh.execute("INSERT INTO findings_ledger VALUES (?, ?, 'rage_click', 'mechanical', ?::JSON, ?, ?, 'new', now())",
                   [fid(APP, "rage_click", "rage_click:other"), extra_run, json.dumps({"segment": "other"}), extra_run, extra_run])
    wh.close()


write_wh(tmp / "wh.duckdb", findings + NOT_TARGET)
loaded, excluded = LE.load_findings(tmp / "wh.duckdb", str(run), APP)
got = {f["finding_id"]: f["evidence_locus"] for f in loaded}
chk(excluded == {"confusion:blank": 1} and fid(APP, "confusion_topology", "confusion:blank") not in got,
    "a finding about about:blank is excluded at the loader and counted, not dropped silently")
chk(all(got.get(fid(APP, t, l)) == l for t, l, _ in findings),
    "every engine locus format is rebuilt exactly, verified by reproducing the stored finding_id")
chk(got[fid(APP, "rage_click", "rage_click:explorer")] != got[fid(APP, "rage_click", "rage_click:novice")],
    "collision pair: 2 rage_clicks differing only in segment rebuild to 2 distinct loci")

write_wh(tmp / "wh_bad.duckdb", [("rage_click", "rage_click:explorer", {"segment": "WRONG"})])
try:
    LE.load_findings(tmp / "wh_bad.duckdb", str(run), APP); refused = False
except LE.LocusUnresolved:
    refused = True
chk(refused, "a finding whose finding_id no candidate reproduces is REFUSED, never loaded unlocated")

write_wh(tmp / "wh_shared.duckdb", findings[:1], extra_run=uuid4())
try:
    LE.load_findings(tmp / "wh_shared.duckdb", str(run), APP); refused = False
except LE.SharedWarehouse:
    refused = True
chk(refused, "a warehouse holding findings from more than 1 run is REFUSED")

run_id, app_id, sessions, n_term = LE.load_sessions(tmp / "events.duckdb")
chk(run_id == str(run) and app_id == APP and n_term == 2, "run_id, app_id and terminal-session count read from the engine's tables")
d1 = [e for e in sessions[str(s1)] if e["kind"] == "decision"]
chk([e.get("url_pattern") for e in d1] == ["/", "/saved"], "each decision takes its page from the SAME step's ptext")
d2 = [e for e in sessions[str(s2)] if e["kind"] == "decision"]
chk("url_pattern" not in d2[0], "a decision with no same-step ptext gets no page rather than a neighbour's")
saved_defect = {"location": {"url_path": "/saved", "element": "e0272bb3"}}
chk(reach.reached_site(sessions[str(s1)], saved_defect) == 1 and reach.reached_site(sessions[str(s2)], saved_defect) == 0,
    "reach.py's element branch fires on loaded engine events, and only with a same-step page")

# end to end: loader -> arms.json -> detect.py, on a defect the rage_click evidence implicates
defects = json.loads((HERE.parent / "design/defect_set.candidate.json").read_text())["defects"]
dc = next(d for d in defects if d["defect_id"] == "dead_control_home_chip_10")
r = subprocess.run([sys.executable, str(HERE / "load_engine.py"), "--events-db", str(tmp / "events.duckdb"),
                    "--warehouse", str(tmp / "wh.duckdb"), "--arm-id", "join-test", "--pairing-id", "activation-default",
                    "--defect", dc["defect_id"], "--arms-json", str(tmp / "arms" / "arms.json")], capture_output=True, text=True)
r2 = subprocess.run([sys.executable, str(HERE / "detect.py"), "--arms", str(tmp / "arms"), "--out", str(tmp / "out"),
                     "--empty-baseline-pilot"], capture_output=True, text=True)
verdict = None
if r.returncode == 0 and r2.returncode == 0:
    import csv
    verdict = next(csv.DictReader((tmp / "out/detection_outcomes.csv").open()))["verdict"]
chk(verdict == "hit", "end to end: engine tables -> load_engine.py -> detect.py classifies the implicated defect a hit")

print("ENGINE JOIN " + ("PASS" if not fails else f"FAIL ({len(fails)})"))
sys.exit(0 if not fails else 1)
