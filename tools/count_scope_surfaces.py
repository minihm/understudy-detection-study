"""Assertion DIFF-6 (design/assertions.json): scope N and k are counted FROM THE CRAWL.

    python3 tools/count_scope_surfaces.py check      # apply, crawl, revert each scope defect
    python3 tools/count_scope_surfaces.py evaluate   # re-check records against the saved crawls
    python3 tools/count_scope_surfaces.py count --crawl <crawl.json> --destination /saved

Run `check` with the study venv (.venv/bin/python): it imports the crawl helper from
tools/verify_revert_crawl.py, which reads crawl databases with duckdb. It exits 0 only when
every scope defect's recorded k and N equal the counts below.

WHY THIS EXISTS. The scope count was wrong twice, and both times it was wrong about where
the control EXISTS rather than where personas went. Module 2 counted N=3 from where personas
clicked. Module 3 corrected it to N=5 by reading the app ("the nav bar is rendered once in
the root layout, so its entries appear on every page"). Both were readings, and the
second was wrong too: as served to a guest, /session renders no nav at all, so N is 4. The
crawl had recorded that all along: its clean graph has the entry's click edge on 4 nodes.

WHAT IS COUNTED, per scope defect, all from Tier 1 crawl graphs (node url_patterns and
(src, dst, action) edges):
  - ENTRY LABEL: the click action(s) whose edge enters the destination's node from a
    DIFFERENT node in the clean crawl. Derived, not typed in, so the count cannot be about a
    label someone believes the entry has.
  - N: the number of distinct clean-crawl nodes carrying an edge with that action. The
    destination's own page counts when it carries the entry; a node that never renders it
    does not count, however globally the component is believed to render.
  - k: N minus the same count on a crawl of the PATCHED build.
And the dose rule from design/dose_scale.json is re-checked against the crawl's N.
"""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import subprocess
import sys

STUDY = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(STUDY / "tools"))
# The FROZEN set once module 6's freeze exists, the candidate before it (escalation 005,
# Part C; dry reads 07 #17, 08 #18): after the freeze, a check against the candidate would
# check a file nothing is held to.
DEFECTS = (STUDY / "freeze" / "defect_set.json") if (STUDY / "freeze" / "defect_set.json").exists() \
    else STUDY / "design" / "defect_set.candidate.json"
BASELINE = STUDY / "probes" / "harness" / "baseline.json"
OUT = STUDY / "probes" / "scope_count"


def entry_actions(clean: dict, destination: str, dst_state: str) -> set[str]:
    return {a for s, d, a in clean["edges"] if d == dst_state and s != dst_state and a.startswith("click:")}


def count(graph: dict, actions: set[str]) -> int:
    return len({s for s, _d, a in graph["edges"] if a in actions})


def state_of(graph: dict, url_pattern: str, db_nodes: dict[str, str]) -> str | None:
    return next((sid for sid, up in db_nodes.items() if up == url_pattern), None)


def nodes_with_ids(graph_version: str) -> dict[str, str]:
    import duckdb  # noqa: PLC0415

    db = STUDY / "probes" / "harness" / f"{graph_version}.duckdb"
    con = duckdb.connect(str(db), read_only=True)
    rows = dict(con.execute("SELECT state_id, url_pattern FROM sg_nodes").fetchall())
    con.close()
    return rows


def expected_k(level_id: str, n: int) -> int | None:
    if level_id == "single_surface":
        return 1
    if level_id == "total":
        return n
    if level_id == "partial":
        k = math.ceil(n / 2)
        return k if n >= 4 and k not in (1, n) else None
    return None


def harness(*args: str) -> None:
    r = subprocess.run(["python3", "harness/inject.py", *args], cwd=STUDY)
    if r.returncode != 0:
        raise SystemExit(f"harness {' '.join(args)} failed")


def cmd_check(args: argparse.Namespace) -> int:
    import verify_revert_crawl as vrc  # noqa: PLC0415

    OUT.mkdir(parents=True, exist_ok=True)
    clean = json.loads(pathlib.Path(args.baseline).read_text())
    clean_ids = nodes_with_ids(clean["graph_version"])
    records = [d for d in json.loads(DEFECTS.read_text())["defects"] if d["dose"]["dose_type"] == "scope"]
    ok, results = True, []
    for d in records:
        did, dest = d["defect_id"], d["location"]["url_path"]
        dst_state = state_of(clean, dest, clean_ids)
        actions = entry_actions(clean, dest, dst_state) if dst_state else set()
        n = count(clean, actions)
        harness("verify", "--expect", "clean")
        harness("apply", "--defect", did)
        try:
            patched = vrc.crawl_usable(f"scope-{did}", f"patched ({did})")
        finally:
            harness("revert", "--defect", did)
            harness("verify", "--expect", "clean")
        (OUT / f"patched-{did}.graph.json").write_text(json.dumps(patched, indent=1) + "\n")
        line = evaluate_one(d, clean, actions, n, patched)
        ok &= line["pass"]
        results.append(line)
        print(json.dumps(line))
    return finish(clean, results, ok)


def evaluate_one(d: dict, clean: dict, actions: set[str], n: int, patched: dict) -> dict:
    did, dest = d["defect_id"], d["location"]["url_path"]
    n_patched = count(patched, actions)
    k = n - n_patched
    rec = d["dose"]
    line = {
        "defect_id": did, "destination": dest, "entry_actions": sorted(actions),
        "N_crawl": n, "N_patched_crawl": n_patched, "k_crawl": k,
        "N_record": rec["n"], "k_record": rec["k"], "level_id": rec["level_id"],
        "k_rule_for_N_crawl": expected_k(rec["level_id"], n),
    }
    line["pass"] = (bool(actions) and n == rec["n"] and k == rec["k"]
                    and line["k_rule_for_N_crawl"] == k)
    return line


def finish(clean: dict, results: list[dict], ok: bool) -> int:
    (OUT / "diff6_result.json").write_text(json.dumps(
        {"assertion": "DIFF-6", "baseline_crawl": clean["graph_version"], "pass": ok, "defects": results},
        indent=2) + "\n")
    print(f"DIFF-6 {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def cmd_evaluate(args: argparse.Namespace) -> int:
    """Re-evaluate against the patched graphs `check` saved, without recrawling. Used when
    the records change after a check: the crawls are evidence, the records are claims."""
    clean = json.loads(pathlib.Path(args.baseline).read_text())
    clean_ids = nodes_with_ids(clean["graph_version"])
    ok, results = True, []
    for d in json.loads(DEFECTS.read_text())["defects"]:
        if d["dose"]["dose_type"] != "scope":
            continue
        saved = OUT / f"patched-{d['defect_id']}.graph.json"
        if not saved.exists():
            print(f"FAIL no saved patched crawl for {d['defect_id']}: run `check`")
            ok = False
            continue
        dst_state = state_of(clean, d["location"]["url_path"], clean_ids)
        actions = entry_actions(clean, d["location"]["url_path"], dst_state) if dst_state else set()
        line = evaluate_one(d, clean, actions, count(clean, actions), json.loads(saved.read_text()))
        ok &= line["pass"]
        results.append(line)
        print(json.dumps(line))
    return finish(clean, results, ok)


def cmd_count(args: argparse.Namespace) -> int:
    g = json.loads(pathlib.Path(args.crawl).read_text())
    ids = nodes_with_ids(g["graph_version"])
    dst = state_of(g, args.destination, ids)
    actions = entry_actions(g, args.destination, dst) if dst else set()
    print(json.dumps({"destination": args.destination, "entry_actions": sorted(actions), "N": count(g, actions)}))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("check", cmd_check), ("evaluate", cmd_evaluate)):
        sp = sub.add_parser(name)
        sp.add_argument("--baseline", default=str(BASELINE),
                        help="clean crawl JSON; module 6 passes the crawl that becomes the frozen StateGraph")
        sp.set_defaults(fn=fn)
    c = sub.add_parser("count")
    c.add_argument("--crawl", required=True)
    c.add_argument("--destination", required=True)
    c.set_defaults(fn=cmd_count)
    a = ap.parse_args()
    return int(a.fn(a))


if __name__ == "__main__":
    sys.exit(main())
