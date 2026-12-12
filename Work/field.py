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
need(s["installation"]==load("installation.json")["sha256"] and s["markers"]==236)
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
need(digest("assets/decision.gif")=="944f4d8cab53d8a1ef37d0793963eb3c71041a3319339cb29f50dd7c217b6430")
need(digest("assets/decision.png")=="95cc054eb4590115a6305d8b8b9cb2710ea4e9d7c84389b5765ff7d1bb5b3fe0")
need(digest("Wiki/change.json")=="a8a8a4b1d659cf10c56b4e3417d5ec42eb5b7e47a3272312243ec2f8d1e89298")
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
need(proof.stdout.count("does not depend on any axioms")==4 and "sorry" not in program)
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
need(claims["blocked"]>=25 and claims["kept"]>=9 and len(claims["lean"])==64)
print("EXAMPLE_OK")
