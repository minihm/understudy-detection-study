"""Evaluate a module's spend against its budget and HALT if it breaches.

    python3 tools/check_budget.py --module 6 --engine-usd 0.00 \
        --project=-Users-minihm-Downloads-simulapp-detection-study \
        --session 93000621 [--session ...] [--since <date or UTC timestamp>]
    python3 tools/check_budget.py --report            # every module boundary so far

Exit code 1 means HALT. This is the point of the file.

WHY THIS EXISTS AS CODE RATHER THAN A TABLE IN A DOCUMENT. The budgets were written into
`docs/COST_ACCOUNTING.md` before module 3, modules 1 through 4 then consumed 41.97M
weighted tokens against 35.0M budgeted, and nothing fired, because nothing evaluated the
condition. Modules 1 and 2 had no budget line at all. That is the study's own process
producing the exact failure the study documents in its subject: a specified condition,
unchecked, reporting success by saying nothing.

BOTH HALVES ARE CHECKED INDEPENDENTLY and either can halt. For modules 1 through 4 the
engine half was exactly 0.00 dollars while the inference half was 54.02, so a check that
looked only at engine cost would have passed with a perfect score while 100 percent of the
actual spend went unmeasured. A rehearsal that checks the zero half is not a rehearsal.

THE PROJECT IS REQUIRED, with no default (fixed 2026-09-29, escalation 002). The first
version passed no project, so `inference_cost.py` fell back to its own default, the ENGINE
repo's transcript directory. On its first real use, module 5 run from the study repo, the
gate measured a different session (4.83M) instead of the one executing the module (0.24M)
and passed. A control wired to stop silent overruns read the wrong session and said
nothing. The transcript directory is whichever directory the executing session was
launched from, so only the caller knows it: pass `--project` once per directory the
module's sessions ran in. The streams read are printed so a wrong read is visible.
An unmeasured engine half now halts too, instead of printing a warning and exiting 0.

THE MODULE'S SESSIONS ARE REQUIRED TOO (fixed 2026-10-03, escalation 004). --since had
calendar-day granularity, so module 6's first gate, on the day module 5 ended, counted
module 5's session (7.27M) against module 6 (0.59M) and read 76 percent of budget used.
Even a UTC timestamp window does not separate modules: module 5's session wrote a message
after module 6's handoff commit. A module is the set of sessions that did its work, so the
caller names each with --session (a prefix of its id, subagents included). A prefix that
matches no transcript halts rather than measuring zero. --since remains an optional extra
filter, a date or a full timestamp.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).parent
BUDGETS = json.loads((HERE / "inference_budget.json").read_text())
USD = BUDGETS["_usd_per_weighted_mtok"]
HALT_FACTOR = 1.5
PROJECTS = pathlib.Path("~/.claude/projects").expanduser()


def measure(since: str | None, until: str | None, project: str, sessions: list[str]) -> float:
    """Weighted megatokens in the window for 1 transcript directory, read from the same
    tool that reconstructed module 0. Parsing its output rather than reimplementing the
    sum, so there is exactly one measurement path and no second copy to drift."""
    if not (PROJECTS / project).is_dir():
        raise SystemExit(f"no transcript directory {PROJECTS / project}")
    # `=` form: the directory names start with '-', which argparse would read as a flag.
    cmd = [sys.executable, str(HERE / "inference_cost.py"), f"--project={project}"]
    for sid in sessions:
        cmd += ["--session", sid]
    if since:
        cmd += ["--since", since]
    if until:
        cmd += ["--until", until]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=HERE.parent)
    for line in r.stdout.splitlines():
        if line.startswith("main:") or line.startswith("sub:"):
            print(f"  read {project} {line.split()[0]}  {' '.join(line.split()[-4:])}")
    if r.returncode != 0:
        raise SystemExit(f"HALT. could not measure {project}: {r.stderr.strip() or r.stdout.strip()}")
    for line in r.stdout.splitlines():
        if line.startswith("TOTAL "):
            return float(line.split()[1].rstrip("M"))
    raise SystemExit(f"could not measure the window in {project}:\n{r.stdout[-800:]}{r.stderr[-400:]}")


def verdict(actual: float, budget: float) -> tuple[str, bool]:
    if budget is None:
        return "NO BUDGET SET", False
    if actual > budget * HALT_FACTOR:
        return f"HALT: {actual/budget:.2f}x budget, over the {HALT_FACTOR}x threshold", True
    if actual > budget:
        return f"over budget by {actual/budget - 1:.0%}, under the {HALT_FACTOR}x halt threshold", False
    return f"within budget ({actual/budget:.0%})", False


def cmd_report() -> int:
    """Every boundary measured so far, both halves. Printed at module boundaries rather
    than on request, which is the discipline that was missing."""
    print(f"{'module':14s} {'inference':>11s} {'budget':>9s} {'engine $':>9s}  status")
    rows = BUDGETS["actuals"]
    for name, a in rows.items():
        inf = a["inference_mtok"]
        b = a.get("budgeted_mtok")
        v, _ = verdict(inf, b)
        print(f"{name:14s} {inf:9.2f}M {('n/a' if b is None else f'{b:.1f}M'):>9s} "
              f"{a['engine_usd']:8.2f}  {v}")
    tot_inf = sum(a["inference_mtok"] for a in rows.values())
    tot_eng = sum(a["engine_usd"] for a in rows.values())
    tot_usd = tot_inf * USD
    print(f"\n  inference to date {tot_inf:.2f}M weighted, est ${tot_usd:.2f}")
    print(f"  engine to date    ${tot_eng:.2f}")
    print(f"  TOTAL             ${tot_usd + tot_eng:.2f}   "
          f"inference is {100*tot_usd/(tot_usd+tot_eng):.0f}% of it")
    print("\n  remaining budgets, rescaled from the observed rate "
          f"(factor {BUDGETS['_rate_recalibration']['factor']}):")
    for m, b in BUDGETS["budgets_mtok"].items():
        print(f"    module {m:5s} {b:5.1f}M  (est ${b*USD:5.2f})   "
              f"engine ${BUDGETS['engine_budgets_usd'].get(m, 0.0):.2f}")
    return 0


def cmd_check(module: str, since: str | None, until: str | None, engine_usd: float | None,
              projects: list[str], sessions: list[str]) -> int:
    budget = BUDGETS["budgets_mtok"].get(module)
    actual = sum(measure(since, until, p, sessions) for p in projects)
    v, halt = verdict(actual, budget)
    print(f"module {module}  inference {actual:.2f}M weighted (est ${actual*USD:.2f})")
    print(f"  budget {budget}M -> {v}")

    eng_budget = BUDGETS["engine_budgets_usd"].get(module)
    if engine_usd is not None and eng_budget is not None:
        eng_halt = engine_usd > eng_budget * HALT_FACTOR
        print(f"  engine ${engine_usd:.2f} against ${eng_budget:.2f} -> "
              f"{'HALT' if eng_halt else 'within threshold'}")
        halt = halt or eng_halt
    elif engine_usd is None:
        print("  engine: NOT MEASURED. Pass --engine-usd. An unmeasured half is not a "
              "passing half; this is the omission that let module 0 land at $115 "
              "against a $40 report.")
        halt = True

    if halt:
        print("\nHALT. Stop and report rather than continuing.")
        return 1
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--module")
    ap.add_argument("--since")
    ap.add_argument("--until")
    ap.add_argument("--engine-usd", type=float)
    ap.add_argument("--project", action="append", default=[],
                    help="transcript directory under ~/.claude/projects; repeat for each "
                         "directory the module's sessions ran in. Use --project=<dir>.")
    ap.add_argument("--session", action="append", default=[],
                    help="prefix of a main session id that did this module's work; repeat "
                         "for each. Required: a day or time window cannot tell 2 modules apart.")
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    if a.report:
        return cmd_report()
    if not (a.module and a.project and a.session):
        raise SystemExit("--module, --project and --session required, or --report")
    return cmd_check(a.module, a.since, a.until, a.engine_usd, a.project, a.session)


if __name__ == "__main__":
    sys.exit(main())
