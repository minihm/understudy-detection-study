"""Write and verify every figure in report/study.md (spec 10's gate).

    .venv/bin/python -B analysis/verify_report_figures.py --render   # registry + report from the template
    .venv/bin/python -B analysis/verify_report_figures.py            # verify the shipped report; exit 0 only if all pass

Each registry entry names a source (a committed file, or a git commit) and a rule, and is
recomputed from that source on every run. The report is the template with each {{id}}
replaced by its entry's rendered value. Verification:
  1. every entry recomputes to its recorded rendered value;
  2. report/study.md is byte-identical to the template rendered from the registry;
  3. outside code spans and links, no digit in the template's own text is a figure:
     each one sits inside a listed structural phrase (NON_FIGURE), declared below.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import pathlib
import re
import subprocess
import sys

S = pathlib.Path(__file__).resolve().parent.parent
DOCS = [(S / "report/study.template.md", S / "report/study.md"), (S / "report/article.template.md", S / "report/article.md"),
        (S / "report/figures/CAPTIONS.template.md", S / "report/figures/CAPTIONS.md")]
REGISTRY = S / "results/figure_registry.json"


def j(path, *keys):
    o = json.loads((S / path).read_text())
    for k in keys:
        o = o[k]
    return o


def rows(path):
    return list(csv.DictReader((S / path).open()))


# Release (2026-12-07): the release repository has 1 commit, so the commits the figures read are recorded in
# results/commit_record.json, copied from the private development repository, in place of a git call.
def git(commit, fmt):
    c = j("results/commit_record.json", "commits", "understudy-detection-study", commit)
    return {"%h": c["hash"][:7], "%H": c["hash"], "%cI": c["committer_time"]}[fmt]


def utc(commit):
    return dt.datetime.fromisoformat(git(commit, "%cI")).astimezone(dt.timezone.utc).isoformat()


def outc(pop, arm, pairing):
    return next(r for r in rows(f"results/population_{pop}/detection_outcomes.csv") if r["arm_id"] == f"{arm}@{pairing}")["verdict"].replace("_", " ").replace("near miss wrong type", "near miss (wrong type)")


def tpr(pop, defect, pairing, col):
    return next(r for r in rows("results/tpr_by_dose.csv") if r["quantity"] == "a_per_session_rage_click" and r["population"] == pop
                and r["defect_id"] == defect and r["pairing_id"] == pairing)[col]


def pw(defect, pairing, col):
    return next(r for r in rows("results/power_curve.csv") if r["defect_id"] == defect and r["pairing_id"] == pairing)[col]


def fp_total(pop):
    return sum(int(r["n_false_positives"]) for r in rows("results/fpr_control.csv") if r["row"] == "seeded_arm_false_positives" and r["population"] == pop)


def dose(defect):
    return next(d for d in j("freeze/defect_set.json", "defects") if d["defect_id"] == defect)["dose"]


def m7_verdicts():
    return [r["verdict"] for r in rows("results/population_control/detection_outcomes.csv")]


def mix_overlap():
    ss = rows("results/sessions.csv")
    m7 = {r["persona_id"] for r in ss if r["population"] == "control" and r["pairing_id"] == "activation-default" and r["base"] == "control"}
    mix = {r["persona_id"] for r in ss if r["population"] == "rs_mix" and r["base"] == "control"}
    return len(m7 & mix)


def reach(arm, pairing):
    return sum(int(r["reached_saved"]) for r in rows("results/sessions.csv") if r["population"] == "control" and r["arm_id"] == arm and r["pairing_id"] == pairing)


def chip10_tiers():
    e = next(r for r in rows("results/export_table.csv") if r["arm_id"] == "dead_control_home_chip_10@activation-default")
    return int(e["tier_l1"]), sum(int(e[k]) for k in ("tier_l0", "tier_l1", "tier_l2", "tier_l3"))


def tbl_f1():
    lab = {"stands: element-level signal": "hit, stands (element)", "qualified: the same finding fired without its defect": "hit, qualified (page signal fired without its defect)"}
    out = ["| defect | activation-default | retention-default |", "|---|---|---|"]
    rs = [r for r in rows("results/f1_qualified_verdicts.csv") if r["population"] == "control"]
    for d in ("dead_control_home_chip_05", "dead_control_home_chip_10", "server_error_saved_route", "entry_removal_saved_total", "entry_removal_saved_partial"):
        cell = []
        for p in ("activation-default", "retention-default"):
            r = next(x for x in rs if x["defect_id"] == d and x["pairing_id"] == p)
            st = r["f1_status"]
            cell.append(lab.get(st, "not scoreable (near miss)" if st.startswith("not scoreable") else st))
        out.append(f"| `{d}` | {cell[0]} | {cell[1]} |")
    return "\n".join(out)


def tbl_arch():
    rs = [r for r in rows("results/per_archetype_detection.csv") if r["defect_id"] == "dead_control_home_chip_10" and r["pairing_id"] == "activation-default"]
    pops = ("control", "rs_reseed_1", "rs_reseed_2", "rs_mix")
    name = {"control": "module 7", "rs_reseed_1": "reseed 1", "rs_reseed_2": "reseed 2", "rs_mix": "archetype mix"}
    archs = sorted({r["archetype"] for r in rs})
    out = ["| archetype | " + " | ".join(name[p] for p in pops) + " |", "|---|" + "---|" * len(pops)]
    for a in archs:
        cells = []
        for p in pops:
            r = next((x for x in rs if x["population"] == p and x["archetype"] == a), None)
            cells.append(f"{r['rage_on_chip']} of {r['n_sessions']}" if r else "not in population")
        out.append(f"| `{a}` | " + " | ".join(cells) + " |")
    return "\n".join(out)


def n80_at_hi():
    sys.path.insert(0, str(S / "analysis"))
    import power
    hi = float(tpr("control", "dead_control_home_chip_05", "activation-default", "ci95_hi"))
    p0 = float(pw("dead_control_home_chip_05", "activation-default", "p0_control"))
    icc = float(pw("dead_control_home_chip_05", "activation-default", "icc"))
    return power.clustered_rate_n(p0, hi, icc, 1.0)["n_sessions_per_arm"]


def arch(pop, a, col):
    return next(r for r in rows("results/per_archetype_detection.csv") if r["population"] == pop and r["archetype"] == a
                and r["defect_id"] == "dead_control_home_chip_10" and r["pairing_id"] == "activation-default")[col]


# Public repository names (locked 2026-10-11) -> local checkouts. results/instances.json uses
# "<public repo>:<path>"; nothing published carries a local path or a product codename.
# Release (2026-12-07): sidestreet-ablation-study is read from a local clone of its public release at d9cba83, named by
# --sidestreet <path> or the SIDESTREET_ABLATION_STUDY environment variable (default ../sidestreet-ablation-study).
# The engine repository is private; no figure reads it (its 3 notes are reproduced in docs/engine-notes/).
def _sidestreet():
    for i, a in enumerate(sys.argv):
        if a == "--sidestreet" and i + 1 < len(sys.argv):
            return pathlib.Path(sys.argv[i + 1]).resolve()
    import os
    return pathlib.Path(os.environ.get("SIDESTREET_ABLATION_STUDY", S.parent / "sidestreet-ablation-study")).resolve()


REPOS = {"understudy-detection-study": S, "understudy": None, "sidestreet-ablation-study": _sidestreet()}


def resolve(spec):
    repo, _, rel = spec.partition(":")
    return REPOS[repo] / rel if rel else REPOS[repo]


def quote(path, needle, value):
    p = pathlib.Path(path) if path.startswith("/") else S / path
    return value if needle in p.read_text() else "QUOTE NOT FOUND"


def inst_count(piece, layer=None):
    ins = j("results/instances.json", "instances")
    for i in ins:
        p = resolve(i["source"])
        if i["quote"] not in p.read_text():
            return "QUOTE NOT FOUND: " + i["id"]
        if i.get("exhibit") and i["exhibit_quote"] not in resolve(i["exhibit"]).read_text():
            return "EXHIBIT QUOTE NOT FOUND: " + i["id"]
    return sum(1 for i in ins if i["piece"] == piece and i["strict"] and (layer is None or i["layer"] == layer))


def tbl_inst():
    ins = j("results/instances.json", "instances")
    name = {1: "Understudy (synthetic-user platform)", 2: "Sidestreet (retrieval engine)"}
    lay = {"engine": "system under study", "study": "study apparatus", "analysis": "study analysis"}
    when = {r["id"]: r["when"] for r in rows("results/fig_timeline.csv")}

    def pub(spec):
        repo, _, rel = spec.partition(":")
        if repo not in REPOS:
            return "UNRESOLVED"
        return f"`{repo}/{rel}`"
    out = ["| study | where | instance | found | source |", "|---|---|---|---|---|"]
    for i in ins:
        src = pub(i["source"])
        if i.get("exhibit"):
            src += f", exhibit {pub(i['exhibit'])}"
        if i.get("origin"):
            src += f" (reproduced from the private `understudy` repository, commit `{i['origin'].split('at commit ')[1].split(' ')[0]}`)"
        out.append(f"| {name[i['piece']]} | {lay[i['layer']]} | {i['name']} | {when[i['id']]} | {src} |")
    return "\n".join(out)


def fig_check(csvname, fn, png):
    sys.path.insert(0, str(S / "analysis"))
    import article_figures as af
    want = [{k: str(v) for k, v in r.items()} for r in getattr(af, fn)()]
    have = rows(f"results/{csvname}")
    if want != have:
        return "STALE: figure data differs from its source"
    if not (S / "results/charts" / png).exists():
        return "MISSING: " + png
    return f"{len(have)} rows match source; chart present"


def tbl_summary():
    ss = rows("results/sessions.csv")
    f1 = rows("results/f1_qualified_verdicts.csv")
    ceil = j("freeze/defect_set.json", "_predicted_detection_ceiling", "per_session_correction_2026_10_03", "ceiling_by_dose_per_session")
    out = ["| dose | mode | sessions | reached the chip | qualifying runs | caught | observed per-session rate (of reached) | predicted ceiling | run verdict |",
           "|---|---|---|---|---|---|---|---|---|"]
    for d, dk in (("dead_control_home_chip_05", "0.50"), ("dead_control_home_chip_10", "1.00")):
        for p, mode in (("activation-default", "activation"), ("retention-default", "retention")):
            x = [r for r in ss if r["population"] == "control" and r["arm_id"] == d and r["pairing_id"] == p]
            reached = sum(int(r["reached_chip"]) for r in x)
            q = sum(1 for r in x if int(r["max_chip_run"]) >= 3)
            c = sum(int(r["rage_on_chip"]) for r in x)
            rate = f"{c / reached:.2f}" if reached else "undefined"
            v = next(r for r in f1 if r["population"] == "control" and r["defect_id"] == d and r["pairing_id"] == p)
            verdict = "hit, stands (element)" if v["f1_status"].startswith("stands") else v["frozen_verdict"]
            out.append(f"| {dk} | {mode} | {len(x)} | {reached} | {q} | {c} | {rate} | {ceil[dk][p]:.3f} | {verdict} |")
    return "\n".join(out)


def tbl_survival():
    f1 = rows("results/f1_qualified_verdicts.csv")
    lab = lambda r: ("hit, stands (element)" if r["f1_status"].startswith("stands") else
                     "hit, qualified (page signal)" if r["f1_status"].startswith("qualified") else r["frozen_verdict"]) if r else "not run"
    out = ["| defect | module 7 | reseed 1 | reseed 2 | archetype mix |", "|---|---|---|---|---|"]
    for d in ("dead_control_home_chip_05", "dead_control_home_chip_10", "server_error_saved_route", "entry_removal_saved_total"):
        cells = []
        for p in ("control", "rs_reseed_1", "rs_reseed_2", "rs_mix"):
            r = next((x for x in f1 if x["population"] == p and x["defect_id"] == d and x["pairing_id"] == "activation-default"), None)
            cells.append(lab(r))
        out.append(f"| `{d}` | " + " | ".join(cells) + " |")
    return "\n".join(out)


def house_check():
    sys.path.insert(0, str(S / "analysis"))
    import house_figures as hf
    d = hf.compute()
    if json.loads((S / "report/figures/figure_data.json").read_text()) != json.loads(json.dumps(d)):
        return "STALE: figure_data.json differs from its source"
    for name, text in hf.render(d).items():
        if (S / "report/figures" / name).read_text() != text:
            return "STALE: " + name
    return "3 figures match source"


def app8():
    r8 = [r for r in rows("results/covariates_by_arm.csv") if r["population"] != "control"]
    return sum(float(r["app_usd_est"]) for r in r8), sum(float(r["engine_cost_usd"]) for r in r8)


def cb(pop, defect, pairing, col):
    v = next(r for r in rows("results/chip_click_behavior.csv") if r["population"] == pop and r["defect_id"] == defect and r["pairing_id"] == pairing)[col]
    return fmtn(float(v))


def fmtn(x):
    return str(int(x)) if float(x).is_integer() else f"{x:.1f}"


def bl():
    v = [float(r["budget_limited_share"]) for r in rows("results/covariates_by_arm.csv")]
    return min(v), max(v)


pct = lambda x: f"{float(x):.0%}"
f2 = lambda x: f"{float(x):.2f}"
ENTRIES = {
    # (source description, rule) -> rendered string
    "freeze_commit": ("freeze/MANIFEST_AMENDED.json freeze_commit.hash", lambda: j("freeze/MANIFEST_AMENDED.json", "freeze_commit", "hash")),
    "freeze_timestamp": ("freeze/MANIFEST_AMENDED.json freeze_commit.timestamp_utc", lambda: j("freeze/MANIFEST_AMENDED.json", "freeze_commit", "timestamp_utc")),
    "bootstrap_seed": ("freeze/amendments/2026-10-06-amendment-1.json bootstrap_seed", lambda: str(j("freeze/amendments/2026-10-06-amendment-1.json", "bootstrap_seed"))),
    "n_defects": ("freeze/defect_set.json defects", lambda: str(len(j("freeze/defect_set.json", "defects")))),
    "target_commit": ("freeze/MANIFEST_AMENDED.json target_app_clean_commit, first 7", lambda: j("freeze/MANIFEST_AMENDED.json", "target_app_clean_commit")[:7]),
    "dose_chip05": ("freeze/defect_set.json dose.value", lambda: pct(dose("dead_control_home_chip_05")["value"])),
    "dose_chip10": ("freeze/defect_set.json dose.value", lambda: pct(dose("dead_control_home_chip_10")["value"])),
    "k_total": ("freeze/defect_set.json dose.k", lambda: str(dose("entry_removal_saved_total")["k"])),
    "n_total": ("freeze/defect_set.json dose.n", lambda: str(dose("entry_removal_saved_total")["n"])),
    "k_partial": ("freeze/defect_set.json dose.k", lambda: str(dose("entry_removal_saved_partial")["k"])),
    "n_partial": ("freeze/defect_set.json dose.n", lambda: str(dose("entry_removal_saved_partial")["n"])),
    "coverage_commit": ("git: the commit closing module 0", lambda: git("10ab52e", "%h")),
    "coverage_commit_time": ("git: its committer time, UTC", lambda: utc("10ab52e")),
    "defectset_commit": ("git: first commit of design/defect_set.candidate.json", lambda: git("cf68b2a", "%h")),
    "defectset_commit_time": ("git: its committer time, UTC", lambda: utc("cf68b2a")),
    "freeze_commit_short": ("freeze/MANIFEST_AMENDED.json freeze_commit.hash, first 7", lambda: j("freeze/MANIFEST_AMENDED.json", "freeze_commit", "hash")[:7]),
    "freeze_commit_time": ("git: freeze commit committer time, UTC", lambda: utc(j("freeze/MANIFEST_AMENDED.json", "freeze_commit", "hash"))),
    "coverage_seed": ("probes/coverage_run_provenance.json passes[].seed (all equal)", lambda: (lambda v: str(v.pop()) if len(v) == 1 else "MISMATCH")({p["seed"] for p in j("probes/coverage_run_provenance.json", "passes")})),
    "k0_within": ("results/icc_realized.json k0_within_arm", lambda: f"{j('results/icc_realized.json', 'k0_within_arm'):.0f}"),
    "reach_scope": ("results/sessions.csv reached_saved, both scope arms, both pairings (sum)", lambda: str(sum(reach(a, p) for a in ("entry_removal_saved_partial", "entry_removal_saved_total") for p in ("activation-default", "retention-default")))),
    "n_pairings": ("freeze/n_per_arm.json per_pairing", lambda: str(len(j("freeze/n_per_arm.json", "per_pairing")))),
    "n_activation": ("freeze/n_per_arm.json arms, activation-default n", lambda: str(next(a["n"] for a in j("freeze/n_per_arm.json", "arms") if a["pairing_id"] == "activation-default"))),
    "n_retention": ("freeze/n_per_arm.json arms, retention-default n", lambda: str(next(a["n"] for a in j("freeze/n_per_arm.json", "arms") if a["pairing_id"] == "retention-default"))),
    "run_seed": ("freeze/n_per_arm.json arms run_seed", lambda: str(j("freeze/n_per_arm.json", "arms")[0]["run_seed"])),
    "m7_sessions": ("freeze/n_per_arm.json arms, module 7, sum of n", lambda: str(sum(a["n"] for a in j("freeze/n_per_arm.json", "arms") if a["module"] == 7))),
    "m8_sessions": ("results/sessions.csv rows of module 8 populations", lambda: str(sum(1 for r in rows("results/sessions.csv") if r["population"] != "control"))),
    "icc": ("results/icc_realized.json probe_icc", lambda: f"{j('results/icc_realized.json', 'probe_icc'):.3f}"),
    "deff_within": ("results/icc_realized.json design_effect_within_arm", lambda: f"{j('results/icc_realized.json', 'design_effect_within_arm'):.2f}"),
    "n_hits_m7": ("results/population_control/detection_outcomes.csv verdict == hit", lambda: str(sum(v == "hit" for v in m7_verdicts()))),
    "n_runs_m7": ("results/population_control/detection_outcomes.csv rows", lambda: str(len(m7_verdicts()))),
    "n_no_session_defects": ("freeze/defect_set.json defects without rage_click among expected types", lambda: str(sum("rage_click" not in d["expected_taxonomy_types"] for d in j("freeze/defect_set.json", "defects")))),
    "chip10_det": ("results/tpr_by_dose.csv control chip_10 activation detected", lambda: tpr("control", "dead_control_home_chip_10", "activation-default", "detected")),
    "chip10_n": ("results/tpr_by_dose.csv n_sessions", lambda: tpr("control", "dead_control_home_chip_10", "activation-default", "n_sessions")),
    "chip10_rate": ("results/tpr_by_dose.csv rate", lambda: pct(tpr("control", "dead_control_home_chip_10", "activation-default", "rate"))),
    "chip10_lo": ("results/tpr_by_dose.csv ci95_lo", lambda: pct(tpr("control", "dead_control_home_chip_10", "activation-default", "ci95_lo"))),
    "chip10_hi": ("results/tpr_by_dose.csv ci95_hi", lambda: pct(tpr("control", "dead_control_home_chip_10", "activation-default", "ci95_hi"))),
    "chip05_det": ("results/tpr_by_dose.csv control chip_05 activation detected", lambda: tpr("control", "dead_control_home_chip_05", "activation-default", "detected")),
    "chip05_n": ("results/tpr_by_dose.csv n_sessions", lambda: tpr("control", "dead_control_home_chip_05", "activation-default", "n_sessions")),
    "chip10_det_rs": ("results/tpr_by_dose.csv chip_10 detected, equal in all 3 resampled populations", lambda: (lambda v: v[0] if len(set(v)) == 1 else "MISMATCH")([tpr(p, "dead_control_home_chip_10", "activation-default", "detected") for p in ("rs_reseed_1", "rs_reseed_2", "rs_mix")])),
    "power_target": ("analysis/power.py default power", lambda: pct(0.8)),
    "n80_chip10": ("results/power_curve.csv sessions_to_80pct", lambda: pw("dead_control_home_chip_10", "activation-default", "sessions_to_80pct")),
    "pow_chip10": ("results/power_curve.csv achieved_power_at_frozen_n", lambda: f2(pw("dead_control_home_chip_10", "activation-default", "achieved_power_at_frozen_n"))),
    "n80_chip05": ("results/power_curve.csv sessions_to_80pct", lambda: pw("dead_control_home_chip_05", "activation-default", "sessions_to_80pct")),
    "pow_chip05": ("results/power_curve.csv achieved_power_at_frozen_n", lambda: f2(pw("dead_control_home_chip_05", "activation-default", "achieved_power_at_frozen_n"))),
    "fp_control": ("results/fpr_control.csv seeded-arm false positives, population control", lambda: str(fp_total("control"))),
    "fp_rs1": ("results/fpr_control.csv, rs_reseed_1", lambda: str(fp_total("rs_reseed_1"))),
    "fp_rs2": ("results/fpr_control.csv, rs_reseed_2", lambda: str(fp_total("rs_reseed_2"))),
    "fp_mix": ("results/fpr_control.csv, rs_mix", lambda: str(fp_total("rs_mix"))),
    "base_control_act": ("freeze/baseline.measured.json per_pairing activation-default n_rows", lambda: str(j("freeze/baseline.measured.json", "per_pairing", "activation-default", "n_rows"))),
    "n_near_miss": ("results/population_control/detection_outcomes.csv verdict near_miss_wrong_type", lambda: str(sum(v == "near_miss_wrong_type" for v in m7_verdicts()))),
    "survived": ("results/resampling_survival_summary.json survived_arm_level", lambda: str(j("results/resampling_survival_summary.json", "survived_arm_level"))),
    "survival_tests": ("results/resampling_survival_summary.json tests", lambda: str(j("results/resampling_survival_summary.json", "tests"))),
    "survival_share": ("results/resampling_survival_summary.json survival_share", lambda: pct(j("results/resampling_survival_summary.json", "survival_share"))),
    "surv_jitter": ("results/resampling_survival_summary.json by_family", lambda: str(j("results/resampling_survival_summary.json", "by_family", "jitter_reseed", "survived"))),
    "tests_jitter": ("results/resampling_survival_summary.json by_family", lambda: str(j("results/resampling_survival_summary.json", "by_family", "jitter_reseed", "tests"))),
    "surv_mix": ("results/resampling_survival_summary.json by_family", lambda: str(j("results/resampling_survival_summary.json", "by_family", "perturbed_mix", "survived"))),
    "tests_mix": ("results/resampling_survival_summary.json by_family", lambda: str(j("results/resampling_survival_summary.json", "by_family", "perturbed_mix", "tests"))),
    "mix_overlap": ("results/sessions.csv: persona ids in both the module 7 activation control and the rs_mix control", lambda: str(mix_overlap())),
    "engine_commit": ("freeze/MANIFEST_AMENDED.json engine_commit, first 7", lambda: j("freeze/MANIFEST_AMENDED.json", "engine_commit")[:7]),
    "chip10_l1": ("results/export_table.csv chip_10 activation tier_l1", lambda: f"{chip10_tiers()[0]:,}"),
    "chip10_decisions": ("results/export_table.csv chip_10 activation tier_l0..l3 sum", lambda: f"{chip10_tiers()[1]:,}"),
    "reach_ctl_act": ("results/sessions.csv reached_saved, module 7 control, activation-default", lambda: str(reach("control", "activation-default"))),
    "reach_ctl_ret": ("results/sessions.csv reached_saved, module 7 control, retention-default", lambda: str(reach("control", "retention-default"))),
    "het_run": ("probes/historical_heterogeneity.json run_level_spread_stdev", lambda: f"{j('probes/historical_heterogeneity.json', 'run_level_spread_stdev'):.3f}"),
    "het_persona": ("probes/historical_heterogeneity.json persona_level_spread_stdev", lambda: f"{j('probes/historical_heterogeneity.json', 'persona_level_spread_stdev'):.3f}"),
    "bl_min": ("results/covariates_by_arm.csv min budget_limited_share", lambda: pct(bl()[0])),
    "bl_max": ("results/covariates_by_arm.csv max budget_limited_share", lambda: pct(bl()[1])),
    "ret_reach_chip10": ("results/tpr_by_dose.csv control chip_10 retention n_reached", lambda: tpr("control", "dead_control_home_chip_10", "retention-default", "n_reached")),
    "ret_clicks_chip10": ("results/chip_click_behavior.csv control chip_10 retention chip_decisions_median", lambda: cb("control", "dead_control_home_chip_10", "retention-default", "chip_decisions_median")),
    "act_clicks_chip10": ("results/chip_click_behavior.csv control chip_10 activation chip_decisions_median", lambda: cb("control", "dead_control_home_chip_10", "activation-default", "chip_decisions_median")),
    "ceil05_act": ("freeze/defect_set.json _predicted_detection_ceiling per_session_correction_2026_10_03 0.50 activation-default", lambda: f"{j('freeze/defect_set.json', '_predicted_detection_ceiling', 'per_session_correction_2026_10_03', 'ceiling_by_dose_per_session', '0.50', 'activation-default'):.3f}"),
    "ceil05_ret": ("freeze/defect_set.json ... 0.50 retention-default", lambda: f"{j('freeze/defect_set.json', '_predicted_detection_ceiling', 'per_session_correction_2026_10_03', 'ceiling_by_dose_per_session', '0.50', 'retention-default'):.3f}"),
    "chip05_rate": ("results/tpr_by_dose.csv control chip_05 activation rate", lambda: f"{float(tpr('control', 'dead_control_home_chip_05', 'activation-default', 'rate')):.2f}"),
    "chip05_det_rs": ("results/tpr_by_dose.csv chip_05 detected, equal in all 3 resampled populations", lambda: (lambda v: v[0] if len(set(v)) == 1 else "MISMATCH")([tpr(p, "dead_control_home_chip_05", "activation-default", "detected") for p in ("rs_reseed_1", "rs_reseed_2", "rs_mix")])),
    "chip05_reached": ("results/tpr_by_dose.csv control chip_05 activation n_reached", lambda: tpr("control", "dead_control_home_chip_05", "activation-default", "n_reached")),
    "chip05_clicks_lo": ("results/chip_click_behavior.csv chip_05 activation, min of median", lambda: fmtn(min(float(r["chip_decisions_median"]) for r in rows("results/chip_click_behavior.csv") if r["defect_id"] == "dead_control_home_chip_05" and r["pairing_id"] == "activation-default"))),
    "chip05_clicks_hi": ("results/chip_click_behavior.csv chip_05 activation, max of median", lambda: fmtn(max(float(r["chip_decisions_median"]) for r in rows("results/chip_click_behavior.csv") if r["defect_id"] == "dead_control_home_chip_05" and r["pairing_id"] == "activation-default"))),
    "chip05_sessions_all": ("results/chip_click_behavior.csv chip_05, all arms, sum n_sessions", lambda: str(sum(int(r["n_sessions"]) for r in rows("results/chip_click_behavior.csv") if r["defect_id"] == "dead_control_home_chip_05"))),
    "chip05_runs3": ("results/chip_click_behavior.csv chip_05, all arms, sum sessions_run_ge_3", lambda: str(sum(int(r["sessions_run_ge_3"]) for r in rows("results/chip_click_behavior.csv") if r["defect_id"] == "dead_control_home_chip_05"))),
    "build_m9_sha": ("results/analysis_provenance.json new_code_sha256 analysis/build_m9.py, first 12", lambda: j("results/analysis_provenance.json", "new_code_sha256", "analysis/build_m9.py")[:12]),
    "amend2_runs_before": ("results/run_log_extract.json (the run log's fields these figures read) end_utc of module 7 entries before the amendment-2 commit time (git 52852e9)", lambda: str(sum(dt.datetime.fromisoformat(e["end_utc"]) < dt.datetime.fromisoformat(git("52852e9", "%cI")) for e in json.loads((S / "results/run_log_extract.json").read_text())["entries"] if e.get("module") != 8))),
    "amend2_det_before": ("results/run_log_extract.json (the run log's fields these figures read) end_utc of module 7 detection entries (not control) before the amendment-2 commit time (git 52852e9)", lambda: str(sum(dt.datetime.fromisoformat(e["end_utc"]) < dt.datetime.fromisoformat(git("52852e9", "%cI")) for e in json.loads((S / "results/run_log_extract.json").read_text())["entries"] if e.get("module") != 8 and e["arm_id"] != "control"))),
    "n_m7_logged": ("results/run_log_extract.json (the run log's fields these figures read) module 7 entries, control and detection", lambda: str(sum(e.get("module") != 8 for e in json.loads((S / "results/run_log_extract.json").read_text())["entries"]))),
    "probe_engine": ("probes/coverage_run_provenance.json engine_commit, first 7", lambda: j("probes/coverage_run_provenance.json", "engine_commit")[:7]),
    "n_archetypes": ("freeze/n_per_arm.json arms archetype_ids", lambda: str(len(j("freeze/n_per_arm.json", "arms")[0]["archetype_ids"]))),
    "n_localizing": ("analysis/matching_table.json locus_localized + evidence_localized generators", lambda: str(len(j("analysis/matching_table.json", "localization_classes", "locus_localized", "generators")) + len(j("analysis/matching_table.json", "localization_classes", "evidence_localized", "generators")))),
    "n_page_level": ("analysis/matching_table.json locus_localized generators", lambda: str(len(j("analysis/matching_table.json", "localization_classes", "locus_localized", "generators")))),
    "fg_saved_reached": ("results/sessions.csv reached_saved in dead_control_home_chip_10@retention-default, the arm where findability_gap at /saved fired as a false positive", lambda: str(sum(int(r["reached_saved"]) for r in rows("results/sessions.csv") if r["population"] == "control" and r["arm_id"] == "dead_control_home_chip_10" and r["pairing_id"] == "retention-default"))),
    "tbl_f1_m7": ("results/f1_qualified_verdicts.csv, population control", lambda: tbl_f1()),
    "n_scoreable_m7": ("results/f1_qualified_verdicts.csv control rows not marked not scoreable", lambda: str(sum(1 for r in rows("results/f1_qualified_verdicts.csv") if r["population"] == "control" and not r["f1_status"].startswith("not scoreable")))),
    "n_stand_m7": ("results/f1_qualified_verdicts.csv control hits that stand", lambda: str(sum(1 for r in rows("results/f1_qualified_verdicts.csv") if r["population"] == "control" and r["f1_status"].startswith("stands")))),
    "n_qual_m7": ("results/f1_qualified_verdicts.csv control hits qualified", lambda: str(sum(1 for r in rows("results/f1_qualified_verdicts.csv") if r["population"] == "control" and r["f1_status"].startswith("qualified")))),
    "chip10_reached": ("results/tpr_by_dose.csv control chip_10 activation n_reached", lambda: tpr("control", "dead_control_home_chip_10", "activation-default", "n_reached")),
    "tbl_arch_chip10": ("results/per_archetype_detection.csv chip_10 activation, all populations", lambda: tbl_arch()),
    "n80_chip05_hi": ("analysis/power.py clustered_rate_n at the ci95_hi of chip_05 activation (results/tpr_by_dose.csv)", lambda: str(n80_at_hi())),
    "server_reach_act": ("results/sessions.csv reached_saved, server_error arm, activation", lambda: str(reach("server_error_saved_route", "activation-default"))),
    "server_reach_ret": ("results/sessions.csv reached_saved, server_error arm, retention", lambda: str(reach("server_error_saved_route", "retention-default"))),
    "itin_fp": ("results/fpr_control.csv seeded runs with findability_gap:/itinerary", lambda: str(sum(1 for r in rows("results/fpr_control.csv") if r["row"] == "seeded_arm_false_positives" and "findability_gap:/itinerary" in r["by_type_and_locus"]))),
    "itin_baselines": ("freeze/baseline.measured.<rs>.json rows with locus_display /itinerary", lambda: str(sum(any(r["locus_display"] == "/itinerary" for r in j(f"freeze/baseline.measured.{p}.json", "baseline")) for p in ("rs_reseed_1", "rs_reseed_2", "rs_mix")))),
    "n_failed": ("results/resampling_survival_summary.json tests - survived_arm_level", lambda: str(j("results/resampling_survival_summary.json", "tests") - j("results/resampling_survival_summary.json", "survived_arm_level"))),
    "hit_defects": ("results/resampling_survival_summary.json baseline_hits", lambda: str(len(j("results/resampling_survival_summary.json", "baseline_hits")))),
    "surv_defects": ("results/resampling_survival.csv baseline hits that are a hit in every population", lambda: str(sum(1 for r in rows("results/resampling_survival.csv") if r["baseline_hit"] == "1" and all(r[p] == "hit" for p in ("rs_reseed_1", "rs_reseed_2", "rs_mix"))))),
    "f15_diff": ("results/sessions.csv: sessions with rage_click_present but not rage_on_chip, in dead-chip arms", lambda: str(sum(1 for r in rows("results/sessions.csv") if r["base"].startswith("dead_control") and r["rage_click_present"] == "1" and r["rage_on_chip"] == "0"))),
    "app_usd_m8": ("results/covariates_by_arm.csv app_usd_est, module 8 (persona searches counted from the event stores x 0.022, a rate inferred from billing)", lambda: f"{app8()[0]:.0f}"),
    "app_share_m8": ("results/covariates_by_arm.csv module 8: app_usd_est / (app_usd_est + engine_cost_usd)", lambda: pct(app8()[0] / (app8()[0] + app8()[1]))),
    "cpu_m7_det": ("results/per_archetype_detection.csv control chip_10 activation confident_power_user rage_on_chip", lambda: arch("control", "confident_power_user", "rage_on_chip")),
    "cpu_m7_n": ("results/per_archetype_detection.csv ... n_sessions", lambda: arch("control", "confident_power_user", "n_sessions")),
    "cpu_rs1_det": ("results/per_archetype_detection.csv rs_reseed_1 chip_10 activation confident_power_user rage_on_chip", lambda: arch("rs_reseed_1", "confident_power_user", "rage_on_chip")),
    "cpu_rs1_n": ("results/per_archetype_detection.csv ... n_sessions", lambda: arch("rs_reseed_1", "confident_power_user", "n_sessions")),
    "inst_p1": ("results/instances.json strict instances, piece 1, each quote found in its source", lambda: str(inst_count(1))),
    "inst_p2": ("results/instances.json strict instances, piece 2, each quote found in its source", lambda: str(inst_count(2))),
    "n_audit_found": ("results/instances.json piece 1 analysis-layer instances whose source records them as found by the audit (all but the cost instance, docs/instances_measurement_reports_otherwise.md)", lambda: str(inst_count(1, "analysis") - 1 if "surfaced only when the founder" in (S / "docs/instances_measurement_reports_otherwise.md").read_text() else "UNSOURCED")),
    "n_analysis_layer": ("results/instances.json piece 1, layer analysis", lambda: str(inst_count(1, "analysis"))),
    "tbl_instances": ("results/instances.json, every instance with its source", lambda: tbl_inst()),
    "n_blockers": ("docs/instances_sourcing_2026-10-11.md: quote '2 engine defects blocked the study outright'", lambda: quote("docs/instances_sourcing_2026-10-11.md", "2 engine defects blocked the study outright", "2")),
    "n_blockers_statedoc": ("docs/excerpts/PIECE_ONE_STATE.md: quote '3 engine defects'", lambda: quote("docs/excerpts/PIECE_ONE_STATE.md", "3 engine defects", "3")),
    "n_blockers_claimed": ("docs/instances_sourcing_2026-10-11.md: quote 'rounded up to four'", lambda: quote("docs/instances_sourcing_2026-10-11.md", "rounded up to four", "4")),
    "p2_judge_quality": ("piece two docs/FINDINGS.md: quote the judge's failure value", lambda: quote(str(resolve("sidestreet-ablation-study:docs/FINDINGS.md")), 'returned `{"quality": 3}` and the pass criterion was `quality >= 3`', "3")),
    "fig_archetype": ("results/fig_archetype.csv (drawn as results/charts/article_archetypes.png) recomputed from results/per_archetype_detection.csv by analysis/article_figures.py", lambda: fig_check("fig_archetype.csv", "archetype_rows", "article_archetypes.png")),
    "fig_timeline": ("results/fig_timeline.csv (drawn as results/charts/article_timeline.png) recomputed from results/instances.json and git commit times by analysis/article_figures.py", lambda: fig_check("fig_timeline.csv", "timeline_rows", "article_timeline.png")),
    "tbl_summary": ("results/sessions.csv (reach, max_chip_run, rage_on_chip), results/f1_qualified_verdicts.csv, freeze/defect_set.json ceilings; module 7 population", lambda: tbl_summary()),
    "tbl_survival": ("results/f1_qualified_verdicts.csv, activation-default, by defect and population", lambda: tbl_survival()),
    "qual_total": ("results/sessions.csv dead-chip sessions with max_chip_run >= 3, all populations", lambda: str(sum(1 for r in rows("results/sessions.csv") if r["base"].startswith("dead_control") and int(r["max_chip_run"]) >= 3))),
    "qual_caught": ("results/sessions.csv of those, rage_on_chip 1; check: none caught without a qualifying run", lambda: str(sum(1 for r in rows("results/sessions.csv") if r["base"].startswith("dead_control") and int(r["max_chip_run"]) >= 3 and r["rage_on_chip"] == "1")) if not any(r["base"].startswith("dead_control") and int(r["max_chip_run"]) < 3 and r["rage_on_chip"] == "1" for r in rows("results/sessions.csv")) else "CAUGHT WITHOUT QUALIFYING RUN"),
    "q10_act": ("results/sessions.csv module 7 dead_control_home_chip_10 activation sessions with max_chip_run >= 3", lambda: str(sum(1 for r in rows("results/sessions.csv") if r["population"] == "control" and r["arm_id"] == "dead_control_home_chip_10" and r["pairing_id"] == "activation-default" and int(r["max_chip_run"]) >= 3))),
    "q05_act": ("results/sessions.csv module 7 dead_control_home_chip_05 activation sessions with max_chip_run >= 3", lambda: str(sum(1 for r in rows("results/sessions.csv") if r["population"] == "control" and r["arm_id"] == "dead_control_home_chip_05" and r["pairing_id"] == "activation-default" and int(r["max_chip_run"]) >= 3))),
    "house_figures": ("report/figures/figure_data.json and the 3 SVGs, recomputed from source and re-rendered by analysis/house_figures.py", lambda: house_check()),
    "ret05_det": ("results/tpr_by_dose.csv control chip_05 retention detected", lambda: tpr("control", "dead_control_home_chip_05", "retention-default", "detected")),
    "ret10_det": ("results/tpr_by_dose.csv control chip_10 retention detected", lambda: tpr("control", "dead_control_home_chip_10", "retention-default", "detected")),
    "freeze_pushed": ("freeze/MANIFEST_AMENDED.json public_repo.pushed_utc", lambda: j("freeze/MANIFEST_AMENDED.json", "public_repo", "pushed_utc")),
    "spend_discarded": ("results/run_log_extract.json (the run log's fields these figures read) reruns[].engine_cost_usd, the 2 discarded module 7 runs", lambda: f"{sum(x['engine_cost_usd'] for e in json.loads((S / 'results/run_log_extract.json').read_text())['entries'] for x in e.get('reruns', [])):.2f}"),
    "n_discarded": ("results/run_log_extract.json (the run log's fields these figures read) reruns[] count", lambda: str(sum(len(e.get("reruns", [])) for e in json.loads((S / "results/run_log_extract.json").read_text())["entries"]))),
    "spend_total_engine": ("spend_m7_engine + spend_m8_engine + spend_discarded", lambda: f"{sum(float(r['engine_cost_usd']) for r in rows('results/covariates_by_arm.csv')) + sum(x['engine_cost_usd'] for e in json.loads((S / 'results/run_log_extract.json').read_text())['entries'] for x in e.get('reruns', [])):.2f}"),
    "budget_7": ("tools/inference_budget.json engine_budgets_usd 7", lambda: f"{j('tools/inference_budget.json', 'engine_budgets_usd', '7'):.2f}"),
    "budget_8": ("tools/inference_budget.json engine_budgets_usd 8", lambda: f"{j('tools/inference_budget.json', 'engine_budgets_usd', '8'):.2f}"),
    "budget_78": ("tools/inference_budget.json engine_budgets_usd 7 + 8", lambda: f"{j('tools/inference_budget.json', 'engine_budgets_usd', '7') + j('tools/inference_budget.json', 'engine_budgets_usd', '8'):.2f}"),
    "spend_m7_engine": ("results/covariates_by_arm.csv engine_cost_usd, the 12 module 7 runs analyzed", lambda: f"{sum(float(r['engine_cost_usd']) for r in rows('results/covariates_by_arm.csv') if r['population'] == 'control'):.2f}"),
    "spend_m8_engine": ("results/covariates_by_arm.csv engine_cost_usd, the 15 module 8 runs (engine run_summary.cost_usd_total)", lambda: f"{sum(float(r['engine_cost_usd']) for r in rows('results/covariates_by_arm.csv') if r['population'] != 'control'):.2f}"),
}
for d, a, r in (("chip05", "dead_control_home_chip_05", ""), ("chip10", "dead_control_home_chip_10", ""), ("server", "server_error_saved_route", ""),
                ("total", "entry_removal_saved_total", ""), ("partial", "entry_removal_saved_partial", "")):
    for tag, pairing in (("act", "activation-default"), ("ret", "retention-default")):
        ENTRIES[f"v7_{d}_{tag}"] = (f"results/population_control/detection_outcomes.csv {a}@{pairing} verdict", (lambda a=a, pairing=pairing: outc("control", a, pairing)))

# Digits in the template's own text that are structure, not figures. Each phrase is matched literally.
NON_FIGURE = ["axis 1", "axis 2", "module 7", "module 8", "Amendment 1", "Amendment 2", "the 3 resampling arms", "3 resampled populations",
              "2 reseeds", "1 perturbed archetype mix", "1 session per persona", "2 quantities", "1 verdict per run", "95% interval",
              "2 ways", "0 by construction", "1 observation per arm", "1 build state", "under 3 resampled", "in the 3 resampled",
              "each resampled population", "all 3", "2 pairings", "sha256", "DIFF-5", "REC-6", "Two module 7 runs", "the 3 resampled baselines", "a run of 3", "run of 3 or more", "the 2 partial-scope runs", "on 1 run", "from 1 run", "rests on 1 run", "Audit finding F1", "Module 7's", "Module 8's", "the 3 consecutive unchanged clicks", "Draft, 2026-10-11.", "3 or more consecutive clicks", "all 4 populations", "the 3 resampled", "modules 7 and 8", "the 1-node StateGraph", "maps 1 node and 0 actions", "Min, 2026-10-11", "on 2 instrument conditions", "Escalation 001", "the intermittent 1-node crawl", "decided 2026-10-11", "deferred 2026-10-11", "written by the author on 2026-10-11", "gated on 2 instrument conditions", "Escalation 001 gets", "Figure 1.", "Figure 2.", "Figure 3.", "the 3 resampled populations", "module 7 population", "module 7 hit", "module 9's"]


def compute():
    out = {}
    for k, (src, fn) in ENTRIES.items():
        try:
            out[k] = {"source": src, "rendered": str(fn())}
        except Exception as e:  # an unreachable figure is a failure, never a skip
            out[k] = {"source": src, "rendered": None, "error": repr(e)}
    return out


def render(reg, TEMPLATE):
    t = TEMPLATE.read_text()
    missing = sorted(set(re.findall(r"\{\{(\w+)\}\}", t)) - set(reg))
    if missing:
        raise SystemExit(f"template ids with no registry entry: {missing}")
    return re.sub(r"\{\{(\w+)\}\}", lambda m: reg[m.group(1)]["rendered"], t)


def stray_digits(TEMPLATE):
    t = TEMPLATE.read_text()
    t = re.sub(r"\{\{\w+\}\}", "", t)
    t = re.sub(r"`[^`]*`", "", t)
    t = re.sub(r"\]\([^)]*\)", "]", t)
    for ph in NON_FIGURE:
        t = t.replace(ph, "")
    return [m.group(0) for m in re.finditer(r"\S*\d\S*", t)]


def main():
    reg = compute()
    if "--render" in sys.argv:
        REGISTRY.write_text(json.dumps({"_what": "every figure in report/study.md, with its source; recomputed by analysis/verify_report_figures.py",
                                        "entries": reg, "non_figure_phrases": NON_FIGURE}, indent=2) + "\n")
        for TEMPLATE, REPORT in DOCS:
            REPORT.write_text(render(reg, TEMPLATE))
        print(f"rendered {len(DOCS)} documents from {len(reg)} registry entries")
    recorded = json.loads(REGISTRY.read_text())["entries"]
    fails = []
    for k, v in reg.items():
        ok = v["rendered"] is not None and recorded.get(k, {}).get("rendered") == v["rendered"]
        print(f"  {'ok  ' if ok else 'FAIL'} {k} = {v['rendered']}  <- {v['source']}")
        fails += [] if ok else [k]
    same, stray = True, []
    for TEMPLATE, REPORT in DOCS:
        sm = REPORT.read_text() == render(recorded, TEMPLATE)
        st = stray_digits(TEMPLATE)
        print(f"  {'ok  ' if sm else 'FAIL'} {REPORT.relative_to(S)} is exactly its template rendered from the registry")
        print(f"  {'ok  ' if not st else 'FAIL'} no unregistered figure in {TEMPLATE.relative_to(S)} {st if st else ''}")
        same, stray = same and sm, stray + st
    ok = not fails and same and not stray
    print("VERIFY PASS" if ok else f"VERIFY FAIL: {fails}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
