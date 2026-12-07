"""Classify each seeded defect's outcome as hit, near miss, miss, or false positive.

Reads exported run records, applies `matching_table.json`, and writes
`detection_outcomes.csv` and `false_positives.csv`. Nothing during a run writes a
detection judgment anywhere: the verdict is a derived view computed here, which is the
event-sourcing rule applied to the study's own output.

    python3 analysis/detect.py --fixture
    python3 analysis/detect.py --arms runs/ --out analysis/out/ \
        --baseline freeze/baseline.measured.json --sealing-record runs/run_log.json
    python3 analysis/detect.py --arms pilot/ --out pilot/out/ --empty-baseline-pilot   # module 5 only

THE MATCHING RULE DISPATCHES ON LOCALIZATION CLASS, because 7 of the 9 candidate
generators encode no location in `evidence_locus` and a single rule cannot serve them all.
`findability_gap` and `confusion_topology` carry a url_pattern in their identity.
`rage_click` carries its location only inside `evidence.incident_by_session`. The
remaining 6 carry none at all and are never scored as hits.

EVIDENCE BEATS IDENTITY, in both directions. A seeded-arm finding whose evidence
implicates a seeded defect is a hit even when its (pairing, taxonomy_type, locus) triple
is on the baseline. `finding_id` is a hash over the locus, and `rage_click`'s locus is
archetype-scoped, so a baseline rage_click and a seeded one in the same segment share one
id while describing clicks on different elements. Matching on identity would score the
seeded defect a miss every time the control arm emitted a rage_click in that segment.
"""

from __future__ import annotations

import argparse
import csv
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from normalize import is_route_level, normalize_element, normalize_locus  # noqa: E402

HERE = pathlib.Path(__file__).parent
TABLE = json.loads((HERE / "matching_table.json").read_text())

LOCUS_LOCALIZED = frozenset(TABLE["localization_classes"]["locus_localized"]["generators"])
EVIDENCE_LOCALIZED = frozenset(TABLE["localization_classes"]["evidence_localized"]["generators"])
UNLOCALIZED = frozenset(TABLE["localization_classes"]["unlocalized"]["generators"])

VERDICTS = ("hit", "near_miss_wrong_type", "near_miss_wrong_element", "miss")


def locus_of(finding: dict) -> str:
    """The normalized location a finding's IDENTITY carries, or "" when it carries none.

    `confusion_topology` prefixes its locus with "confusion:"; stripping that is a declared
    rule in the matching table, not a heuristic. Everything else locus-localized uses the
    bare url_pattern.
    """
    t = finding["taxonomy_type"]
    if t not in LOCUS_LOCALIZED:
        return ""
    raw = str(finding.get("evidence_locus", ""))
    if raw.startswith("confusion:"):
        raw = raw[len("confusion:") :]
    return normalize_locus(raw)


def evidence_elements(finding: dict) -> set[str]:
    """Every element a finding's EVIDENCE names, normalized. Empty when it names none."""
    out: set[str] = set()
    ev = finding.get("evidence") or {}
    for entry in (ev.get("incident_by_session") or {}).values():
        if not isinstance(entry, dict):
            continue
        for key in ("eid", "target_name"):
            if entry.get(key):
                out.add(normalize_element(entry[key]))
    return out


def classify(finding: dict, defect: dict) -> str | None:
    """One finding against one defect. None means "not about this defect at all"."""
    t = finding["taxonomy_type"]
    expected = set(defect["expected_taxonomy_types"])
    d_locus = normalize_locus(defect["location"]["url_path"])
    d_elem = normalize_element(defect["location"]["element"])
    route_level = is_route_level(defect["location"]["element"])

    if t in UNLOCALIZED:
        return None  # corroborating at most, never scored. Handled by the caller.

    if t in LOCUS_LOCALIZED:
        if locus_of(finding) != d_locus:
            return None
        # A locus-localized type cannot name an element, so for an element-sited defect
        # the locus match is the strongest statement available. Counted as a hit when the
        # type was expected: the alternative, demanding element evidence a generator
        # structurally cannot produce, would score every such defect a guaranteed miss.
        return "hit" if t in expected else "near_miss_wrong_type"

    if t in EVIDENCE_LOCALIZED:
        named = evidence_elements(finding)
        if route_level:
            # No element to match. Fall back to the finding's own url evidence if it has
            # any; a rage_click finding that names no element and no url cannot be
            # attributed to a route-level defect at all.
            urls = {normalize_locus(u) for u in (finding.get("evidence") or {}).get("url_patterns", [])}
            if d_locus in urls:
                return "hit" if t in expected else "near_miss_wrong_type"
            return None
        if d_elem in named:
            return "hit" if t in expected else "near_miss_wrong_type"
        # Same page, different element: a near miss only when the type was expected and
        # the finding is demonstrably on the defect's page. Without page evidence it is
        # not about this defect.
        urls = {normalize_locus(u) for u in (finding.get("evidence") or {}).get("url_patterns", [])}
        if t in expected and d_locus in urls and named:
            return "near_miss_wrong_element"
        return None

    return None


def locus_sha256(locus: str) -> str:
    """The committed form of an evidence_locus (freeze amendment 1, item 1).

    A url-localized locus carries the engine's raw url_pattern, and for a venue page that
    is a third-party venue id (`confusion:/venues/conf_ovt_..._osm_osm_node_...`). The
    sealed baseline is committed publicly and cannot be corrected once sealed, so it
    carries the sha256 of the locus, never the locus, and every comparison hashes the
    finding's side the same way.
    """
    import hashlib

    return hashlib.sha256(str(locus).encode("utf-8")).hexdigest()


def baseline_key(pairing: str, finding: dict) -> tuple[str, str, str]:
    return (pairing, finding["taxonomy_type"], locus_sha256(str(finding.get("evidence_locus", ""))))


def classify_arm(arm: dict, baseline: dict | None) -> tuple[list[dict], list[dict]]:
    """One arm. Returns (outcome rows, false-positive rows)."""
    outcomes, fps = [], []
    findings = arm["findings"]
    defects = arm["defects"]
    pairing = arm["pairing_id"]
    is_control = not defects

    claimed: set[int] = set()
    for defect in defects:
        best, matched_ids = "miss", []
        for i, f in enumerate(findings):
            v = classify(f, defect)
            if v is None:
                continue
            claimed.add(i)
            matched_ids.append(f.get("finding_id", ""))
            if VERDICTS.index(v) < VERDICTS.index(best) or best == "miss":
                best = v if best == "miss" else min(best, v, key=VERDICTS.index)
        corroborating = [
            f.get("finding_id", "") for f in findings if f["taxonomy_type"] in UNLOCALIZED
        ]
        reached = arm.get("reached", {}).get(defect["defect_id"])
        outcomes.append(
            {
                "arm_id": arm["arm_id"],
                "pairing_id": pairing,
                "defect_id": defect["defect_id"],
                "class_id": defect["class_id"],
                "dose_type": defect["dose"]["dose_type"],
                "dose": defect["dose"].get("value", defect["dose"].get("level_id", "")),
                "verdict": best,
                "matched_finding_ids": ";".join(sorted(x for x in matched_ids if x)),
                "corroborating_finding_ids": ";".join(sorted(x for x in corroborating if x)),
                "n_sessions": arm.get("n_sessions", ""),
                "n_reached": "" if reached is None else reached,
            }
        )

    # False positives exist only in seeded arms. A control-arm finding is the baseline's
    # business, and counting it here is the circularity that would drive the false
    # positive rate to 0 by construction: the control arm cannot both define what is
    # normal and measure how often normal is wrong.
    if not is_control:
        for i, f in enumerate(findings):
            if i in claimed or f["taxonomy_type"] in UNLOCALIZED:
                continue
            on_baseline = bool(baseline) and baseline_key(pairing, f) in baseline
            if on_baseline:
                continue
            fps.append(
                {
                    "arm_id": arm["arm_id"],
                    "pairing_id": pairing,
                    "finding_id": f.get("finding_id", ""),
                    "taxonomy_type": f["taxonomy_type"],
                    "evidence_locus": f.get("evidence_locus", ""),
                    "normalized_locus": locus_of(f),
                }
            )
    return outcomes, fps


class BaselineSealError(SystemExit):
    """Raised instead of classifying a seeded arm against a baseline that is missing,
    unsealed, or altered. Spec 04, Done criteria."""


def sha256_of(path: pathlib.Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def resolve_baseline(
    arms: list[dict],
    baseline_path: pathlib.Path | None,
    sealing_record: pathlib.Path | None,
    empty_baseline_pilot: bool,
) -> tuple[dict | None, dict]:
    """The baseline to classify against, and a provenance record saying where it came from.

    REFUSES (spec 04, Done criteria) to classify any seeded arm unless the baseline file
    exists AND its sha256 matches `baseline_sealed_sha256` in the sealing record (module 7
    writes that into runs/run_log.json at the seal). It never defaults to an empty
    baseline: that would score every pre-existing finding as a false positive, the failure
    the baseline exists to prevent. Until 2026-10-01 this function did not exist and a
    missing baseline was silently treated as none (docs/escalations/003).

    The one exception is NAMED, not defaulted: `empty_baseline_pilot` classifies with an
    explicitly empty baseline and records that it did. Module 5's smoke pilot uses it
    (founder decision, 2026-10-01): pilot data is discarded, and the sealed baseline
    protects the real false positive rate, not a smoke run. It cannot be combined with a
    baseline path, so a real classification cannot quietly take the pilot route.
    """
    seeded = [a["arm_id"] for a in arms if a.get("defects")]
    if empty_baseline_pilot:
        if baseline_path is not None or sealing_record is not None:
            raise BaselineSealError(
                "BaselineSealError: --empty-baseline-pilot cannot be combined with "
                "--baseline or --sealing-record"
            )
        return {}, {"baseline_mode": "explicit_empty_pilot", "seeded_arms": seeded,
                    "note": "module 5 smoke pilot only; never valid for a study arm"}
    if not seeded:
        return load_baseline(baseline_path), {"baseline_mode": "control_only_no_seal_needed"}
    if baseline_path is None or not baseline_path.exists():
        raise BaselineSealError(
            f"BaselineSealError: refusing to classify seeded arms {seeded}: baseline file "
            f"{baseline_path} is missing"
        )
    if sealing_record is None or not sealing_record.exists():
        raise BaselineSealError(
            f"BaselineSealError: refusing to classify seeded arms {seeded}: sealing record "
            f"{sealing_record} is missing"
        )
    sealed = json.loads(sealing_record.read_text()).get("baseline_sealed_sha256")
    actual = sha256_of(baseline_path)
    if not sealed or sealed != actual:
        raise BaselineSealError(
            f"BaselineSealError: refusing to classify seeded arms {seeded}: baseline sha256 "
            f"{actual} does not match the sealing record's {sealed!r}"
        )
    return load_baseline(baseline_path), {"baseline_mode": "sealed", "baseline_sha256": actual}


class BaselineShapeError(SystemExit):
    """Raised instead of loading a baseline file whose shape is not the pinned one.

    Until freeze amendment 1 (2026-10-06, dry reads 09 #1 and 10 #2), any other shape
    loaded as an EMPTY baseline with no error, which scores every recurring control
    finding as a false positive.
    """


BASELINE_ROW_KEYS = ("pairing_id", "taxonomy_type", "evidence_locus_sha256")


def load_baseline(path: pathlib.Path | None) -> dict | None:
    """The sealed baseline, keyed (pairing_id, taxonomy_type, sha256 of evidence_locus).

    The pinned shape (freeze amendment 1): an object with a `baseline` list, each row
    carrying BASELINE_ROW_KEYS, and a `pairings_with_no_findings` list. Anything else
    RAISES BaselineShapeError.
    """
    if path is None or not path.exists():
        return None
    raw = json.loads(path.read_text())
    if not isinstance(raw, dict):
        raise BaselineShapeError(f"BaselineShapeError: {path} is a {type(raw).__name__}, not an object")
    rows, empty = raw.get("baseline"), raw.get("pairings_with_no_findings")
    if not isinstance(rows, list) or not isinstance(empty, list):
        raise BaselineShapeError(
            f"BaselineShapeError: {path} must carry a 'baseline' list and a "
            f"'pairings_with_no_findings' list; got {type(rows).__name__} and {type(empty).__name__}"
        )
    bad = [i for i, r in enumerate(rows)
           if not isinstance(r, dict) or any(not isinstance(r.get(k), str) or not r.get(k) for k in BASELINE_ROW_KEYS)]
    if bad:
        raise BaselineShapeError(
            f"BaselineShapeError: {path} rows {bad[:10]} lack one of {BASELINE_ROW_KEYS}"
        )
    return {(r["pairing_id"], r["taxonomy_type"], r["evidence_locus_sha256"]): r for r in rows}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", action="store_true")
    ap.add_argument("--arms", type=pathlib.Path)
    ap.add_argument("--baseline", type=pathlib.Path)
    ap.add_argument("--sealing-record", type=pathlib.Path,
                    help="JSON carrying baseline_sealed_sha256 (module 7: runs/run_log.json)")
    ap.add_argument("--empty-baseline-pilot", action="store_true",
                    help="module 5 smoke pilot ONLY: classify with an explicit empty baseline")
    ap.add_argument("--out", type=pathlib.Path, default=HERE / "out")
    args = ap.parse_args()

    if args.fixture:
        # The fixture's baseline is a test input, not a sealed study baseline, so the
        # seal check does not apply; the refusal itself is tested in check_done_criteria.
        src = HERE / "fixture" / "arms.json"
        arms = json.loads(src.read_text())["arms"]
        baseline = load_baseline(HERE / "fixture" / "baseline.json")
        provenance = {"baseline_mode": "fixture"}
        out = HERE / "fixture"
    else:
        if not args.arms:
            raise SystemExit("--arms or --fixture required")
        src = args.arms / "arms.json"
        arms = json.loads(src.read_text())["arms"]
        # Resolved BEFORE the output directory is touched, so a refusal writes nothing.
        baseline, provenance = resolve_baseline(
            arms, args.baseline, args.sealing_record, args.empty_baseline_pilot
        )
        out = args.out
    out.mkdir(parents=True, exist_ok=True)
    if not args.fixture:
        (out / "classification_provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
        print(f"baseline: {provenance['baseline_mode']}")

    outcomes, fps = [], []
    for arm in arms:
        o, f = classify_arm(arm, baseline)
        outcomes += o
        fps += f

    oc = out / ("detection_outcomes.csv" if not args.fixture else "detection_outcomes.actual.csv")
    fc = out / ("false_positives.csv" if not args.fixture else "false_positives.actual.csv")
    with oc.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(outcomes[0].keys()))
        w.writeheader()
        for r in sorted(outcomes, key=lambda r: (r["arm_id"], r["defect_id"])):
            w.writerow(r)
    with fc.open("w", newline="") as fh:
        w = csv.DictWriter(
            fh,
            fieldnames=["arm_id", "pairing_id", "finding_id", "taxonomy_type",
                        "evidence_locus", "normalized_locus"],
        )
        w.writeheader()
        for r in sorted(fps, key=lambda r: (r["arm_id"], r["finding_id"])):
            w.writerow(r)
    # Unlocalized findings per arm, reported as their OWN figure (founder ruling 2026-10-03,
    # REC-2). They are correctly excluded from false positives: a finding with no location
    # cannot be attributed to a defect or to its absence. But a difference in how many of
    # them control and seeded arms emit is informative, and it was invisible.
    uc = out / ("unlocalized_by_arm.csv" if not args.fixture else "unlocalized_by_arm.actual.csv")
    with uc.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["arm_id", "pairing_id", "n_findings", "n_unlocalized",
                                           "unlocalized_by_type", "n_excluded_not_target"])
        w.writeheader()
        for arm in sorted(arms, key=lambda a: a["arm_id"]):
            types = sorted(f["taxonomy_type"] for f in arm["findings"] if f["taxonomy_type"] in UNLOCALIZED)
            w.writerow({"arm_id": arm["arm_id"], "pairing_id": arm["pairing_id"],
                        "n_findings": len(arm["findings"]), "n_unlocalized": len(types),
                        "unlocalized_by_type": json.dumps({t: types.count(t) for t in sorted(set(types))}),
                        # findings about surfaces outside the target, dropped by load_engine.py (A10)
                        "n_excluded_not_target": arm.get("n_findings_excluded_not_target", 0)})
    print(f"{len(outcomes)} outcome rows -> {oc}")
    print(f"{len(fps)} false-positive rows -> {fc}")
    print(f"{len(arms)} unlocalized-count rows -> {uc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
