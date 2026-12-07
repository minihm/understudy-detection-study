import csv, json, pathlib, subprocess, sys, itertools
S=pathlib.Path("/Users/minihm/Downloads/simulapp-detection-study")
sys.path.insert(0,str(S/"analysis"))
fails=[]
def chk(ok,label,extra=""):
    print(f"  {'ok  ' if ok else 'FAIL'} {label}{('  '+extra) if extra else ''}")
    if not ok: fails.append(label)

print("MODULE 4 DONE CRITERIA")
for f in ("matching_table.json","reach.py","detect.py","clustered.py","power.py",
          "export_study_table.py","export_schema.json","metrics_registry.json",
          "baseline_protocol.json","normalize.py","load_engine.py","check_engine_join.py"):
    chk((S/"analysis"/f).exists(), f"output exists: analysis/{f}")

# fixture reproduces expected exactly
subprocess.run([sys.executable,"analysis/detect.py","--fixture"],cwd=S,capture_output=True)
act={(r["arm_id"],r["defect_id"]):r["verdict"] for r in csv.DictReader((S/"analysis/fixture/detection_outcomes.actual.csv").open())}
exp={(r["arm_id"],r["defect_id"]):r["verdict"] for r in csv.DictReader((S/"analysis/fixture/fixture_expected.csv").open())}
chk(act==exp,"fixture VERDICTS match fixture_expected.csv on every (arm_id, defect_id)",
    f"{len(exp)} rows; the other 8 output columns have no expected value (spec 04)")
branches=set(exp.values())
chk({"hit","near_miss_wrong_type","near_miss_wrong_element","miss"}<=branches,
    "fixture covers every verdict branch", str(sorted(branches)))
afp={(r["arm_id"],r["finding_id"]) for r in csv.DictReader((S/"analysis/fixture/false_positives.actual.csv").open())}
efp={(r["arm_id"],r["finding_id"]) for r in csv.DictReader((S/"analysis/fixture/fixture_expected_false_positives.csv").open())}
chk(afp==efp,"fixture reproduces the expected false positive exactly")
chk(not any(a.startswith("control") for a,_ in afp),"no false positive is emitted from a control arm")

# REC-2 (founder ruling 2026-10-03): the reconciliation counts the same population on both
# paths, so unlocalized findings are reported per arm and subtracted in the formula.
un={r["arm_id"]:int(r["n_unlocalized"]) for r in csv.DictReader((S/"analysis/fixture/unlocalized_by_arm.actual.csv").open())}
fx=json.loads((S/"analysis/fixture/arms.json").read_text())["arms"]
chk(set(un)=={a["arm_id"] for a in fx}, "unlocalized findings are reported per arm, for every arm, as their own figure")
UNLOC=set(json.loads((S/"analysis/matching_table.json").read_text())["localization_classes"]["unlocalized"]["generators"])
from detect import load_baseline, locus_sha256  # the pinned baseline shape (freeze amendment 1)
base=set(load_baseline(S/"analysis/fixture/baseline.json"))
outs=list(csv.DictReader((S/"analysis/fixture/detection_outcomes.actual.csv").open()))
fprows=list(csv.DictReader((S/"analysis/fixture/false_positives.actual.csv").open()))
rec2=[]
for a in fx:
    if not a["defects"]: continue
    matched={x for r in outs if r["arm_id"]==a["arm_id"] for x in r["matched_finding_ids"].split(";") if x}
    bm=sum(1 for f in a["findings"] if f.get("finding_id") not in matched and f["taxonomy_type"] not in UNLOC
           and (a["pairing_id"],f["taxonomy_type"],locus_sha256(str(f.get("evidence_locus","")))) in base)
    formula=len(a["findings"])-len(matched)-bm-un[a["arm_id"]]
    fpn=sum(1 for r in fprows if r["arm_id"]==a["arm_id"])
    rec2.append((a["arm_id"],fpn,formula))
chk(bool(rec2) and all(f==g for _,f,g in rec2),
    "REC-2 on the fixture: false_positives = findings - hits - near misses - baseline matches - unlocalized, per seeded arm",
    f"{len(rec2)} seeded arms")

# collision pairs, both directions, via the shared normalizer
from normalize import normalize_locus as N
chk(N("/Plans/")==N("/plans"),"collision pair A: differ before normalization, agree after")
chk(N("/plans")!=N("/plan"),"collision pair B: look similar, must stay distinct")
chk(N("/venues/conf_abc")==N("/venues/<id>"),"collision pair C: the one declared dynamic family unifies")
chk(N("/venues")!=N("/venues/<id>"),"collision pair D: the family requires an exact segment count")
chk(exp[("seed-hit-locus","d_locus_hit")]=="hit" and exp[("seed-distinct","d_distinct")]=="miss",
    "both collision pairs have an asserted VERDICT, not just a normalization result")

# one shared normalization function, used on both sides
srcs={f:(S/"analysis"/f).read_text() for f in ("detect.py","reach.py")}
chk(all("from normalize import" in t for t in srcs.values()),"detect.py and reach.py both import the shared normalizer")
chk(not any("def normalize_locus" in t for t in srcs.values()),"neither re-implements normalization")

# clustered.py: seeded determinism + refusal
import clustered
rows_a=[{"run_seed":"7","persona_id":f"p{i}","x":str(i%2)} for i in range(30)]
r1=clustered.clustered_rate(rows_a,"x",structure="within_arm",icc=0.555,seed=42)
r2=clustered.clustered_rate(rows_a,"x",structure="within_arm",icc=0.555,seed=42)
r3=clustered.clustered_rate(rows_a,"x",structure="within_arm",icc=0.555,seed=43)
chk(json.dumps(r1,sort_keys=True)==json.dumps(r2,sort_keys=True),"same seed gives byte-identical output")
chk(r1["ci95"]!=r3["ci95"],"a different seed gives different bootstrap intervals")
ctrl=[{"run_seed":"7","persona_id":f"p{i}","x":"0"} for i in range(10)]
seeded_ok=[{"run_seed":"7","persona_id":f"p{i}","x":"1"} for i in range(10)]
seeded_bad=[{"run_seed":"8","persona_id":f"p{i}","x":"1"} for i in range(10)]
try:
    clustered.paired_contrast(ctrl,seeded_ok,"x",seed=1); ok1=True
except Exception: ok1=False
chk(ok1,"paired contrast works on matching cluster keys")
try:
    clustered.paired_contrast(ctrl,seeded_bad,"x",seed=1); ok2=False
except clustered.ClusterKeyMismatch: ok2=True
except Exception: ok2=False
chk(ok2,"paired contrast REFUSES mismatched cluster keys with a named error")

# CAL-1: no global design effect; every clustered result carries its own icc and k0
chk(r1["design_effect"]==1.0 and r1["k0"]==1.0,"within_arm structure gives k0 1.0 and design effect 1.0")
pooled=clustered.clustered_rate(rows_a+rows_a,"x",structure="pooled_across_arms",icc=0.555,seed=42)
chk(pooled["k0"]>1.0,"pooled_across_arms structure gives k0 > 1", f"k0={pooled['k0']:.2f}")
pc=clustered.paired_contrast(ctrl,seeded_ok,"x",seed=1)
chk(pc["design_effect"] is None,"the paired contrast carries NO design effect")
ct=(S/"analysis/clustered.py").read_text()
chk("DESIGN_EFFECT =" not in ct and "DEFAULT_ICC" not in ct,"no module-level design effect or default icc constant")
try:
    clustered.clustered_rate(rows_a,"x",structure="whatever",icc=0.555,seed=1); ok3=False
except ValueError: ok3=True
chk(ok3,"sampling structure must be stated explicitly, no default")

# power.py has no default icc/k0
pt=(S/"analysis/power.py").read_text()
chk("icc: float," in pt and "k0: float," in pt,"power functions take icc and k0 as required arguments")

# CAL-1 (founder ruling 2026-10-03): icc_oneway REFUSES an unestimable ICC instead of returning
# a value, and clustered_rate carries the caller's measured ICC rather than estimating one.
def _raises(f):
    try: f(); return False
    except clustered.IccNotEstimable: return True
chk(_raises(lambda: clustered.icc_oneway([[1.0],[0.0],[1.0]])),
    "icc_oneway refuses 1-member clusters (it used to report 'computed', icc 1.0)")
chk(_raises(lambda: clustered.icc_oneway([[1.0,1.0],[1.0,1.0]])),
    "icc_oneway refuses 0/0 (it used to report icc 0.0)")
chk(_raises(lambda: clustered.icc_oneway([[1.0,0.0]])), "icc_oneway refuses fewer than 2 clusters")
try:
    clustered.clustered_rate(rows_a,"x",structure="within_arm",seed=1); no_default=False
except TypeError: no_default=True
chk(no_default, "clustered_rate has no default ICC: the measured one must be passed")
chk(r1["icc"]==pooled["icc"]==0.555, "every path reports the SAME measured ICC it was given, each with its own k0")

# export whitelist
import export_study_table as EX
rows=EX.build_rows([{"arm_id":"a","defect_id":"d","SECRET_ptext":"leak","persona_id":"p1"}])
chk("SECRET_ptext" not in rows[0] and "persona_id" not in rows[0],
    "export drops any field absent from the schema", f"{len(rows[0])} fields emitted")
chk(set(rows[0])==set(EX.FIELDS),"export emits exactly the enumerated fields")

# every reported metric is registered
reg={m["metric"] for m in json.loads((S/"analysis/metrics_registry.json").read_text())["metrics"]}
need={"tpr_by_dose","false_positive_rate","near_miss_rate","sessions_to_80pct_detection",
      "resampling_survival_share","icc_realized","design_effect_realized","reach_rate",
      "detection_rate_given_reached","unlocalized_finding_count"}
chk(need<=reg,"every study metric is registered with a validity class",f"{len(reg)} registered")
chk(all(m["validity_class"] in ("mechanical","behavioral-delta","preference-prediction")
        for m in json.loads((S/"analysis/metrics_registry.json").read_text())["metrics"]),
    "every registered metric has a valid validity class")

# reach: the two rates are never collapsed
import reach
rt=reach.rates([{"reached_site":1,"detected":1},{"reached_site":0,"detected":0},{"reached_site":1,"detected":0}])
chk(rt["reach_rate"]!=rt["detection_rate_given_reached"] and rt["_never_collapsed"],
    "reach reports 2 separate rates", f"reach={rt['reach_rate']:.2f} det|reached={rt['detection_rate_given_reached']:.2f}")
d={"location":{"url_path":"/Plans/","element":"(route)"}}
chk(reach.reached_site([{"kind":"ptext","url_pattern":"/plans"}],d)==1,
    "reach collision pair: uses the SAME normalizer as the matching table")
chk(reach.reached_site([{"kind":"ptext","url_pattern":"/plan"}],d)==0,
    "reach collision pair: /plan does not satisfy a /plans defect")
# A3 (founder ruling 2026-10-01): zero reach at total scope is expected, not a floor effect.
tot={"dose":{"dose_type":"scope","level_id":"total","k":4,"n":4}}
part={"dose":{"dose_type":"scope","level_id":"partial","k":2,"n":4}}
zr=[{"reached_site":0,"detected":1},{"reached_site":0,"detected":0}]
rt_tot=reach.rates(zr,tot); rt_part=reach.rates(zr,part)
chk(rt_tot["reach_zero_by_construction"] and rt_tot["detection_rate"]==0.5 and rt_tot["reach_rate"]==0.0,
    "total scope: zero reach is flagged as by construction and detection is taken over all sessions")
chk("reach_zero_by_construction" not in rt_part and rt_part["detection_rate_given_reached"] is None,
    "partial scope: zero reach stays a reach result, never relabeled as by construction")

# baseline seal refusal (spec 04, Done criteria). ADDED 2026-10-01: this criterion was in
# spec 04 from the start, detect.py did not implement it, and nothing here tested it, so
# this script printed MODULE 4 COMPLETE over a missing refusal (docs/escalations/003).
# Every case runs detect.py as a subprocess, the way modules 5, 7 and 9 invoke it.
import hashlib, shutil, tempfile
DETECT=pathlib.Path(__import__("os").environ.get("DETECT_PY", S/"analysis/detect.py"))
tmp=pathlib.Path(tempfile.mkdtemp(prefix="seal-"))
arms_dir=tmp/"arms"; arms_dir.mkdir()
shutil.copy(S/"analysis/fixture/arms.json",arms_dir/"arms.json")
base=tmp/"baseline.measured.json"; shutil.copy(S/"analysis/fixture/baseline.json",base)
good=tmp/"run_log_good.json"; good.write_text(json.dumps({"baseline_sealed_sha256":hashlib.sha256(base.read_bytes()).hexdigest()}))
bad=tmp/"run_log_bad.json"; bad.write_text(json.dumps({"baseline_sealed_sha256":"0"*64}))
def det(out,*extra):
    return subprocess.run([sys.executable,str(DETECT),"--arms",str(arms_dir),"--out",str(tmp/out),*extra],capture_output=True,text=True)
r=det("o1")
chk(r.returncode!=0 and "BaselineSealError" in (r.stdout+r.stderr) and not (tmp/"o1").exists(),
    "detect.py REFUSES seeded arms with no baseline, names the error, and writes nothing")
r=det("o2","--baseline",str(base))
chk(r.returncode!=0 and "BaselineSealError" in (r.stdout+r.stderr),"detect.py REFUSES a baseline with no sealing record")
r=det("o3","--baseline",str(base),"--sealing-record",str(bad))
chk(r.returncode!=0 and "BaselineSealError" in (r.stdout+r.stderr),"detect.py REFUSES a baseline whose sha256 does not match the seal")
r=det("o4","--baseline",str(base),"--sealing-record",str(good))
chk(r.returncode==0 and json.loads((tmp/"o4/classification_provenance.json").read_text())["baseline_mode"]=="sealed",
    "detect.py classifies against a baseline whose sha256 matches the seal, and records it")
r=det("o5","--empty-baseline-pilot")
chk(r.returncode==0 and json.loads((tmp/"o5/classification_provenance.json").read_text())["baseline_mode"]=="explicit_empty_pilot",
    "the pilot's empty baseline is EXPLICIT and recorded, never a default")
r=det("o6","--empty-baseline-pilot","--baseline",str(base))
chk(r.returncode!=0 and "BaselineSealError" in (r.stdout+r.stderr),"the pilot route cannot be combined with a real baseline")
# a wrong baseline SHAPE refuses by name rather than loading empty (freeze amendment 1, item 1)
for i,shape in enumerate(([], {"baseline":[]}, {"baseline":[{"pairing_id":"activation-default","taxonomy_type":"rage_click","evidence_locus":"rage_click:explorer"}],"pairings_with_no_findings":[]})):
    wb=tmp/f"wrong_shape_{i}.json"; wb.write_text(json.dumps(shape))
    ws=tmp/f"run_log_wrong_{i}.json"; ws.write_text(json.dumps({"baseline_sealed_sha256":hashlib.sha256(wb.read_bytes()).hexdigest()}))
    r=det(f"w{i}","--baseline",str(wb),"--sealing-record",str(ws))
    chk(r.returncode!=0 and "BaselineShapeError" in (r.stdout+r.stderr),
        f"detect.py REFUSES a sealed baseline of the wrong shape ({['a list','no pairings_with_no_findings','a raw locus, not its sha256'][i]}) by name")
shutil.rmtree(tmp)

# The join with the engine's REAL schema (founder ruling, 2026-10-01). ADDED because module 4
# passed every criterion above while detect.py and reach.py could not read the engine's
# output: the ledger stores no evidence_locus and decision events carry no url_pattern, and
# every test here used fixtures shaped like what the code expected. check_engine_join.py
# builds its databases from the engine's own DDL and runs engine tables -> load_engine.py
# -> detect.py end to end. It needs duckdb, so it runs under the study venv.
r=subprocess.run([str(S/".venv/bin/python"),"analysis/check_engine_join.py"],cwd=S,capture_output=True,text=True)
for ln in r.stdout.splitlines():
    if ln.strip().startswith(("ok","FAIL")): print("  "+ln.strip())
chk(r.returncode==0 and "ENGINE JOIN PASS" in r.stdout,
    "detection code reads the engine's actual output (check_engine_join.py, engine DDL)",
    "" if r.returncode==0 else (r.stderr or r.stdout)[-300:])

print("\n"+("MODULE 4 COMPLETE" if not fails else f"INCOMPLETE ({len(fails)}): {fails}"))
