"""Write the 6 coverage-pass configs.

Spec: specs/00-probes.md, probe 3 pass table.

Each config is cloned from its historical source config under the engine's
targets/travel-intel/ and modified ONLY in the fields spec 00 names: storage
paths into the study repo, n 25, seed 42, sessions_per_persona 3 (retention
pinned at 1 by the engine's own ValidationError), and the retention pairing's
persona_memory_db_path redirected out of the engine repo.

Everything else, including session_limits and the ab_pair variant block, comes
through verbatim from the historical source, because mode and limits are what
make a pairing the pairing the study will actually run.

Writes nothing inside the engine repo.
"""

from __future__ import annotations

import json
import pathlib
import sys

ENGINE = pathlib.Path("<engine>")
STUDY = pathlib.Path(".")
COV = STUDY / "probes" / "coverage-run"
TARGETS = ENGINE / "targets" / "travel-intel"

SEED = 42
N = 25
REPLICATES = 3

# pairing_id -> source config filename
PASSES = {
    "acquisition": "run.json",
    "activation-default": "run-activation.json",
    "retention-default": "run-retention.json",
    "activation-full-day-plan": "run-full-day-plan.json",
    "activation-search-stress": "run-search-stress-test.json",
    "ab-pair": "run-ab-pair.json",
}


def main() -> int:
    COV.mkdir(parents=True, exist_ok=True)
    written = []

    for pairing_id, source_name in PASSES.items():
        cfg = json.loads((TARGETS / source_name).read_text())

        storage = COV / f"storage-{pairing_id}"
        cfg["storage_path"] = str(storage)
        cfg["decision_cache_path"] = str(storage / "cache.duckdb")

        cfg["n"] = N
        cfg.setdefault("population", {})["n"] = N
        cfg["seed"] = SEED

        # Retention is pinned at 1 by the engine: PersonaMemoryStore is keyed by
        # (persona_id, app_id) with no replicate dimension, so replicates would
        # race on one memory record. Setting it explicitly rather than omitting,
        # so the config states the constraint instead of relying on a default.
        if cfg["mode"] == "retention":
            cfg["sessions_per_persona"] = 1
            # Historical value points INSIDE the engine repo and retention mode
            # writes to it. Redirect or violate the read-only rule.
            cfg["persona_memory_db_path"] = str(COV / "persona_memory-coverage.duckdb")
        else:
            cfg["sessions_per_persona"] = REPLICATES

        # Acquisition mode refuses intent_library_path at config load
        # (orchestrator.py:594-598). Its library is fixed in engine code.
        if cfg["mode"] == "acquisition":
            cfg.pop("intent_library_path", None)

        # Intent library paths in the source configs are repo-relative; the CLI
        # runs from the engine root, so they resolve. Left verbatim.
        out = COV / f"run-coverage-{pairing_id}.json"
        out.write_text(json.dumps(cfg, indent=2) + "\n")
        storage.mkdir(parents=True, exist_ok=True)

        written.append({
            "pairing_id": pairing_id,
            "source_config": source_name,
            "mode": cfg["mode"],
            "intent_library_path": cfg.get("intent_library_path", "(engine ACQUISITION_INTENTS)"),
            "n": cfg["n"],
            "sessions_per_persona": cfg["sessions_per_persona"],
            "seed": cfg["seed"],
            "session_limits": cfg["session_limits"],
            "has_ab_block": "ab" in cfg,
            "persona_memory_db_path": cfg.get("persona_memory_db_path"),
            "config_path": str(out),
        })

    (COV / "_pass_plan.json").write_text(json.dumps(written, indent=2) + "\n")
    for w in written:
        variants = 2 if w["has_ab_block"] else 1
        sessions = w["n"] * variants * w["sessions_per_persona"]
        print(f"  {w['pairing_id']:26s} mode={w['mode']:12s} m={w['sessions_per_persona']} "
              f"variants={variants} sessions={sessions:3d}")
    total = sum(w["n"] * (2 if w["has_ab_block"] else 1) * w["sessions_per_persona"] for w in written)
    print(f"  {'TOTAL':26s} {total} sessions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
