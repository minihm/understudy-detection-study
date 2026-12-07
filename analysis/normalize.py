"""The ONE normalization used on both sides of every comparison in this study.

Spec 04 requires that the defect side and the finding side be normalized identically, by
a single shared function, and that the rule be stated completely so no fuzzy matching can
creep in. This module is that function. `matching_table.json` documents it; `detect.py`,
`reach.py` and every assertion import it. Nothing re-implements it.

Why that is a hard requirement rather than tidiness: the engine repo's own history carries
two separate bugs where one side of a comparison was normalized and the other was not, and
CLAUDE.md's symmetric-token-set rule exists because of them. A second copy of this logic
that drifts by one rule is indistinguishable from a detection result.

THE RULE, complete. Applied in this order:

1. Strip the scheme and host if present, keeping the path. A finding's locus is already a
   path; a URL captured from a live page may not be.
2. Strip any query string and fragment.
3. Lowercase.
4. Collapse repeated slashes.
5. Strip the trailing slash, EXCEPT for the root path, which stays "/".
6. Template the ONE declared dynamic segment family: a path whose first segment is
   "venues" and which has exactly one more segment becomes "/venues/<id>".

And nothing else. In particular there is no stemming, no plural folding, no prefix
matching, and no similarity. `/plans` and `/plan` are DIFFERENT loci after normalization
and must stay so; `/Plans/` and `/plans` are the SAME locus. Both cases are pinned by
collision-pair tests in the fixture, because a rule that merges too much and a rule that
merges too little fail in opposite directions and only one of them looks like a bug.

Rule 6 is the only rule that could be accused of fuzziness, so it is deliberately narrow:
one hardcoded family, declared in `matching_table.json`, requiring an exact segment count.
It exists because the study's venue defect is sited at the pattern `/venues/<id>` while the
engine records concrete ids like
`/venues/conf_ovt_ovt_008a2b97-91a8-4583-9df8-68addba7b748_osm_osm_node_11495014794`.
Without it that defect could never match and would score a guaranteed miss.
"""

from __future__ import annotations

import re

# Declared dynamic-segment families. Exactly one, deliberately. Adding a second is a
# change to the frozen criterion and belongs in a module 6 revision, not here.
_DYNAMIC_FAMILIES: tuple[tuple[str, str], ...] = (("venues", "/venues/<id>"),)

_SCHEME_HOST = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://[^/]*")
_MULTISLASH = re.compile(r"/{2,}")


def normalize_locus(raw: str) -> str:
    """Normalize a url path or a finding locus. Used on BOTH sides, always."""
    if raw is None:
        return ""
    s = str(raw).strip()
    s = _SCHEME_HOST.sub("", s)
    for cut in ("?", "#"):
        if cut in s:
            s = s.split(cut, 1)[0]
    s = s.lower()
    if not s.startswith("/"):
        s = "/" + s
    s = _MULTISLASH.sub("/", s)
    if len(s) > 1:
        s = s.rstrip("/") or "/"

    segments = [seg for seg in s.split("/") if seg]
    for family, template in _DYNAMIC_FAMILIES:
        # Exact segment count required: /venues/<id> templates, /venues does not, and
        # /venues/<id>/reviews does not either. A looser check here would silently
        # swallow deeper routes into one locus.
        if len(segments) == 2 and segments[0] == family:
            return template
    return s


def normalize_element(raw: str | None) -> str:
    """Element identity: an eid or an accessible name.

    Lowercased and whitespace-collapsed, and NOTHING else. Deliberately not run through
    `normalize_locus`: an element name is not a path, and pushing it through path rules
    would strip a leading slash from a label like "/ Home" or template a name containing
    "venues". Separate concerns, separate functions, stated so a reader does not assume
    one function serves both.
    """
    if raw is None:
        return ""
    return " ".join(str(raw).split()).lower()


def is_route_level(element: str | None) -> bool:
    """The `(route)` sentinel from module 2 means the defect targets no element.

    Route-level defects match on locus alone, which is coherent with the only 2 generators
    that localize at all (`findability_gap`, `confusion_topology`) carrying a url_pattern
    and no element.
    """
    return normalize_element(element) == "(route)"
