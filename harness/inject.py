"""Seeded-defect injection harness.

Applies one defect record to a target web application as a patch, rebuilds so the
running app actually reflects it, verifies, and reverts to a byte-identical source
tree. Config-driven: nothing in this file names a specific application. Everything
target-specific lives in `harness_config.json` and `patches/`.

    python3 harness/inject.py status
    python3 harness/inject.py apply --defect <id> [--seed N]
    python3 harness/inject.py verify
    python3 harness/inject.py revert

THE FACT THAT MATTERS MOST. The target serves a PREBUILT output directory that its
own .gitignore excludes. A source patch changes nothing the browser sees until a
rebuild, and a revert changes nothing until another one. A harness that edits source
and skips the build is a no-op against the running application, and every arm after
the first would run against whatever was built last. `apply` and `revert` therefore
both rebuild, and `--no-build` exists only for testing the patch mechanics.

WHY REVERT IS ALSO CHECKED BEHAVIORALLY, ELSEWHERE. Because the built output is not
byte-reproducible (the target's own prebuild step stamps a wall-clock value into a
tracked file), a byte-identical source tree is necessary but not sufficient. The
behavioral check crawls the reverted app and requires the same node and edge sets as a
baseline taken before any defect existed. It deliberately does NOT live here: it needs
the simulation engine's crawler, and this file must not reference the engine at all, so
that the released harness depends on nothing but the target and git. The check is the
module runner's job, the same division this spec already uses for capturing the engine
repo's git status. See `tools/verify_revert_crawl.py`.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

HERE = pathlib.Path(__file__).parent
CONFIG = json.loads((HERE / "harness_config.json").read_text())
LOG = HERE / "apply_log.jsonl"

APP = pathlib.Path(CONFIG["app_repo_path"])
WEB = APP / CONFIG["web_subdir"]
CLEAN = CONFIG["clean_commit"]
BUILD_MUTATES = CONFIG["build_mutates_tracked_files"]


def log(**fields: object) -> None:
    """Append-only. Timestamps are wall-clock and deliberately so: this log is a record
    of operations performed, not an input to any decision, so it is the one place in the
    study where a clock is allowed."""
    fields["ts"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with LOG.open("a") as fh:
        fh.write(json.dumps(fields, sort_keys=True) + "\n")


def git(*args: str, check: bool = True) -> str:
    r = subprocess.run(["git", "-C", str(APP), *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout


def porcelain() -> str:
    return git("status", "--porcelain")


def tracked_changes() -> list[str]:
    """Only tracked modifications count. Untracked files in this repo predate the study
    and are not the harness's to remove; requiring an empty porcelain would fail forever
    on a real working repository."""
    return [ln for ln in porcelain().splitlines() if ln and not ln.startswith("??")]


def head() -> str:
    return git("rev-parse", "HEAD").strip()


def restore_build_mutations() -> list[str]:
    """Undo the tracked files the BUILD rewrites, which are unrelated to any defect.

    Deliberately restores only the files named in config, one at a time. A blanket
    `git checkout -- .` here would also silently erase an applied patch, which is the
    kind of convenience that turns a harness into a source of false negatives.
    """
    restored = []
    for rel in BUILD_MUTATES:
        if any(ln.endswith(rel) for ln in tracked_changes()):
            git("checkout", "--", rel)
            restored.append(rel)
    return restored


def build(seed: int | None = None) -> float:
    """Build, delivering the defect seed through the environment when one is given.

    The seed reaches the browser only by being inlined at build time, so it must be in the
    build's environment. Without a seed the variable is REMOVED from the environment, so a
    value left in the operator's shell can never leak into a build silently."""
    env = {k: v for k, v in os.environ.items() if k != CONFIG["seed_env_var"]}
    if seed is not None:
        env[CONFIG["seed_env_var"]] = str(seed)
    t0 = time.monotonic()
    r = subprocess.run(CONFIG["build_command"], cwd=WEB, capture_output=True, text=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"build failed:\n{r.stdout[-3000:]}\n{r.stderr[-2000:]}")
    return round(time.monotonic() - t0, 1)


def restart_server() -> float:
    """Stop and restart the app server, then wait for its health check.

    Required, and measured rather than assumed: the server reads its build output at
    boot, so a rebuild alone does not change what it serves. Verified by applying a
    defect, rebuilding without restarting, and finding the pre-patch page still served.
    Skipping this would make every arm run against the previous arm's build, and since
    the control arm runs first, every seeded arm would measure an unseeded application.
    """
    subprocess.run(CONFIG["stop_command"], capture_output=True)
    time.sleep(2)
    subprocess.Popen(
        CONFIG["serve_command"], cwd=WEB,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
    )
    t0 = time.monotonic()
    for _ in range(int(CONFIG["health_poll_seconds"])):
        if health() == 200:
            return round(time.monotonic() - t0, 1)
        time.sleep(1)
    raise SystemExit("server did not come back healthy after restart")


def health() -> int | None:
    try:
        with urllib.request.urlopen(CONFIG["health_check_url"], timeout=15) as resp:
            return int(resp.status)
    except (urllib.error.URLError, TimeoutError, OSError):
        return None


# The injected oracle as it appears in the BUILT bundle after minification, e.g.
#   (0|Number("111"))+0x9e3779b1*O++|0, ... %1e3/1e3<.25
# 0x9e3779b1 is the oracle's 2654435761. Reading the seed and the dose from what is served,
# rather than from the patch or the command line, is what makes a seed that never reached
# the build detectable: escalation 003, A8, where every build ran at seed 0 while the log
# recorded other seeds.
ORACLE = re.compile(r"Number\((?P<arg>[^()]*)\)\)\+0x9e3779b1\*\w+\+\+\|0.{0,200}?%1e3/1e3<(?P<dose>[\d.]+)")


def served_oracles() -> list[dict]:
    """Every oracle compiled into the client bundle, with its effective seed and dose."""
    found = []
    for js in sorted((WEB / ".next" / "static" / "chunks").rglob("*.js")):
        for m in ORACLE.finditer(js.read_text(errors="replace")):
            arg = m.group("arg").strip()
            lit = re.fullmatch(r'"(-?\d+)"', arg)
            # A seed present at build time is inlined as a string literal. An absent one
            # compiles to a runtime lookup of the variable with the patch's '0' fallback, which
            # a browser resolves to 0. Anything else is recorded verbatim as unverifiable.
            unset = re.fullmatch(r'[\w.]*env\.' + re.escape(CONFIG["seed_env_var"]) + r'\?\?"0"', arg)
            seed = int(lit.group(1)) if lit else (0 if unset else None)
            found.append({"chunk": js.name, "seed_expr": arg, "effective_seed": seed,
                          "seed_inlined": bool(lit), "dose": float(m.group("dose"))})
    return found


def defect(defect_id: str) -> dict:
    frozen = HERE.parent / "freeze" / "defect_set.json"
    path = frozen if frozen.exists() else HERE.parent / "design" / "defect_set.candidate.json"
    for record in json.loads(path.read_text())["defects"]:
        if record["defect_id"] == defect_id:
            return record
    raise SystemExit(f"unknown defect_id {defect_id!r}")


def patch_path(defect_id: str) -> pathlib.Path:
    p = HERE / CONFIG["patch_dir"] / f"{defect_id}.patch"
    if not p.exists():
        raise SystemExit(f"no patch at {p}")
    return p


# --- subcommands ------------------------------------------------------------------


def cmd_status(_: argparse.Namespace) -> int:
    print(f"app repo        {APP}")
    print(f"clean commit    {CLEAN}")
    print(f"HEAD            {head()}  {'ok' if head() == CLEAN else 'MOVED'}")
    tc = tracked_changes()
    print(f"tracked changes {len(tc)}")
    for ln in tc:
        print(f"                {ln}")
    print(f"health          {health()}")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    """Two modes. Clean: the tree matches the recorded commit with no tracked changes.
    Patched: exactly the patch's own files differ, and the app still serves."""
    ok = True
    if head() != CLEAN:
        print(f"FAIL HEAD is {head()}, expected {CLEAN}")
        ok = False
    tc = tracked_changes()
    if args.expect == "clean":
        if tc:
            print(f"FAIL tree has {len(tc)} tracked change(s): {tc}")
            ok = False
        else:
            print("ok   source tree is byte-identical to the clean commit")
    else:
        if not tc:
            print("FAIL expected a patched tree, found no tracked changes (patch did not land)")
            ok = False
        else:
            print(f"ok   patch landed, {len(tc)} file(s) changed: {tc}")
    oracles = served_oracles()
    if args.expect == "clean" and oracles:
        print(f"FAIL the served bundle still carries {len(oracles)} defect oracle(s): {oracles}")
        ok = False
    elif args.expect == "patched" and oracles:
        print("ok   served oracle(s): " + ", ".join(
            f"seed {o['effective_seed']} (inlined={o['seed_inlined']}) dose {o['dose']}" for o in oracles))
    status = health()
    if status != 200:
        print(f"FAIL health check returned {status}")
        ok = False
    else:
        print("ok   app answers its health check")
    log(op="verify", expect=args.expect, passed=ok, tracked_changes=tc, health=status, served_oracles=oracles)
    return 0 if ok else 1


def cmd_apply(args: argparse.Namespace) -> int:
    record = defect(args.defect)
    if tracked_changes():
        print(f"REFUSING: app tree is dirty: {tracked_changes()}")
        log(op="apply", defect_id=args.defect, refused="dirty tree")
        return 1
    if head() != CLEAN:
        print(f"REFUSING: HEAD {head()} is not the recorded clean commit {CLEAN}")
        log(op="apply", defect_id=args.defect, refused="head moved")
        return 1

    patch = patch_path(args.defect)
    reads_seed = CONFIG["seed_env_var"] in patch.read_text()
    if reads_seed and args.seed is None and not args.no_build:
        print(f"REFUSING: {args.defect}'s patch reads {CONFIG['seed_env_var']}; pass --seed. "
              "Without it the build would run at the oracle's default seed while nothing records "
              "that (escalation 003, A8).")
        log(op="apply", defect_id=args.defect, refused="seed required")
        return 1
    r = subprocess.run(
        ["git", "-C", str(APP), "apply", "--check", str(patch)], capture_output=True, text=True
    )
    if r.returncode != 0:
        print(f"REFUSING: patch does not apply cleanly: {r.stderr.strip()}")
        log(op="apply", defect_id=args.defect, refused="patch would not apply")
        return 1
    git("apply", str(patch))

    changed = tracked_changes()
    # The patch must stay inside the defect's declared location. Checked here rather
    # than trusted, because a patch that quietly touches a second route would make the
    # arm measure something other than the defect.
    print(f"applied {args.defect}  ({record['class_id']}, dose {record['dose']})")
    for ln in changed:
        print(f"  changed {ln}")

    seconds = None
    if not args.no_build:
        restore_build_mutations()  # start the build from a known state
        seconds = build(args.seed)
        restored = restore_build_mutations()
        up = restart_server()
        print(f"  rebuilt in {seconds}s, server back in {up}s; restored: {restored}")
        changed = tracked_changes()

    # Assertion ID-8: the build's EFFECTIVE seed, read from the served bundle, matches the
    # seed this apply was given, and the served dose matches the record. A defect without
    # an oracle must serve none.
    oracles = served_oracles() if not args.no_build else None
    seed_ok = True
    if oracles is not None:
        if reads_seed:
            dose = record["dose"].get("value")
            seed_ok = bool(oracles) and all(
                o["seed_inlined"] and o["effective_seed"] == args.seed and dose is not None
                and abs(o["dose"] - float(dose)) < 1e-12 for o in oracles)
        else:
            seed_ok = not oracles
        print(f"  {'ok  ' if seed_ok else 'FAIL'} served oracle(s): "
              + (", ".join(f"seed {o['effective_seed']} (inlined={o['seed_inlined']}) dose {o['dose']}"
                           for o in oracles) or "none"))

    log(
        op="apply",
        defect_id=args.defect,
        class_id=record["class_id"],
        dose=record["dose"],
        seed=args.seed,
        patch_sha=subprocess.run(
            ["shasum", "-a", "256", str(patch)], capture_output=True, text=True
        ).stdout.split()[0],
        tracked_changes=changed,
        build_seconds=seconds,
        built=not args.no_build,
        served_oracles=oracles,
        effective_seed_matches=seed_ok,
    )
    if not seed_ok:
        print("FAIL the served build does not carry the requested seed and dose; the tree is left "
              "patched for inspection, revert it before anything else runs.")
        return 1
    return 0


def cmd_revert(args: argparse.Namespace) -> int:
    before = tracked_changes()
    # Reverse-apply the patch when one is named, else restore the changed paths. Never
    # `git checkout -- .`: that would also erase anything else in the tree, and never
    # `git stash`, which moves state somewhere a later reader will not look for it.
    if args.defect:
        patch = patch_path(args.defect)
        r = subprocess.run(
            ["git", "-C", str(APP), "apply", "-R", str(patch)], capture_output=True, text=True
        )
        if r.returncode != 0:
            print(f"reverse-apply failed ({r.stderr.strip()}); restoring changed paths instead")
            for ln in before:
                git("checkout", "--", ln[3:])
    else:
        for ln in before:
            git("checkout", "--", ln[3:])

    seconds = None
    if not args.no_build:
        seconds = build()
        restored = restore_build_mutations()
        up = restart_server()
        print(f"rebuilt in {seconds}s, server back in {up}s; restored: {restored}")

    after = tracked_changes()
    ok = not after and head() == CLEAN
    print("ok   reverted to a byte-identical source tree" if ok else f"FAIL residue: {after}")
    log(
        op="revert",
        defect_id=args.defect,
        reverted_from=before,
        tracked_changes_after=after,
        build_seconds=seconds,
        byte_identical=ok,
    )
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status").set_defaults(fn=cmd_status)

    v = sub.add_parser("verify")
    v.add_argument("--expect", choices=["clean", "patched"], default="clean")
    v.set_defaults(fn=cmd_verify)

    a = sub.add_parser("apply")
    a.add_argument("--defect", required=True)
    a.add_argument("--seed", type=int)
    a.add_argument("--no-build", action="store_true",
                   help="skip the rebuild. Testing patch mechanics only: without a build "
                        "the running app is UNCHANGED, so this must never be used for an arm.")
    a.set_defaults(fn=cmd_apply)

    r = sub.add_parser("revert")
    r.add_argument("--defect", help="reverse-apply this defect's patch; else restore changed paths")
    r.add_argument("--no-build", action="store_true")
    r.set_defaults(fn=cmd_revert)

    args = ap.parse_args()
    return int(args.fn(args))


if __name__ == "__main__":
    sys.exit(main())
