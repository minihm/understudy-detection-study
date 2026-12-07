"""The public export. Reads ONLY the fields `export_schema.json` enumerates.

Structurally mirrors the engine's calibration whitelist: the field list is data, the
builder iterates it, and there is no passthrough of unlisted columns. A field that is not
in the schema cannot reach the output, because nothing in this file can name one.
"""

from __future__ import annotations

import argparse
import csv
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).parent
SCHEMA = json.loads((HERE / "export_schema.json").read_text())
FIELDS = [f["name"] for f in SCHEMA["fields"]]


def build_rows(aggregates: list[dict]) -> list[dict]:
    """One row per (arm, defect), carrying exactly the enumerated fields.

    The dict comprehension over FIELDS is the whitelist: an unlisted key in `aggregates`
    is dropped silently because it is never looked up.
    """
    return [{k: agg.get(k, "") for k in FIELDS} for agg in aggregates]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--aggregates", type=pathlib.Path, required=True)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    a = ap.parse_args()
    rows = build_rows(json.loads(a.aggregates.read_text())["aggregates"])
    with a.out.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows, {len(FIELDS)} whitelisted fields -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
