"""Module 9: the analysis the freeze specifies, run once over the completed runs.

    .venv/bin/python -B analysis/build_m9.py

NEW CODE, permitted by freeze amendment 1 item 8 (spec 09, Permitted downstream changes):
the per-session table, the reach join, the export aggregates and the survival result. It
calls the frozen code for every statistic (clustered.py, power.py, reach.py, normalize.py,
export_study_table.py) and changes no verdict: verdicts come only from detect.py's
results/population_<p>/detection_outcomes.csv, written before this file runs.

Choices spec 09 leaves open are taken as stated in DISCLOSED below and written into
results/analysis_provenance.json; each was fixed from spec text, not from the results.
"""
from __future__ import annotations

import csv
import hashlib
import json
import pathlib
import sys

S = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(S / "analysis"))
import clustered  # noqa: E402
import power  # noqa: E402
from export_study_table import build_rows, FIELDS  # noqa: E402
from load_engine import load_findings, load_sessions  # noqa: E402
from normalize import normalize_element, normalize_locus  # noqa: E402
from reach import reached_site  # noqa: E402

R = S / "results"
SEED = json.loads((S / "freeze/amendments/2026-10-06-amendment-1.json").read_text())["bootstrap_seed"]
ICC = round(json.loads((S / "freeze/n_per_arm.json").read_text())["power"]["substrate_icc"]["forward_eligible"]["icc"], 3)  # 0.555, operative
DEFECTS = {d["defect_id"]: d for d in json.loads((S / "freeze/defect_set.json").read_text())["defects"]}
CHIP = ("dead_control_home_chip_05", "dead_control_home_chip_10")
POPS = ("control", "rs_reseed_1", "rs_reseed_2", "rs_mix")
DISCLOSED = {
    "per_session_detection": "rage_click defects only (the 2 chip defects): a session is detected when a rage_click finding's evidence.incident_by_session names that session with the defect's element (eid or target name). Per-run verdicts for every other defect. Never averaged (amendment 1 item 8).",
    "paired_outcomes": "rage_click_present (primary, every pairing), complete_verified (activation-default only; retention-default carries no completion_family_outcome, ruled 2026-10-05), step_count. time_to_completion excluded: undefined for non-completers, which would trip ClusterKeyMismatch on missing data (dry read 09 #15).",
    "survival_denominator": "module 7 hits at activation-default, the only pairing module 8 runs; a hit survives a population when detect.py scores the same defect a hit in that population's arm (spec 09 output 6).",
    "rec6_per_finding_path": "per baseline hit, presence in the resampled arm of any finding detect.py matched to that defect with verdict hit; must equal the arm-level count.",
    "power_curve": "power.py power-at-n and clustered-rate at the realized per-session rage_click detection rate, p0 the control arm's rate on the same element, icc 0.555 (operative, probes/icc_forward_eligible.json), k0 1 (sessions_per_persona 1).",
    "fpr": "false positives counted per seeded arm against its own population's sealed baseline; no per-session denominator exists for url-level findings, so the figure is a count per run. The control arm's FPR is 0 by construction (spec 09, amendment 1 item 8).",
}


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def write_csv(path, rows, fields=None):
    fields = fields or list(rows[0].keys())
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def entries():
    log = json.loads((S / "runs/run_log.json").read_text())
    for e in log["entries"]:
        e["population"] = e.get("population_id") or "control"
        e["base"] = e["defect_id"] or "control"
    return log, log["entries"]


def outcomes():
    out = {}
    for p in POPS:
        for r in csv.DictReader((R / f"population_{p}/detection_outcomes.csv").open()):
            arm, pairing = r["arm_id"].split("@")
            out[(p, arm, pairing)] = r
    return out


def rage_sessions(findings, defect=None):
    """Session ids a rage_click finding names; with a defect, only incidents on its element."""
    want = {normalize_element(defect["location"]["element"])} if defect else None
    hits = set()
    for f in findings:
        if f["taxonomy_type"] != "rage_click":
            continue
        for sid, inc in ((f.get("evidence") or {}).get("incident_by_session") or {}).items():
            if not isinstance(inc, dict):
                continue
            names = {normalize_element(inc.get(k)) for k in ("eid", "target_name") if inc.get(k)}
            if want is None or names & want:
                hits.add(str(sid))
    return hits


def session_table(ents):
    import duckdb
    rows = []
    for e in ents:
        run_id, app_id, sessions, _ = load_sessions(pathlib.Path(e["events_db_path"]))
        findings, _ = load_findings(pathlib.Path(e["warehouse_path"]), run_id, app_id)
        con = duckdb.connect(e["events_db_path"], read_only=True)
        term = {str(s): (json.loads(p) if isinstance(p, str) else p) for s, p in con.execute(
            "select session_id, any_value(payload) from events where kind='session_terminal' group by 1").fetchall()}
        # longest run of consecutive chip decisions in one unchanged state, per session (the rage rule needs 3)
        chip = DEFECTS[CHIP[0]]["location"]["element"]
        runs, cur, prev = {}, {}, {}
        for sid, sh, eid in con.execute("select session_id, state_hash, json_extract_string(payload,'$.eid') from events where kind='decision' order by session_id, event_id").fetchall():
            sid = str(sid)
            if eid == chip:
                cur[sid] = cur.get(sid, 0) + 1 if prev.get(sid) == sh else 1
                prev[sid] = sh
                runs[sid] = max(runs.get(sid, 0), cur[sid])
            else:
                cur[sid], prev[sid] = 0, None
        con.close()
        any_rage = rage_sessions(findings)
        chip_rage = rage_sessions(findings, DEFECTS[CHIP[0]])
        for sid, t in term.items():
            ev = sessions.get(sid, [])
            rows.append({
                "population": e["population"], "arm_id": e["arm_id"], "base": e["base"], "pairing_id": e["pairing_id"],
                "run_id": run_id, "run_seed": e["run_seed"], "persona_id": t.get("persona_id"), "session_id": sid,
                "step_count": t.get("step_count"), "outcome": t.get("outcome"),
                "complete_verified": int(t.get("outcome") == "complete_verified"),
                "budget_limited": int(t.get("outcome") == "budget_abandon"),
                "rage_click_present": int(sid in any_rage), "rage_on_chip": int(sid in chip_rage),
                "max_chip_run": runs.get(sid, 0), "reached_chip": reached_site(ev, DEFECTS[CHIP[0]]), "reached_saved": reached_site(ev, DEFECTS["entry_removal_saved_partial"]),
            })
    return sorted(rows, key=lambda r: (r["population"], r["arm_id"], r["pairing_id"], r["persona_id"] or "", r["session_id"]))


def chip_click_behavior(ents):
    """What personas do at the dead chip (founder instruction 2026-10-09): chip decisions per
    session and the longest run of consecutive chip decisions in one unchanged state. The
    rage_click rule needs a run of 3; this shows how often personas produce one."""
    import duckdb
    out = []
    for e in ents:
        if e["base"] not in CHIP:
            continue
        con = duckdb.connect(e["events_db_path"], read_only=True)
        rows = con.execute("select session_id, state_hash, json_extract_string(payload,'$.eid') from events where kind='decision' order by session_id, event_id").fetchall()
        con.close()
        per = {}
        for sid, sh, eid in rows:
            per.setdefault(str(sid), []).append((sh, eid))
        clicks, best = [], []
        for seq in per.values():
            n = run = b = 0
            prev = None
            for sh, eid in seq:
                if eid == DEFECTS[CHIP[0]]["location"]["element"]:
                    n += 1
                    run = run + 1 if prev == sh else 1
                    prev = sh
                    b = max(b, run)
                else:
                    prev, run = None, 0
            clicks.append(n)
            best.append(b)
        clicks.sort()
        out.append({"population": e["population"], "arm_id": e["arm_id"], "pairing_id": e["pairing_id"], "defect_id": e["base"],
                    "n_sessions": len(per), "chip_decisions_median": clicks[len(clicks) // 2] if len(clicks) % 2 else (clicks[len(clicks) // 2 - 1] + clicks[len(clicks) // 2]) / 2,
                    "chip_decisions_max": max(clicks), "sessions_run_ge_2": sum(x >= 2 for x in best), "sessions_run_ge_3": sum(x >= 3 for x in best)})
    return sorted(out, key=lambda r: (r["defect_id"], r["population"], r["pairing_id"]))


def per_archetype(sess):
    """Detection and reach per archetype for every arm (audit F2): sessions within an archetype
    share the run's decision cache, so per-session counts are reported beside per-archetype ones."""
    out = {}
    for r in sess:
        arch = (r["persona_id"] or "").rsplit("_", 1)[0]
        k = (r["population"], r["arm_id"], r["pairing_id"], arch)
        o = out.setdefault(k, {"population": r["population"], "arm_id": r["arm_id"], "pairing_id": r["pairing_id"], "defect_id": r["base"],
                               "archetype": arch, "n_sessions": 0, "reached_chip": 0, "rage_on_chip": 0, "reached_saved": 0})
        o["n_sessions"] += 1
        for f in ("reached_chip", "rage_on_chip", "reached_saved"):
            o[f] += int(r[f])
    return [out[k] for k in sorted(out)]


def f1_qualified(outc):
    """Each frozen verdict with the signal behind it and whether that exact finding (same
    finding_id, so same type and locus) ever fired where its defect was absent: as a seeded-arm
    false positive in any population, or in any sealed control baseline (audit F1)."""
    elsewhere = {}
    for p in POPS:
        for r in csv.DictReader((R / f"population_{p}/false_positives.csv").open()):
            elsewhere.setdefault(r["finding_id"], []).append(f"false positive in {r['arm_id']} ({p})")
        b = json.loads((S / ("freeze/baseline.measured.json" if p == "control" else f"freeze/baseline.measured.{p}.json")).read_text())
        for r in b["baseline"]:
            elsewhere.setdefault(r["finding_id"], []).append(f"sealed baseline {p}/{r['pairing_id']}")
    types = {}
    for p in POPS:
        for a in json.loads((R / f"population_{p}/arms.json").read_text())["arms"]:
            for f in a["findings"]:
                types[f["finding_id"]] = (f["taxonomy_type"], "element (rage_click evidence)" if f["taxonomy_type"] == "rage_click" else "page (url locus)")
    # rage_click identity is archetype-scoped, so a shared finding_id is not the same element.
    # For rage_click the test is element evidence: a rage incident on the defect's element in an
    # arm whose seeded defect is not at that element.
    chip_el = {normalize_element(DEFECTS[CHIP[0]]["location"]["element"])}
    chip_elsewhere = []
    for p in POPS:
        for a in json.loads((R / f"population_{p}/arms.json").read_text())["arms"]:
            if a["defects"] and a["defects"][0]["defect_id"] in CHIP:
                continue
            for f in a["findings"]:
                if f["taxonomy_type"] != "rage_click":
                    continue
                for inc in ((f.get("evidence") or {}).get("incident_by_session") or {}).values():
                    if isinstance(inc, dict) and {normalize_element(inc.get("eid")), normalize_element(inc.get("target_name"))} & chip_el:
                        chip_elsewhere.append(f"rage on the chip in {a['arm_id']} ({p})")
    rows_ = []
    for (p, arm, pairing), o in sorted(outc.items()):
        ids = [x for x in o["matched_finding_ids"].split(";") if x]
        if o["defect_id"] in CHIP:
            fired = sorted(set(chip_elsewhere))
        else:
            fired = sorted({w for i in ids for w in elsewhere.get(i, [])})
        sig = sorted({types[i][0] for i in ids if i in types})
        res = sorted({types[i][1] for i in ids if i in types})
        if o["verdict"] == "hit":
            status = "stands: element-level signal" if res == ["element (rage_click evidence)"] and not fired else (
                "qualified: the same finding fired without its defect" if fired else "qualified: page-level signal on 1 run")
        elif o["defect_id"] == "entry_removal_saved_partial":
            status = "not scoreable: its only expected type is unlocalized, so it cannot be a hit by construction"
        else:
            status = o["verdict"]
        rows_.append({"population": p, "arm_id": arm, "pairing_id": pairing, "defect_id": o["defect_id"], "frozen_verdict": o["verdict"],
                      "signal_types": ";".join(sig), "signal_resolution": ";".join(res), "same_finding_fired_without_defect": " | ".join(fired),
                      "f1_status": status})
    return rows_


def main():
    log, ents = entries()
    outc = outcomes()
    sess = session_table(ents)
    write_csv(R / "sessions.csv", sess)
    by_arm = {}
    for r in sess:
        by_arm.setdefault((r["population"], r["arm_id"], r["pairing_id"]), []).append(r)

    # 3. tpr_by_dose: (a) per-session rage_click on the chip; (b) per-run verdicts
    tpr = []
    for (p, arm, pairing), rows in sorted(by_arm.items()):
        base = rows[0]["base"]
        if base in CHIP:
            d = DEFECTS[base]
            rr = [dict(r, detected=r["rage_on_chip"]) for r in rows]
            res = clustered.clustered_rate(rr, "detected", structure="within_arm", icc=ICC, seed=SEED)
            reached = sum(r["reached_chip"] for r in rows)
            det_reached = sum(1 for r in rows if r["reached_chip"] and r["rage_on_chip"])
            tpr.append({"quantity": "a_per_session_rage_click", "population": p, "arm_id": arm, "pairing_id": pairing,
                        "defect_id": base, "dose_type": d["dose"]["dose_type"], "dose": d["dose"].get("value"),
                        "n_sessions": len(rows), "detected": sum(r["rage_on_chip"] for r in rows), "rate": round(res["rate"], 4),
                        "ci95_lo": round(res["ci95"][0], 4), "ci95_hi": round(res["ci95"][1], 4), "n_reached": reached,
                        "detection_rate_given_reached": round(det_reached / reached, 4) if reached else "",
                        "run_verdict": outc[(p, arm, pairing)]["verdict"], "icc": ICC, "k0": res["k0"], "seed": SEED})
    for (p, arm, pairing), o in sorted(outc.items()):
        d = DEFECTS[o["defect_id"]]
        tpr.append({"quantity": "b_per_run_verdict", "population": p, "arm_id": arm, "pairing_id": pairing,
                    "defect_id": o["defect_id"], "dose_type": d["dose"]["dose_type"], "dose": d["dose"].get("value", d["dose"].get("level_id")),
                    "n_sessions": o["n_sessions"], "run_verdict": o["verdict"]})
    fields = ["quantity", "population", "arm_id", "pairing_id", "defect_id", "dose_type", "dose", "n_sessions", "detected", "rate",
              "ci95_lo", "ci95_hi", "n_reached", "detection_rate_given_reached", "run_verdict", "icc", "k0", "seed"]
    write_csv(R / "tpr_by_dose.csv", tpr, fields)

    # 3b. paired contrasts: seeded vs its population's control, same run seed
    pc = []
    for (p, arm, pairing), rows in sorted(by_arm.items()):
        if rows[0]["base"] == "control":
            continue
        ctl = next(v for (pp, a, pr), v in by_arm.items() if pp == p and pr == pairing and v[0]["base"] == "control")
        outs = ["rage_click_present", "step_count"] + (["complete_verified"] if pairing == "activation-default" else [])
        for oc in outs:
            res = clustered.paired_contrast(ctl, rows, oc, seed=SEED)
            pc.append({"population": p, "defect_id": rows[0]["base"], "pairing_id": pairing, "outcome": oc,
                       "primary": int(oc == "rage_click_present"), "n_personas": res["n_personas"],
                       "mean_difference": round(res["mean_difference"], 4), "ci95_lo": round(res["ci95"][0], 4),
                       "ci95_hi": round(res["ci95"][1], 4), "seed": SEED})
    write_csv(R / "paired_contrasts.csv", pc)

    # 4. false positives (seeded arms vs own sealed baseline) and baseline size
    fpr = []
    for p in POPS:
        n_by_arm = {}
        for r in csv.DictReader((R / f"population_{p}/false_positives.csv").open()):
            n_by_arm.setdefault(r["arm_id"], []).append(r)
        for (pp, arm, pairing), o in outc.items():
            if pp != p:
                continue
            fps = n_by_arm.get(f"{arm}@{pairing}", [])
            loci = {}
            for f in fps:
                k = f"{f['taxonomy_type']}:{normalize_locus(f['normalized_locus'] or '') if f['normalized_locus'] else '(segment)'}"
                loci[k] = loci.get(k, 0) + 1
            fpr.append({"row": "seeded_arm_false_positives", "population": p, "arm_id": arm, "pairing_id": pairing,
                        "n_false_positives": len(fps), "by_type_and_locus": json.dumps(loci, sort_keys=True)})
        b = json.loads((S / ("freeze/baseline.measured.json" if p == "control" else f"freeze/baseline.measured.{p}.json")).read_text())
        for pairing, v in b["per_pairing"].items():
            fpr.append({"row": "baseline_size_by_pairing (upper bound)", "population": p, "arm_id": "control", "pairing_id": pairing,
                        "n_false_positives": v["n_rows"], "by_type_and_locus": json.dumps(sorted(r["locus_display"] for r in b["baseline"] if r["pairing_id"] == pairing))})
    write_csv(R / "fpr_control.csv", fpr)

    # 5. power curve at realized per-session rates
    pw = []
    for t in (x for x in tpr if x["quantity"] == "a_per_session_rage_click" and x["population"] == "control"):
        ctl = by_arm[("control", "control", t["pairing_id"])]
        p0 = sum(r["rage_on_chip"] for r in ctl) / len(ctl)
        p1 = t["rate"]
        row = {"defect_id": t["defect_id"], "dose": t["dose"], "pairing_id": t["pairing_id"], "p0_control": round(p0, 4), "p1_realized": p1,
               "icc": ICC, "k0": 1.0, "frozen_n": t["n_sessions"]}
        if p1 > p0:
            row["sessions_to_80pct"] = power.clustered_rate_n(p0, p1, ICC, 1.0)["n_sessions_per_arm"]
            row["achieved_power_at_frozen_n"] = round(power.power_at_n(int(t["n_sessions"]), p0, p1, ICC, 1.0)["power"], 4)
        else:
            row["sessions_to_80pct"] = "undefined (realized rate not above control)"
            row["achieved_power_at_frozen_n"] = ""
        pw.append(row)
    write_csv(R / "power_curve.csv", pw, ["defect_id", "dose", "pairing_id", "p0_control", "p1_realized", "icc", "k0", "frozen_n", "sessions_to_80pct", "achieved_power_at_frozen_n"])

    # 6. resampling survival + REC-6
    surv = []
    hits7 = [o["defect_id"] for (p, a, pr), o in outc.items() if p == "control" and pr == "activation-default" and o["verdict"] == "hit"]
    arm_level = per_finding = 0
    for dft in sorted(set(o["defect_id"] for (p, a, pr), o in outc.items() if p == "control" and pr == "activation-default")):
        row = {"defect_id": dft, "module_7_verdict": outc[("control", dft, "activation-default")]["verdict"], "baseline_hit": int(dft in hits7)}
        for p in POPS[1:]:
            o = outc.get((p, f"{dft}__{p}", "activation-default"))
            row[p] = o["verdict"] if o else "not run (amendment 2)"
            if dft in hits7 and o:
                arm_level += o["verdict"] == "hit"
                per_finding += o["verdict"] == "hit" and bool(o["matched_finding_ids"])
        surv.append(row)
    n_tests = len(hits7) * 3
    share = arm_level / n_tests if n_tests else None
    by_family = {}
    for fam, pops in (("jitter_reseed", ("rs_reseed_1", "rs_reseed_2")), ("perturbed_mix", ("rs_mix",))):
        k = sum(1 for r in surv if r["baseline_hit"] for p in pops if r[p] == "hit")
        by_family[fam] = {"survived": k, "tests": len(hits7) * len(pops)}
    notes = ("archetype-keyed cache: the L1 decision cache is keyed by archetype_id and L2/L3 prompts use only the archetype-level persona, so jitter reseeding perturbs only L0 rule decisions, think-time and input dynamics; a jitter-reseed survival result tests persona-construction sensitivity on those paths only, and must never be presented as perturbing the full decision path. "
             "rs_mix keeps run seed 42, so 12 of its 19 personas (first_time_novice and low_tech_literacy_user) are the same individuals with the same session seeds as module 7's activation-default arms (dry read 10 #15). "
             "entry_removal_saved_partial ran no resampling arms (amendment 2): it cannot be a hit by construction (recorded verdict near_miss_wrong_type). "
             "server_error_saved_route was a module 7 miss and is not in the survival denominator; it scored a hit in rs_mix.")
    for r in surv:
        r["notes"] = notes
    write_csv(R / "resampling_survival.csv", surv)
    (R / "resampling_survival_notes.md").write_text("# Resampling survival: interpretation constraints\n\n" + notes.replace(". ", ".\n\n") + "\n")
    summary = {"baseline_hits": hits7, "tests": n_tests, "survived_arm_level": arm_level, "survived_per_finding": per_finding,
               "survival_share": share, "by_family": by_family}
    (R / "resampling_survival_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    A = {a["id"]: a for g in json.loads((S / "design/assertions.json").read_text()).values() if isinstance(g, list) for a in g}
    (R / "assertions_module9.json").write_text(json.dumps({"results": [{"id": "REC-6", "result": "PASS" if arm_level == per_finding and n_tests else "FAIL",
        "assert": A["REC-6"]["assert"], "owner_on_fail": A["REC-6"]["owner_on_fail"],
        "detail": {"arm_level_survivals": arm_level, "per_finding_survivals": per_finding, "tests": n_tests}}]}, indent=2) + "\n")

    # 7. ICC
    (R / "icc_realized.json").write_text(json.dumps({"probe_icc": ICC, "probe_source": "probes/icc_forward_eligible.json (n_per_arm.json operative_icc)",
        "design_effect_within_arm": clustered.design_effect(ICC, 1.0), "k0_within_arm": 1.0,
        "realized_icc": None, "why_not_estimated": "sessions_per_persona is 1 in every arm, so each persona is 1 observation per arm and clustered.icc_oneway raises IccNotEstimable; pooling across arms would confound the ICC with the treatment. Not estimated, as ruled (amendment 1 item 8)."}, indent=2) + "\n")

    # 8. export table
    agg = []
    for (p, arm, pairing), o in sorted(outc.items()):
        rows = by_arm[(p, arm, pairing)]
        e = next(x for x in ents if x["arm_id"] == arm and x["pairing_id"] == pairing)
        tc = e["tier_counts"] if isinstance(e["tier_counts"], dict) else json.loads(e["tier_counts"])
        reached = sum(r["reached_chip"] if o["defect_id"] in CHIP else r["reached_saved"] for r in rows)
        fps = next(f for f in fpr if f["row"] == "seeded_arm_false_positives" and f["population"] == p and f["arm_id"] == arm and f["pairing_id"] == pairing)
        un = next(r for r in csv.DictReader((R / f"population_{p}/unlocalized_by_arm.csv").open()) if r["arm_id"] == f"{arm}@{pairing}")
        d = DEFECTS[o["defect_id"]]
        agg.append({"arm_id": f"{arm}@{pairing}", "pairing_id": pairing, "defect_id": o["defect_id"], "class_id": d["class_id"],
                    "dose_type": d["dose"]["dose_type"], "dose": d["dose"].get("value", d["dose"].get("level_id")), "n_sessions": len(rows),
                    "n_personas": len({r["persona_id"] for r in rows}), "n_reached": reached, "reach_rate": round(reached / len(rows), 4),
                    "n_hit": int(o["verdict"] == "hit"), "n_near_miss_wrong_type": int(o["verdict"] == "near_miss_wrong_type"),
                    "n_near_miss_wrong_element": int(o["verdict"] == "near_miss_wrong_element"), "n_miss": int(o["verdict"] == "miss"),
                    "detection_rate_given_reached": "", "n_false_positives": fps["n_false_positives"], "n_unlocalized_findings": un["n_unlocalized"],
                    "tier_l0": tc.get("L0", 0), "tier_l1": tc.get("L1", 0), "tier_l2": tc.get("L2", 0), "tier_l3": tc.get("L3", 0),
                    "cost_usd_engine_reported": e["engine_cost_usd"], "icc_used": ICC, "k0_used": 1.0, "design_effect_used": clustered.design_effect(ICC, 1.0)})
    write_csv(R / "export_table.csv", build_rows(agg), FIELDS)

    # covariates beside detection (spec 09 done criterion; dry read 09 #16, 10 #22)
    vol = {}
    for ln in (S / "runs/target_data_volume.jsonl").read_text().splitlines():
        x = json.loads(ln)
        vol.setdefault(x.get("label", "").rsplit(":", 1)[0], {})[x.get("label", "").rsplit(":", 1)[-1]] = x
    cov = [{"population": e["population"], "arm_id": e["arm_id"], "pairing_id": e["pairing_id"],
            "budget_limited_share": e["budget_limited_share"], "budget_limited_by_reason": json.dumps(e["budget_limited_by_reason"]),
            "n_sessions_zero_step": e["n_sessions_zero_step"], "engine_cost_usd": e["engine_cost_usd"],
            "app_searches": (e.get("api") or {}).get("app_searches", ""), "app_usd_est": (e.get("api") or {}).get("app_usd_est", ""),
            "volume_rows_start_end": json.dumps(
                {k: (sum(v.get("row_counts", {}).values()) if isinstance(v.get("row_counts"), dict) else None) for k, v in vol.get(f"{e['arm_id']}:{e['pairing_id']}", {}).items()})}
           for e in ents]
    write_csv(R / "covariates_by_arm.csv", cov)
    write_csv(R / "chip_click_behavior.csv", chip_click_behavior(ents))
    write_csv(R / "per_archetype_detection.csv", per_archetype(sess))
    write_csv(R / "f1_qualified_verdicts.csv", f1_qualified(outc))

    prov = json.loads((R / "analysis_provenance.json").read_text())
    prov.update({"bootstrap_seed": SEED, "icc_used": ICC, "run_ids": sorted({e["run_id"] for e in ents}),
                 "invocations": ["analysis/load_engine.py per (arm, pairing) into results/population_<p>/arms.json",
                                 "analysis/detect.py --arms results/population_<p> --baseline <population baseline> --sealing-record freeze/baseline_seal.<p>.json",
                                 ".venv/bin/python -B analysis/build_m9.py"],
                 "new_code_sha256": {"analysis/build_m9.py": sha(S / "analysis/build_m9.py")},
                 "disclosed_choices": DISCLOSED,
                 "survival": summary})
    (R / "analysis_provenance.json").write_text(json.dumps(prov, indent=2) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
