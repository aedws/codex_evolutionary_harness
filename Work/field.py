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
print("EXAMPLE_OK")
