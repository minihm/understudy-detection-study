"""Refuse an arm whose target assets differ from the coverage run's (freeze amendment 1, item 6).

    python3 tools/check_target_assets.py [--json]

The target serves background video from `web/public/bg`, untracked in the target repo, so
its commit hash does not describe it (spec 00). This recomputes `manifest_sha256` exactly
as module 0 did, sha256 over the canonical entry list (json, sort_keys, no whitespace),
each entry {name, is_symlink, size_bytes, resolved_size_bytes, target}, sorted by name,
and compares it with `probes/coverage_run_provenance.json` `target_assets_manifest_sha256`.
Read-only. Exit 0 on a match, 1 on a mismatch, which refuses the arm.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import sys

S = pathlib.Path(__file__).resolve().parent.parent
TARGET = pathlib.Path("/Users/minihm/Downloads/travel_intel/place_intel_recon")


def entries(root: pathlib.Path) -> list[dict]:
    out = []
    for p in sorted(root.iterdir(), key=lambda p: p.name):
        link = p.is_symlink()
        # size_bytes follows symlinks, as module 0 recorded it (verified against its manifest)
        out.append({"name": p.name, "is_symlink": link, "size_bytes": p.stat().st_size if p.exists() else None,
                    "resolved_size_bytes": p.stat().st_size if p.exists() else None,
                    "target": os.readlink(p) if link else None})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rec = json.loads((S / "probes/coverage-run/_target_assets_manifest.json").read_text())
    want = json.loads((S / "probes/coverage_run_provenance.json").read_text())["target_assets_manifest_sha256"]
    e = entries(TARGET / rec["path"])
    got = hashlib.sha256(json.dumps(e, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    res = {"target_assets_manifest_sha256": got, "expected": want, "n_entries": len(e), "match": got == want}
    print(json.dumps(res) if a.json else f"target assets {'MATCH' if res['match'] else 'MISMATCH'}: {got} ({len(e)} entries), expected {want}")
    return 0 if res["match"] else 1


if __name__ == "__main__":
    sys.exit(main())
