"""Seal one population's control baseline (freeze amendment 1, items 1 to 3).

    .venv/bin/python -B tools/seal_baseline.py --population control --arm-id control \
        --pair activation-default:runs/control/activation-default \
        --pair retention-default:runs/control/retention-default

    module 8:  --population rs_reseed_1 --arm-id control__rs_reseed_1 --pair activation-default:runs/control__rs_reseed_1/activation-default

Each `--pair` names a (pairing, arm directory) holding `storage/events.duckdb` and
`warehouse.duckdb`. Findings are read ONLY through `analysis/load_engine.py`, so every
evidence_locus is the exact string the engine hashed into its finding_id (dry read 09 #1).
Needs duckdb: run with the study venv.

Writes, and nothing else:
  1. The baseline, committed: `freeze/baseline.measured.json` for the control population,
     `freeze/baseline.measured.<population>.json` for module 8's. STRUCTURE AND HASHES
     ONLY (founder ruling 2026-10-06, item 1): per finding the key triple with the locus
     as its sha256, `finding_id`, `evidence_sha256` and `run_id`, plus a readable
     `locus_display` with any venue id templated away. Payloads and raw loci carry real
     venue names and venue url ids, and a seal cannot be corrected once committed.
  2. The full evidence, UNTRACKED: `runs/<arm_id>/baseline_evidence.json`.
  3. The public sealing record, committed: `freeze/baseline_seal.<population>.json`, an
     object whose top-level `baseline_sealed_sha256` detect.py reads as `--sealing-record`.
  4. `runs/run_log.json`: `seals.<population>`, and for the control population the
     top-level `baseline_sealed_sha256`, `baseline_sealed_utc` and `control_run_ids`.
  5. `freeze/MANIFEST.json` `baseline_seals`: 1 appended entry (spec 06's stage 2 record).

It refuses to overwrite an existing baseline or seal: a seal is written once.
After writing, it reloads the file with detect.py's own `load_baseline` and requires the
row count to equal the control ledger's rows less those load_engine excludes as not the
target, per pairing (the REC-7 recount, done here as well as in module 7's assertions).
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pathlib
import re
import sys

S = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(S / "analysis"))
from detect import load_baseline, locus_sha256  # noqa: E402
from load_engine import URL_LOCUS_TYPES, build_arm  # noqa: E402
from normalize import normalize_locus  # noqa: E402

SAFE_LOCUS = re.compile(r"^[a-z0-9_:\-]+$")


def evidence_sha256(evidence: dict) -> str:
    canon = json.dumps(evidence, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def locus_display(taxonomy_type: str, locus: str) -> str:
    """For reading only, never matched on. A url locus through the study's one normalizer,
    which templates /venues/<id>; a segment locus as is when it holds only safe characters."""
    prefix = URL_LOCUS_TYPES.get(taxonomy_type)
    if prefix is not None and locus.startswith(prefix):
        return prefix + normalize_locus(locus[len(prefix):])
    return locus if SAFE_LOCUS.match(locus) else "<withheld>"


def ledger_rows(warehouse: pathlib.Path) -> int:
    import duckdb  # noqa: PLC0415

    con = duckdb.connect(str(warehouse), read_only=True)
    try:
        return int(con.execute("SELECT COUNT(*) FROM findings_ledger").fetchone()[0])
    finally:
        con.close()


def dump(path: pathlib.Path, obj: object) -> None:
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--population", required=True, help="control, rs_reseed_1, rs_reseed_2 or rs_mix")
    ap.add_argument("--arm-id", required=True)
    ap.add_argument("--pair", action="append", required=True, help="<pairing_id>:<arm pairing dir>")
    a = ap.parse_args()

    pop = a.population
    base_path = S / "freeze" / ("baseline.measured.json" if pop == "control" else f"baseline.measured.{pop}.json")
    seal_path = S / "freeze" / f"baseline_seal.{pop}.json"
    for p in (base_path, seal_path):
        if p.exists():
            raise SystemExit(f"refusing: {p} exists; a seal is written once")

    rows, empty, evidence, per_pairing, run_ids = [], [], {}, {}, {}
    for spec in a.pair:
        pairing, d = spec.split(":", 1)
        d = (S / d).resolve() if not pathlib.Path(d).is_absolute() else pathlib.Path(d)
        arm, _ = build_arm(d / "storage" / "events.duckdb", d / "warehouse.duckdb", a.arm_id, pairing, [])
        run_ids[pairing] = arm["run_id"]
        n_ledger = ledger_rows(d / "warehouse.duckdb")
        mine = []
        for f in sorted(arm["findings"], key=lambda f: (f["taxonomy_type"], f["finding_id"])):
            mine.append({"pairing_id": pairing, "taxonomy_type": f["taxonomy_type"],
                         "evidence_locus_sha256": locus_sha256(f["evidence_locus"]),
                         "locus_display": locus_display(f["taxonomy_type"], f["evidence_locus"]),
                         "finding_id": f["finding_id"], "evidence_sha256": evidence_sha256(f["evidence"]),
                         "run_id": arm["run_id"]})
            evidence[f"{pairing}:{f['finding_id']}"] = {"evidence_locus": f["evidence_locus"], "evidence": f["evidence"]}
        if not mine:
            empty.append(pairing)
        rows += mine
        per_pairing[pairing] = {"run_id": arm["run_id"], "n_ledger_rows": n_ledger, "n_rows": len(mine),
                                "n_excluded_not_target": arm["n_findings_excluded_not_target"]}
        if n_ledger - arm["n_findings_excluded_not_target"] != len(mine):
            raise SystemExit(f"REC-7 recount fails for {pairing}: {per_pairing[pairing]}")

    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()
    dump(base_path, {
        "_what": f"sealed control baseline, population {pop}; shape pinned by freeze/amendments/2026-10-06-amendment-1.json item 1",
        "_committed_form": "structure and hashes only: evidence_locus is committed as its sha256 (utf-8), evidence as the sha256 of its canonical JSON (sort_keys, no whitespace); full payloads untracked at runs/<arm_id>/baseline_evidence.json",
        "population": pop, "arm_id": a.arm_id, "written_utc": now,
        "baseline": rows, "pairings_with_no_findings": sorted(empty), "per_pairing": per_pairing,
    })
    sealed = hashlib.sha256(base_path.read_bytes()).hexdigest()
    loaded = load_baseline(base_path)  # detect.py's own reader; raises BaselineShapeError on a wrong shape
    if len(loaded) != len(rows):
        raise SystemExit(f"detect.load_baseline read {len(loaded)} keys, file has {len(rows)} rows (duplicate key)")

    ev_dir = S / "runs" / a.arm_id
    ev_dir.mkdir(parents=True, exist_ok=True)
    dump(ev_dir / "baseline_evidence.json", evidence)

    seal = {"_what": f"public sealing record for population {pop} (amendment 1 item 3); pass as detect.py --sealing-record",
            "population": pop, "baseline_path": str(base_path.relative_to(S)),
            "baseline_sealed_sha256": sealed, "sealed_utc": now, "control_arm_id": a.arm_id,
            "control_run_ids": run_ids}
    dump(seal_path, seal)

    log_path = S / "runs" / "run_log.json"
    log = json.loads(log_path.read_text()) if log_path.exists() else {"entries": []}
    log.setdefault("seals", {})[pop] = seal
    if pop == "control":
        log.update(baseline_sealed_sha256=sealed, baseline_sealed_utc=now, control_run_ids=run_ids)
    dump(log_path, log)

    mpath = S / "freeze" / "MANIFEST.json"
    m = json.loads(mpath.read_text())
    m.setdefault("baseline_seals", []).append({
        "population": pop, "baseline": {"path": str(base_path.relative_to(S)), "sha256": sealed},
        "seal_record": {"path": str(seal_path.relative_to(S)), "sha256": hashlib.sha256(seal_path.read_bytes()).hexdigest()},
        "sealed_utc": now, "_note": "spec 06 stage 2 record, appended by tools/seal_baseline.py"})
    dump(mpath, m)

    print(f"sealed {pop}: {base_path.relative_to(S)} sha256 {sealed} at {now}")
    for k, v in per_pairing.items():
        print(f"  {k}: run {v['run_id']}, {v['n_rows']} rows ({v['n_ledger_rows']} ledger, {v['n_excluded_not_target']} not target)")
    print(f"  pairings_with_no_findings: {sorted(empty)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
