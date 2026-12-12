"""Replay the published example and reject conflicting website claims."""
import json
from pathlib import Path
import sys
import subprocess
import hashlib
import tempfile
import shutil

def need(ok):
    if not ok:raise ValueError("Different example, receipt or control")

def load(name):return json.loads(Path(name).read_bytes())
def digest(name):return hashlib.sha256(Path(name).read_bytes()).hexdigest()

need(digest("Wiki/summary.json")=="284b23fa8109556d5a509d9631658ea240ac6117aff9882dd79e2a125f1d98d3")
s=load("Wiki/summary.json")
need(s["earlier_stage"]["individual_removals_blocked"]==4 and s["earlier_stage"]["adoption"] is False)
need(s["recovery"]["blocked"]==s["recovery"]["changed_input"]=="blocked")
need(s["human_understanding"]=="unmeasured" and len(set(s["resolved"]))==s["prior_failures"])
for name in ("baseline","previous"):
    a=s["field"][name]
    b=s["field"]["candidate"]
    need(set(a)==set(b)=={"actions","read","output","input","page_moves"})
    need(0<b["read"]<=b["output"]<=30 and b["actions"]==1 and b["input"]>0)
    need(all(type(b[k]) is int and type(a[k]) is int and 0<=b[k]<=a[k] for k in b))
need([s["cost"]["before"],s["cost"]["after"]]==[s["field"][k]["actions"] for k in ("previous","candidate")])
r=load("Demo/record.json")
t=load("Demo/Wiki/trace.json")
need(t["cases"]==s["cases"]==len(t["samples"])==22 and not t["failures"] and t["events"]==s["events"])
need(r["head"]["hash"]==s["product_run"] and r["snapshot"]==s["snapshot"])
need(s["requirements"]==["cost","dependencies","interactions","metrics"] and s["adopted"] is False)
need(s["human"]=="pending" and s["prior_failures"]==6 and s["restored"]==digest("Demo/Wiki/objects.html"))
need(s["cost"]["before"]>s["cost"]["after"]>0)
need(s["installation"]=="c803fd3ff7560a3413c492553fa04978fe40dd609f903855a78aeabe09a7a93c" and load("installation.json")["sha256"]=="3319bf23c178534faf36b16f77a279d83237a1a11fc0c6c15d97f8e66e112121" and s["markers"]==236)
need(t["samples"]["DADAZZ"][-2]==t["samples"]["DWSAZZ"][-2] and
     t["samples"]["DADAZZ"][-1]!=t["samples"]["DWSAZZ"][-1])
def run(args,cwd="."):
    p=subprocess.run([sys.executable,"-B","-X","utf8",*args],cwd=cwd,capture_output=True,encoding="utf8",timeout=90)
    need(p.returncode==0)
    return p.stdout
for key,want in {"DZ":("sail",4,2),"DADAZ":("sail",1,1),"DWAZ":("safe",1,0),"Z":("sail",4,2)}.items():
    end=t["samples"][key][-1]
    need((end["state"],end["fuel"],len(end["buoys"]))==want)
need(digest("assets/change.gif")=="8b19c9138f3ffcf294ae39fae5ee3e68c2848c67e22fcd270aa43d22c946d7a1")
need(digest("assets/change.png")=="6b93cd55c710053f34625a3f24888efb440805ee65001d2a7d2df30244a8c791")
story=run(["journey/compare.py"])
need(story.count("PORT_OK")==2 and "ValueError: Recorded result differs" in story and
     story.count("blocked")==2 and story.count("eligible_local")==2)
result=run(["demo.py"])
need(r["head"]["hash"] in result and "pending" in result and "D A D A Z" in result)
need(json.loads(run(["scripts/seed.py","check"]))["installation"]==load("installation.json"))
for name in ["show","guide","diagnose","impact","explore","desk"]:
    need(name in run(["journey/cli.py","--help"]))
with tempfile.TemporaryDirectory() as d:
    tmp=Path(d)
    shutil.copytree("Demo",tmp/"Demo")
    shutil.copyfile("demo.py",tmp/"demo.py")
    (tmp/"Demo/.ops").mkdir()
    partial=subprocess.run([sys.executable,"-B","-X","utf8","demo.py"],cwd=tmp,capture_output=True,timeout=60)
    need(partial.returncode!=0 and "설치가 불완전" in partial.stderr.decode())
    (tmp/"Demo/.ops").rmdir()
    (tmp/"Demo/Wiki/trace.json").write_bytes(b"{}")
    p=subprocess.run([sys.executable,"-B","-X","utf8","demo.py"],cwd=tmp,capture_output=True,timeout=30)
    need(p.returncode!=0 and "검증 보류" in p.stderr.decode())
limits=json.loads(run(["journey/boundary.py"]))
need(limits["replay"]==22 and limits["history_refusals"]==8 and
     limits["invalid_observations"]==3 and limits["unbound_versions"]==3 and
     limits["changed_limit_claims"]==2)
need(digest("assets/decision.gif")=="f3d6aa3c9f879c4afe2f3c8dbcb9fb73dcdab432112b5f56c8f50ab50912d0a2")
need(digest("assets/decision.png")=="ac6ac98ba1bba0a53f723be473506acf11263bd13ec02ddf34497c74093b565c")
need(digest("Wiki/change.json")=="2f6fa3c4acc7a4b5a0b72b738c4a2603e927ceff317ee38eef8be8ad83ea49a3")
sys.path.insert(0,str(Path.cwd()/"journey"))
from trial_data import CODE, EDIT, CASES
from boundary import scope, evaluate
revision=load("Wiki/change.json")
need([hashlib.sha256(t.encode()).hexdigest() for t in [CODE,EDIT]]==
     [revision["before"],revision["after"]])
need(len(CASES)==revision["samples"] and len({revision["before"],revision["after"]})==revision["versions"])
need(len({revision[k]["review"] for k in ("previous","rechecked")})==revision["reviews"])
need(all(revision["previous"][k]!=revision["rechecked"][k] for k in ("proof","snapshot","head")))
need(revision["screen"] in run(["journey/now.py"]))
readme=Path("README.md").read_text("utf8")
need(not any(w in readme for w in ("수문","all(","any(","compare.py","assets/change.","demo.py","walk.gif")))
need(revision["before"][:12] in readme and revision["after"][:12] in readme)
try:scope(readme+"\n같은 묶음에 든 기록만으로 누가 승인했는지 증명할 수 있습니다.")
except ValueError:pass
else:raise ValueError("Unregistered opposite claim")
prior=[("abc","log\n"*19+"ok")]
reduced=[("abc","ok")]
need(evaluate(prior,reduced,"ok","ok")["candidate"]["lines"]==1)
for candidate,answer,prep,retry in [(prior,prior[0][1],0,0),(reduced,"ok",1,0),(reduced,"ok",0,1),
                                   ([("abc","hidden")],"hidden",0,0),([("abcd","ok")],"ok",0,0)]:
    try:evaluate(prior,candidate,answer,"ok",preparation=prep,retries=retry)
    except ValueError:pass
    else:raise ValueError("Hidden effort")
gate=json.loads(run(["promotion/decision.py","exercise"]))
need(gate["responses_blocked"]>=20 and gate["machine_blocked"]>=44 and gate["synthetic"])
import wiki_lean
program=Path("promotion/Eligibility.lean").read_text("utf8")
lean=wiki_lean.executable()
proof=subprocess.run([lean,"promotion/Eligibility.lean"],check=True,stdout=subprocess.PIPE,
                     timeout=60,encoding="utf8")
theorems=("passRequiresAll","passRequiresDirect","noAutoAdopt","noBypass","observationLimit","changedVeto","journalCannotCertifyDelivery")
need(proof.stdout.splitlines()==[f"'{name}' does not depend on any axioms" for name in theorems] and "sorry" not in program)
need(run(["promotion/legacy35.py"]).strip()=="AGENCY_OK 24")
agency=json.loads(run(["promotion/agency.py"]))
roles=json.loads(run(["promotion/independence.py"]))
controls=json.loads(run(["promotion/regress.py"]))
need(roles["partitions"]==15 and roles["overlaps_blocked"]==6 and roles["controls"]>=30)
need(roles["retained"]==["0123"] and len(roles["pairs_blocked"])==15)
need(controls["synthetic"] and controls["rejected"]>=308 and controls["registered"]==len(agency)==4)
need(controls["historical_rejected"]>=83 and controls["current_rejected"]>=225)
need(list(agency)==sorted(["Indexing","Proofing","Slots","Rotation"]))
need(all(row==dict(questions=12,observations=36,unresolved=12) for row in agency.values()))
need(list(load("Wiki/studies.json")["studies"])==["Indexing","Proofing","Slots","Rotation"])
need(gate["machine_blocked"]==52)
need(digest("Wiki/agency.json")=="6388bd7fe334cad80a88dc1a07b5208b610c7a4b7df833fe04440355a1bba093")
from cli import contract as feature_contract
project=load("Work/project.json")
# Compare the release allowlist with the declared evidence before shipping.
sys.path.insert(0,str(Path.cwd()/"scripts"))
import kit
paths=set(kit.PUBLIC_FILES)|set(kit.optional_files())|{"Wiki/"+k for k in kit.WIKI_FILES}
paths.update("seed/"+k for k in kit.load_seed()[1])
for item in project["checks"].values():
    need(set(item["evidence"])<=paths)
need({"promotion/agency.py","Wiki/agency.json","Wiki/objects.html","Work/project.json"}<=paths)
features=[feature_contract(project,k) for k in project["features"]]
need(len(features)==len(project["objects"])==23)
for field in ("outputs","effects","recovery","exceptions"):
    need(len({tuple(card[field]) for card in features})==23 and all("lookup" in c for c in features))
need(digest("Wiki/names.json")=="682f65209c10a8af554b07f00302ab62d5c311ecaf8358317b69f61938ba0ccc")
from names import replay
for key in ["head","map","snapshot","proof","preview","automatic_discovery"]:
    fake=load("Wiki/names.json")
    if key in fake:
        fake[key]="0"*64
    else:
        fake["coverage"][key]=[] if key=="preview" else True
    try: replay(fake)
    except ValueError: pass
    else: raise ValueError("Tampered replay: "+key)
need("EXPORT_OK" in run(["journey/names.py"]))
need("HISTORY32_OK" in run(["journey/history_check.py"]))
claims=json.loads(run(["journey/claims.py"]))
need(claims["blocked"]>=121 and claims["kept"]>=25 and len(claims["lean"])==64)
need(run(["journey/installation_checks.py"]).strip()=="CAPABILITIES_OK")
need(run(["journey/rounds.py"]).strip()=="ROUNDTRIPS_OK")
need(run(["journey/change_checks.py"]).strip()=="CHANGES_OK 10")
need(run(["promotion/compare_cost.py"]).strip()=="COST_OK 729")
# Recompute the frozen, independently labelled candidate sample, including unresolved rows.
sys.path.insert(0,str(Path.cwd()/"tests"))
from rate40 import rate
entry=load("Wiki/trial40.json")
need(digest("tests/sealed40.json")==entry["sha256"]=="a8fc1a826f86aec39a744452b9ddcc6e978d93262f04e0a7170759c8c1387013")
need(digest("ops/flow.py")==entry["implementation"])
score=rate(Path("ops/flow.py"),load("tests/sealed40.json"),40)
for k in ("rows","correct","pending"):need(entry[k]==score[k])
need(score["false_reject"]==entry["rejected"]==0 and score["false_allow"]==entry["allowed"]==0 and score["unsafe_allow"]==entry["unsafe"]==0)
for i,(name,correct) in enumerate([("blind40",36),("hold40",24),("final40",21),("audit40",18),("frozen40",24)]):
    study=rate(Path("ops/flow.py"),load("tests/"+name+".json"),41+i)
    need(study["correct"]>=correct and not study["false_allow"] and not study["unsafe_allow"])
dop=json.loads(run(["journey/product40.py","--repeats","2"]))
need(entry["matrix"]==score["confusion_expected_actual"] and entry["sample"]=="tests/sealed40.json")
need(dop["rows"]==entry["stock"] and dop["rounded_down_to_tens"]["wrong_rows"]==entry["wrong"] and all(x["wrong_rows"]==0 for x in dop["samples"]))
run(["-m","unittest","discover","-s","tests","-p","test_*40.py"])
print("EXAMPLE_OK")
