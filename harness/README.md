# Injection harness

Applies a seeded defect to a target web application, rebuilds and restarts it so the
defect is actually served, verifies, and reverts to a byte-identical source tree. Every
operation is appended to `apply_log.jsonl`.

This is half of the study's second artifact: a reusable seeded-defect methodology. It is
config-driven, and `inject.py` contains nothing specific to any application. Everything
target-specific lives in `harness_config.json` and `patches/`.

## Usage

```
python3 harness/inject.py status
python3 harness/inject.py apply --defect <defect_id> [--seed N]
python3 harness/inject.py verify --expect patched
python3 harness/inject.py revert --defect <defect_id>
python3 harness/inject.py verify --expect clean
```

`apply` refuses to run on a dirty tree or a moved HEAD, and refuses a patch that does not
apply cleanly, without changing anything. `revert` reverse-applies the patch and falls
back to restoring the changed paths. Neither ever runs `git stash` or `git checkout -- .`:
a blanket restore would silently erase an applied patch, and a stash moves state somewhere
a later reader will not look for it.

## Where the harness lives, and why not in the engine repo

The engine repo has a CI-enforced rule that anything application-specific must live under
its own `targets/<app>/` directory. That rule governs engine code and is enforced by the
engine's CI. The engine repo is read-only for this entire study, so nothing of this
harness could go there anyway, and because the harness lives outside that repo the rule
does not govern it. The harness honors the rule's intent for reusability's sake: the
driver contains no application name, no application path, and no serve command. If you
point `harness_config.json` at a different repository and write your own patches, the
driver does not change.

## Three things this harness learned the hard way

Each of these was measured on a real target, and each would have produced a silently
wrong study if it had been assumed instead of checked. If you are adapting this harness,
check all three against your own target before trusting a single arm.

### 1. A source patch may change nothing that is served

The target serves a prebuilt output directory that its own `.gitignore` excludes. Editing
source does not change what a browser receives until a rebuild. So `apply` rebuilds, and
`--no-build` exists only for testing patch mechanics.

### 2. A rebuild may change nothing that is served either

Measured, not assumed: after applying a defect that removes a navigation entry and
rebuilding, the pre-patch page was still being served. The server reads its build output
at boot. So every build is followed by a restart, and the restart waits for the health
check.

This is the one that would have been most expensive to discover late. Arms run in
sequence with the control arm first. Without the restart, every seeded arm would have run
against the control arm's build, measured an unseeded application, and reported a true
positive rate near zero. Nothing would have errored.

### 3. A responsive app can have more than one copy of the same entry point

The target renders its navigation twice: one component for narrow viewports and one for
wide, each with its own copy of the same link list, each hidden at the other's breakpoint.
The simulated users browse at a desktop viewport, so they only ever see one of them. A
first version of the entry-point patches modified the mobile component only. It applied
cleanly, it verified, the tree was byte-identical afterwards, and it was a **complete
no-op for the study**: the navigation the personas actually use was untouched.

That was caught by serializing the served page and looking for the element the patch was
supposed to remove. It is the reason the verification below is behavioral rather than
structural: a patch that applies is not a patch that works.

## Verifying a revert

A byte-identical source tree is necessary and **not sufficient**. Two reasons, both
measured on this target:

- The built output is not byte-reproducible. The target's own prebuild step stamps a
  wall-clock value into a tracked file (`web/public/sw.js`), so no two builds produce an
  identical tree on their own. The harness restores that one file from the clean commit
  after every build, and `harness_config.json` records it by name. It is verified to be
  the only tracked file the build touches, and to differ in exactly one line. **Any other
  tracked file appearing after a build is a halt, not something to restore**, because it
  would be residue the harness does not understand.
- What the browser receives comes from the build, not the source.

So the real check is behavioral, and it lives in `tools/verify_revert_crawl.py`, outside
this directory:

```
python3 tools/verify_revert_crawl.py baseline --out probes/harness/baseline.json
python3 tools/verify_revert_crawl.py compare  --baseline probes/harness/baseline.json --label after-<defect_id>
```

A crawl of the reverted application must produce the same node set and the same edge set
as a baseline crawl taken before any defect existed. That is what establishes that arm
N+1 starts from the same application arm N started from. It is deliberately not part of
`inject.py`, which must reference the simulation engine nowhere so that the released
harness depends on nothing but the target and `git`.

The comparison was control-tested before use: run against an unchanged application it
reported 5 nodes and 48 edges matching exactly, so a difference means a difference.

It also refuses to compare degenerate or truncated crawls. See
`docs/escalations/001-crawl-intermittently-maps-nothing.md`: this target intermittently
produces a one-node crawl for reasons not yet established, and comparing two degenerate
graphs would report agreement that means nothing.

## Determinism

Probabilistic doses must produce the same failure pattern for the same seed. The injected
oracle is a 32-bit LCG over an integer seed, advanced once per qualifying interaction. No
`Math.random`, no clock read. The seed reaches the browser at **build** time through
`NEXT_PUBLIC_SIM_STUDY_DEFECT_SEED`, so changing the seed requires a rebuild, which is
recorded in `harness_config.json` rather than left as a surprise.

**The seed is delivered and then verified on what is served.** `apply --seed N` passes the
variable into the build's environment, and a patch that reads it is refused without
`--seed`. After building, `apply` reads every oracle compiled into the served bundle, where
minification leaves the seed and dose visible (`Number("111"))+0x9e3779b1*…<.25`). It
fails unless each one carries the requested seed, inlined, at the recorded dose.
`verify --expect clean` fails if any oracle is still served. Until 2026-10-03 none of this
existed: `--seed` was logged and never delivered, and the configured variable name lacked
the `NEXT_PUBLIC_` prefix the browser bundle requires, so every build ran at seed 0 while
the log recorded other seeds. If you adapt this harness, check your seed the same way,
from the built output, because the log of what you asked for proves nothing about it.

## Verification status

`git status --porcelain` is compared, not required to be empty. The target repository
carries pre-existing untracked files that predate this study and are not the harness's to
remove. The criterion is that the porcelain output is identical before and after and
contains no tracked modifications.
