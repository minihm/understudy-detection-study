"""Module 1 done-criterion check: defect_record.example.json validates against
defect_record.schema.json.

One-off script, not a test suite (module 1 runs none). Run from the study repo root:

    .venv/bin/python design/validate_examples.py

It does 2 things. The first is the done criterion: every record in the example file
validates. The second is the reason this file is longer than 3 lines: a schema that
accepts everything would also pass the first check, so the negative cases below assert
that each constraint the schema exists to enforce actually rejects what it claims to.
That is the same discipline the engine repo's collision-pair convention applies to cache
keys and grouping identities, applied here to a validator.
"""

from __future__ import annotations

import copy
import json
import pathlib
import sys

from jsonschema import Draft202012Validator

HERE = pathlib.Path(__file__).parent
SCHEMA = json.loads((HERE / "defect_record.schema.json").read_text())
EXAMPLES = json.loads((HERE / "defect_record.example.json").read_text())

validator = Draft202012Validator(SCHEMA)
print("jsonschema call: Draft202012Validator(schema).validate(record) per record")
print(f"schema:   design/defect_record.schema.json")
print(f"examples: design/defect_record.example.json ({len(EXAMPLES)} records)\n")

failures = 0

# --- 1. the done criterion -----------------------------------------------------
print("POSITIVE: every example record validates")
for record in EXAMPLES:
    errors = sorted(validator.iter_errors(record), key=lambda e: e.path)
    if errors:
        failures += 1
        print(f"  FAIL  {record['defect_id']}")
        for e in errors:
            print(f"          {list(e.path)}: {e.message}")
    else:
        print(f"  ok    {record['defect_id']}")

dose_types = {r["dose"]["dose_type"] for r in EXAMPLES}
for required in ("failure_probability", "scope"):
    if required in dose_types:
        print(f"  ok    at least 1 {required} record present")
    else:
        failures += 1
        print(f"  FAIL  no {required} record present")

# --- 2. the schema is not vacuous ----------------------------------------------
# Each case mutates a known-good record in exactly 1 way and must be REJECTED.
base_multi = copy.deepcopy(EXAMPLES[0])   # 3 pairings, no reachable_only_via
base_single = copy.deepcopy(EXAMPLES[1])  # 1 pairing, has reachable_only_via


def mutate(record: dict, **_unused) -> dict:
    return copy.deepcopy(record)


def drop_prototype(r: dict) -> dict:
    r["location"]["url_path"] = "/prototype/v11"
    return r


def use_ab_pair_in_pairings(r: dict) -> dict:
    r["pairings"] = ["ab-pair"]
    r["reachable_only_via"] = "ab-pair"
    return r


def use_ab_pair_in_coverage(r: dict) -> dict:
    r["coverage_evidence"][0]["pairing_id"] = "ab-pair"
    return r


def single_pairing_missing_constraint(r: dict) -> dict:
    del r["reachable_only_via"]
    return r


def multi_pairing_asserting_constraint(r: dict) -> dict:
    r["reachable_only_via"] = "activation-default"
    return r


def off_scale_dose(r: dict) -> dict:
    r["dose"]["value"] = 0.37
    return r


def severity_label_dose(r: dict) -> dict:
    r["dose"] = {"dose_type": "severity", "value": "critical"}
    return r


def ab_paired_delta_expectation(r: dict) -> dict:
    r["expected_taxonomy_types"] = ["ab_paired_delta"]
    return r


def empty_coverage(r: dict) -> dict:
    r["coverage_evidence"] = []
    return r


def single_surface_with_k_two(r: dict) -> dict:
    r["dose"]["k"] = 2
    return r


NEGATIVE = [
    (base_multi, drop_prototype, "a /prototype/ site is refused (ab-pair drop)"),
    (base_single, use_ab_pair_in_pairings, "ab-pair is refused in pairings"),
    (base_multi, use_ab_pair_in_coverage, "ab-pair is refused in coverage_evidence"),
    (base_single, single_pairing_missing_constraint, "1 pairing without reachable_only_via is refused"),
    (base_multi, multi_pairing_asserting_constraint, "many pairings with reachable_only_via is refused"),
    (base_multi, off_scale_dose, "an off-scale failure probability is refused"),
    (base_multi, severity_label_dose, "a subjective severity dose is refused"),
    (base_multi, ab_paired_delta_expectation, "ab_paired_delta as an expected signal is refused"),
    (base_multi, empty_coverage, "empty coverage_evidence is refused (blindness)"),
    (base_single, single_surface_with_k_two, "single_surface with k of 2 is refused"),
]

print("\nNEGATIVE: each constraint actually rejects")
for base, mutation, label in NEGATIVE:
    bad = mutation(copy.deepcopy(base))
    if validator.is_valid(bad):
        failures += 1
        print(f"  FAIL  accepted what it should reject: {label}")
    else:
        print(f"  ok    {label}")

print()
if failures:
    print(f"{failures} check(s) failed")
    sys.exit(1)
print(f"all checks passed ({len(EXAMPLES)} records, {len(NEGATIVE)} negative cases)")
