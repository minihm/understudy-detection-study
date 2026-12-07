"""Inference-spend accounting for the study's own CLI sessions.

Exists because module 0 shipped with a cost figure that was wrong by a factor of
nearly 3. The engine reported 40.49 dollars; real spend was 115. The engine's
number was never wrong about what it measured, it simply measured only the
engine, and nothing measured the other 65 percent.

This reads the CLI transcripts (main session plus every subagent) and reports
WEIGHTED TOKENS, the cost-relevant quantity, rather than raw token counts. Run it
at the start and end of a module and the difference is that module's inference
spend.

    python3 tools/inference_cost.py --since 2026-09-15 --until 2026-09-18
    python3 tools/inference_cost.py --by-day
    python3 tools/inference_cost.py --by-agent
    python3 tools/inference_cost.py --project=<dir> --session 93000621 [--session ...]

SESSIONS, NOT DAYS, BOUND A MODULE (fixed 2026-10-03, escalation 004). --since and --until
compare calendar days unless given a full timestamp, so on a day 2 modules share, a day
window counts both: module 6's first gate read module 5's 7.27M as module 6 spend. A
--session names a main session by a prefix of its id and takes that session's subagents
with it. A prefix that matches no session, or more than one, is refused, never read as zero.

WEIGHTING. Anthropic's published rate structure across this project's own model
configs is consistent: output is 5x input, cache read is 0.1x input, a 1-hour
cache write is 2x input and a 5-minute write is 1.25x. Everything is therefore
converted to input-token equivalents and summed. The absolute dollar rate is NOT
published here, because none of this repo's config files carries a rate for the
CLI-tier models. Instead a single calibration constant is DERIVED from module 0,
where the true total is known independently, and it is labeled as derived.

    USD_PER_WEIGHTED_MTOK = 1.287

Derivation: module 0's non-engine spend was 115.00 - 40.49 = 74.51 dollars, over
a measured 57.88M weighted tokens across the main session and all 5 subagents in
the 2026-09-15 to 2026-09-18 window. 74.51 / 57.88 = 1.287. Treat this as a
calibration against one known total, not as a price. It should be re-derived
whenever a real invoice total is available for a bounded window, and the script
prints both the weighted tokens and the dollar figure so the measured half stays
visible when the calibrated half drifts.
"""

from __future__ import annotations

import argparse
import collections
import glob
import json
import datetime
import os

PROJECTS = os.path.expanduser("~/.claude/projects")

# Derived from module 0 against a known true total. Not a published price.
USD_PER_WEIGHTED_MTOK = 1.287

WEIGHTS = {"input": 1.0, "output": 5.0, "cache_read": 0.1, "cache_write_1h": 2.0, "cache_write_5m": 1.25}


def weighted(usage: dict) -> float:
    cc = usage.get("cache_creation") or {}
    return (
        WEIGHTS["input"] * usage.get("input_tokens", 0)
        + WEIGHTS["output"] * usage.get("output_tokens", 0)
        + WEIGHTS["cache_read"] * usage.get("cache_read_input_tokens", 0)
        + WEIGHTS["cache_write_1h"] * cc.get("ephemeral_1h_input_tokens", 0)
        + WEIGHTS["cache_write_5m"] * cc.get("ephemeral_5m_input_tokens", 0)
    )


def _bound(value: str | None, end: bool):
    """A date compares by calendar day, as before. A full timestamp compares exactly."""
    if not value or "T" not in value:
        return value
    t = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise SystemExit(f"timestamp {value!r} has no UTC offset; transcripts are UTC")
    return t


def _outside(ts: str, since, until) -> bool:
    day = ts[:10]
    if isinstance(since, datetime.datetime) or isinstance(until, datetime.datetime):
        t = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00")) if ts else None
        if t is None:
            return True
    if since is not None:
        if isinstance(since, datetime.datetime):
            if t < since:
                return True
        elif day < since:
            return True
    if until is not None:
        if isinstance(until, datetime.datetime):
            if t > until:
                return True
        elif day > until:
            return True
    return False


def scan(path: str, since, until):
    """One record per assistant message, deduped on message id.

    The dedupe matters: a streamed message can appear on several lines and
    double-counting it would silently inflate every figure this tool produces.
    """
    rows = []
    seen: set[str] = set()
    with open(path, errors="replace") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            if d.get("type") != "assistant":
                continue
            msg = d.get("message")
            if not isinstance(msg, dict):
                continue
            usage = msg.get("usage")
            if not usage:
                continue
            mid = msg.get("id")
            if mid:
                if mid in seen:
                    continue
                seen.add(mid)
            ts = d.get("timestamp") or ""
            day = ts[:10]
            if _outside(ts, since, until):
                continue
            cc = usage.get("cache_creation") or {}
            rows.append(
                dict(
                    day=day,
                    model=msg.get("model", "?"),
                    w=weighted(usage),
                    inp=usage.get("input_tokens", 0),
                    out=usage.get("output_tokens", 0),
                    cr=usage.get("cache_read_input_tokens", 0),
                    cw=cc.get("ephemeral_1h_input_tokens", 0) + cc.get("ephemeral_5m_input_tokens", 0),
                )
            )
    return rows


def resolve_sessions(project: str, prefixes: list[str]) -> set[str]:
    """Full session ids for the given prefixes. Refuses a prefix that matches 0 or 2+."""
    base = os.path.join(PROJECTS, project)
    ids = [os.path.basename(m)[:-6] for m in glob.glob(os.path.join(base, "*.jsonl"))]
    out = set()
    for p in prefixes:
        hit = [i for i in ids if i.startswith(p)]
        if len(hit) != 1:
            raise SystemExit(f"--session {p!r} matches {len(hit)} sessions in {project}; "
                             "it must match exactly 1")
        out.add(hit[0])
    return out


def streams(project: str, only: set[str] | None = None):
    base = os.path.join(PROJECTS, project)
    for main in sorted(glob.glob(os.path.join(base, "*.jsonl"))):
        sid = os.path.basename(main)[:-6]
        if only is not None and sid not in only:
            continue
        yield ("main:" + sid[:8], main)
        for sub in sorted(glob.glob(os.path.join(base, sid, "subagents", "*.jsonl"))):
            label = os.path.basename(sub)[6:23]
            meta_path = sub.replace(".jsonl", ".meta.json")
            desc = ""
            if os.path.exists(meta_path):
                try:
                    desc = json.load(open(meta_path)).get("description", "")
                except (OSError, json.JSONDecodeError):
                    pass
            yield (f"sub:{label} {desc}"[:70], sub)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default="-Users-minihm-Downloads-simulapp")
    ap.add_argument("--since")
    ap.add_argument("--until")
    ap.add_argument("--by-day", action="store_true")
    ap.add_argument("--by-agent", action="store_true")
    ap.add_argument("--session", action="append", default=[],
                    help="prefix of a main session id; repeat for each. Takes its subagents too.")
    args = ap.parse_args()
    only = resolve_sessions(args.project, args.session) if args.session else None
    since, until = _bound(args.since, False), _bound(args.until, True)

    per_stream: dict[str, list] = {}
    for label, path in streams(args.project, only):
        rows = scan(path, since, until)
        if rows:
            per_stream[label] = rows

    allrows = [r for rows in per_stream.values() for r in rows]
    if not allrows:
        print("no assistant messages in range")
        return

    total_w = sum(r["w"] for r in allrows)

    def money(w: float) -> str:
        return f"${w / 1e6 * USD_PER_WEIGHTED_MTOK:8.2f}"

    if args.by_day:
        day = collections.defaultdict(float)
        for r in allrows:
            day[r["day"]] += r["w"]
        print(f"{'day':12s} {'weighted':>11s} {'est $':>10s}")
        for d in sorted(day):
            print(f"{d:12s} {day[d]/1e6:10.2f}M {money(day[d])}")

    if args.by_agent or not args.by_day:
        print(f"\n{'stream':72s} {'weighted':>11s} {'msgs':>6s} {'est $':>10s}")
        for label, rows in sorted(per_stream.items(), key=lambda kv: -sum(r["w"] for r in kv[1])):
            w = sum(r["w"] for r in rows)
            print(f"{label:72s} {w/1e6:10.2f}M {len(rows):6d} {money(w)}")

    # Composition is the actionable part: if cache dominates, the lever is
    # context size and turn count, not how much work was produced.
    comp = {
        "output": 5.0 * sum(r["out"] for r in allrows),
        "cache write": sum(r["w"] for r in allrows)
        - 5.0 * sum(r["out"] for r in allrows)
        - 0.1 * sum(r["cr"] for r in allrows)
        - sum(r["inp"] for r in allrows),
        "cache read": 0.1 * sum(r["cr"] for r in allrows),
        "input": float(sum(r["inp"] for r in allrows)),
    }
    print(f"\n{'component':14s} {'weighted':>11s} {'share':>7s}")
    for k, v in sorted(comp.items(), key=lambda kv: -kv[1]):
        print(f"{k:14s} {v/1e6:10.2f}M {100*v/total_w:6.1f}%")

    msgs = len(allrows)
    print(f"\nTOTAL {total_w/1e6:.2f}M weighted   {msgs} messages   est {money(total_w).strip()}")
    print(f"avg cache read per message: {sum(r['cr'] for r in allrows)/msgs:,.0f} tokens")
    print("\nDollar figures are calibrated, not published rates. Weighted tokens are measured.")


if __name__ == "__main__":
    main()
