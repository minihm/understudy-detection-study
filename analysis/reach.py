"""`reached_site` per session, measured independently of whether any finding fired.

A session reached a defect's site when that session's own events show it at the defect's
normalized url_path, and for element-sited defects acting on the recorded element. Uses
the SAME normalize.py functions the matching table uses, on both sides.

Why this is frozen with the criterion: deciding after the run which sessions did not count
is exactly what the freeze prevents. And why it exists at all: a session that never
arrived at the site leaves the DETECTION denominator and enters the REACH denominator, so
a budget-constrained miss is visible as a budget problem instead of being hidden inside a
depressed true positive rate. A larger step margin would only hide the same effect.
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from normalize import is_route_level, normalize_element, normalize_locus  # noqa: E402


def reached_site(session_events: list[dict], defect: dict) -> int:
    """1 when this session reached the defect's site, else 0."""
    target = normalize_locus(defect["location"]["url_path"])
    element = normalize_element(defect["location"]["element"])
    # A scope defect's site is its DESTINATION, and reaching it means arriving there
    # (founder ruling 2026-10-04, escalation 005 A3). Its element is the nav ENTRY that
    # was removed, and acting on that entry while already at the destination is not
    # exposure: in module 0 it was 11 of 75 sessions against 64 of 75 that arrived.
    scope = defect.get("dose", {}).get("dose_type") == "scope"
    route_level = scope or is_route_level(defect["location"]["element"])

    at_site = False
    for ev in session_events:
        if ev.get("kind") != "ptext":
            continue
        if normalize_locus(ev.get("url_pattern", "")) == target:
            at_site = True
            break
    if not at_site:
        return 0
    if route_level:
        return 1
    # Element-sited: arriving at the page is not enough, the persona must have acted on
    # the element. A defect in a control nobody touched is not a detection failure.
    for ev in session_events:
        if ev.get("kind") not in ("decision", "click"):
            continue
        if normalize_locus(ev.get("url_pattern", "")) != target:
            continue
        for key in ("target_eid", "eid", "target_name"):
            if ev.get(key) and normalize_element(ev[key]) == element:
                return 1
    return 0


def reach_zero_by_construction(defect: dict) -> bool:
    """True for a TOTAL-scope defect (scope dose with k equal to N).

    Founder ruling, 2026-10-01 (escalation 003, A3). Total scope removes every entry point,
    so no persona can reach the site through the interface and reached_site is 0 for every
    session BY CONSTRUCTION. That is the signal's structure, not a budget limit and not a
    defect in this instrument. Treating it as a floor effect would condition detection on
    a reach that cannot happen and drop the defect from the detection denominator, the
    same confound this instrument exists to prevent, arriving from the other direction.
    Spec 06, output 6.
    """
    dose = defect.get("dose", {})
    return dose.get("dose_type") == "scope" and dose.get("k") is not None and dose.get("k") == dose.get("n")


def rates(rows: list[dict], defect: dict | None = None) -> dict:
    """The 2 rates, reported separately and NEVER collapsed into one number.

    Collapsing them hides a budget-constrained miss inside the true positive rate, which
    is the floor effect this separation exists to prevent.

    For a total-scope defect (reach_zero_by_construction), zero reach is EXPECTED: it is
    reported and flagged, and the detection rate is taken over ALL sessions, because there
    is no reached subset to condition on and its absence is not a measurement failure.
    """
    if defect is not None and reach_zero_by_construction(defect):
        n = len(rows)
        reached = sum(int(r["reached_site"]) for r in rows)
        detected = sum(1 for r in rows if int(r.get("detected", 0)))
        return {
            "n_sessions": n,
            "n_reached": reached,
            "reach_rate": (reached / n) if n else None,
            "reach_zero_by_construction": True,
            "_reach_rate_is": "0 by construction at total scope: every entry point is removed, so the site cannot be reached through the interface (spec 06)",
            "n_detected": detected,
            "detection_rate": (detected / n) if n else None,
            "_detection_rate_is": "over ALL sessions, since at total scope there is no reached subset to condition on",
            "detection_rate_given_reached": None,
            "_never_collapsed": True,
        }
    n = len(rows)
    reached = sum(int(r["reached_site"]) for r in rows)
    detected_given_reached = sum(
        1 for r in rows if int(r["reached_site"]) and int(r.get("detected", 0))
    )
    return {
        "n_sessions": n,
        "n_reached": reached,
        "reach_rate": (reached / n) if n else None,
        "_reach_rate_is": "a property of the budget, the pairing and the site's depth",
        "n_detected_given_reached": detected_given_reached,
        "detection_rate_given_reached": (detected_given_reached / reached) if reached else None,
        "_detection_rate_is": "a property of the instrument's ability to notice a defect it was exposed to",
        "_never_collapsed": True,
    }
