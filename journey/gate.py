"""Fail closed unless both old and new behavior and the prior goal survive."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
from regression import coverage
from metrics import compare
from retest import compare_again,requalify

from cli import ROOT, HERE, VERSION, FLOW, require
import agent
import wiki_lean
from probe import exercise, pair, sha, digest
from regression import BASE, SEED, protected
from actions import check22, check23, check24, check25, validate_routes, compare_impact, shared_check

ALLOW = "inventory outline draft bootstrap plan seal run status check proof head ready ask view package repair".split()+["archive check","recover"]
DENY = {"no access":"bootstrap","no review":"review","AGENTS.md":"installation",
        ".ops/node-map.css":"installation","Work/access.json":"bootstrap","Build/port.py":"review",
        "Wiki/results.json":"review","missing projection":"verification","interrupted":"verification","other snapshot":"verification"}


def decide(accepted,refused,restored,old,new,complete):
    require(set(refused)==set(DENY) and refused==DENY,"Missing violation or wrong cause")
    require(set(ALLOW).issubset(accepted) and restored is True,"Lost action or recovery")
    require(complete is True and type(old)==type(new)==int and 0<new<old,"No demonstrated cost reduction")


def counterexamples():
    bad=[([],DENY,True,2,1,True),(ALLOW,{},True,2,1,True),(ALLOW,DENY,False,2,1,True),
         (ALLOW,DENY,True,1,1,True),(ALLOW,DENY,True,2,1,False),(ALLOW,DENY,True,0,0,True)]
    bad.extend(([x for x in ALLOW if x!=k],DENY,True,2,1,True) for k in ALLOW)
    bad.extend((ALLOW,{k:v for k,v in DENY.items() if k!=key},True,2,1,True) for key in DENY)
    for args in bad:
        try:decide(*args)
        except ValueError:continue
        raise ValueError("Guard accepted a false promotion")
    return len(bad)


def proof(result,old,new):
    good=[int(k in result["accepted"]) for k in ALLOW]
    bad=[int(result["refused"].get(k)!=v) for k,v in DENY.items()]
    # A finite model of the replayed decisions. User approval has no automatic transition.
    # In this finite interface repair and interrupted-run recovery require
    # different event kinds. A live writer precludes both suggestions.
    program=f"""def canRepair (busy finished damaged : Bool) := !busy && finished && damaged
def canRecover (busy finished : Bool) := !busy && !finished
def wasAllowed : List Nat := {good}
def escaped : List Nat := {bad}
def canDeliver (installed setup reviewed checks : Bool) := installed && setup && reviewed && checks
def upgrade (cost deps work model replay : Bool) := cost && deps && work && model && replay
def knownTransition (history reviewed matchesRun : Bool) := history && reviewed && matchesRun
theorem NoContradictions : (∀ busy fin dmg : Bool, ¬ (canRepair busy fin dmg = true ∧ canRecover busy fin = true)) ∧
    (∀ i s r v : Bool, canDeliver i s r v = true ↔
    i = true ∧ s = true ∧ r = true ∧ v = true) := by decide
def fullGate (_selected full : Bool) := full
theorem MatchesEvidence : escaped = List.replicate {len(DENY)} 0 ∧
    (∀ selected : Bool, fullGate selected false = false) ∧
    (∀ a b c d e : Bool, upgrade a b c d e = true ↔
        a = true ∧ b = true ∧ c = true ∧ d = true ∧ e = true) := by decide
def canAdopt (known reviewed : Bool) := known && reviewed
theorem PremisesFirst : 0 < {new} ∧ {new} < {old} ∧
    (∀ reviewed : Bool, canAdopt false reviewed = false) ∧
    (∀ h r m : Bool, knownTransition h r m = true → h = true ∧ r = true ∧ m = true) := by decide
theorem AllCovered : wasAllowed = List.replicate {len(ALLOW)} 1 ∧
    {str(result['recovered']).lower()} = true := by decide
"""+"".join("#print axioms "+name+"\n" for name in wiki_lean.THEOREMS)
    return program,wiki_lean.prove(program)


def approved(job,rel=None):
    jobs,_=agent.jobs(ROOT)
    record=jobs[job]
    require(record["state"]=="reviewed","Pending review "+job)
    files=record["returned"]["evidence"]
    require(files and (not rel or rel in files),"Review does not cover "+job)
    for key,pin in files.items():
        require(sha(ROOT/key)==pin,"Changed after review "+key)
    return record


def measure21(field,root):
    before=hashlib.sha256(json.dumps(digest(root),sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    v=pair(root)
    require(field["project"]==v["project"]=="PORT" and v["snapshot"]==field["snapshot"],"Different goal")
    require(field["old_steps"]==[FLOW+"ready","Get-Content .ops/README.md -Encoding UTF8"],"Inflated baseline")
    require(field["new_steps"]==["py -3.12 -B journey/cli.py show TEST --project ../research/Seed20-Example"],"Different candidate")
    guide=(root/".ops/README.md").read_text("utf8")
    a=field["answer"]
    require("프로젝트 루트" in guide and "python -B .ops/flow.py" in guide and "check" in guide,"Missing control")
    require(a["check"]==v["check"] and a["delivery"]==v["delivery"] and a["scope"]==v["scope"] and
            a["human"]==v["human"]=="pending" and a["evidence"] in v["node"]["evidence"] and
            field["comparison"]["answers_matched"]==field["comparison"]["answers_required"]==2,"Lost information")
    require(field["before"]==field["after"]==before,"Stale field data")
    observed=field["candidate"]
    baseline=field["baseline"]["ready"]
    require(observed["exit"]==baseline["exit"]==0 and observed["source_sha256"]==sha(HERE/"cli.py")
            and observed["result"]==v,"Field candidate differs")
    require(baseline["result"]=={k:v[k] for k in ("installation","bootstrap","review","verification",
            "delivery","human","scope","snapshot")},"Field baseline differs")
    require(a["reason"]==[v[k] for k in ("bootstrap","review","verification")] and a["test"]=="TEST"
            and a["source"]==v["node"]["checks"]["TEST"]["file"] and a["marker"]==v["node"]["checks"]["TEST"]["marker"]
            and a["state"]==v["results"]["TEST"] and a["proof"]==FLOW+"proof","Different answer")
    return len(field["old_steps"]),len(field["new_steps"]),v["snapshot"]


def measure(field,root):
    if VERSION=="2.1":return measure21(field,root)
    before=hashlib.sha256(json.dumps(digest(root),sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    observed=field["candidate"]
    require(observed["source_sha256"]==sha(HERE/"cli.py") and observed["exit"]==0,"Unreviewed code")
    costs=compare_again(field,root)
    require(field["before"]==field["after"]==before and before==hashlib.sha256(json.dumps(digest(root),
            sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest(),"Changed project")
    return len(field["old_steps"]),len(field["new_steps"]),field["snapshot"],costs


def verify(version,project):
    start=time.perf_counter()
    require(version==VERSION,"Use the reviewed commit for this version")
    code=version.replace(".","")
    folder=HERE/"evidence"/version
    pre=HERE/"reports"/(code+"-pre.html")
    suite=json.loads((folder/"base.json").read_bytes())
    require(suite["version"]==version and suite["pre"]==sha(pre) and suite["baseline"]==BASE and
            suite["seed"]==SEED and suite["tree"]==protected() and coverage(suite["suite"]),
            "No matching full regression")
    suffix="C" if version in ("2.2","2.4","2.5","2.6") else "B"
    fieldfile=HERE/"field"/(code+suffix.lower()+".json")
    field=json.loads(fieldfile.read_bytes())
    writer=approved("FIELD-"+code.upper()+suffix,fieldfile.relative_to(ROOT).as_posix())
    explorer=approved("RISK-26","journey/field/interaction.json")
    ui=approved("UI-26R","journey/field/26r-browser.json")
    reader=approved("CROSS-"+code.upper(),"journey/cli.py")
    require({"journey/advance.py","journey/retest.py","journey/field/26r-browser.json","journey/multi.py","journey/risk.py","journey/transitions.py","journey/metrics.py","journey/regression.py","journey/bench.py","journey/field/interaction.json","journey/cli.py","journey/actions.py","journey/gate.py","journey/probe.py","journey/desk.py","journey/panel.html","journey/panel_checks.py",fieldfile.relative_to(ROOT).as_posix()} <= set(reader["returned"]["evidence"]),"Review scope incomplete")
    require(writer["order"]["worker"]!=reader["order"]["worker"] and reader["order"]["mode"]=="query",
            "Independent reviewer required")
    require(field["version"]==version,"Stale field trial")
    old,new,snapshot,(costs,guide)=measure(field,project)
    require(explorer["order"]["worker"]!=reader["order"]["worker"],"Self review")
    risks=requalify(costs)
    at=time.perf_counter()
    transitions=validate_routes()
    impact=compare_impact()
    result=exercise()
    decide(result["accepted"],result["refused"],result["recovered"],old,new,True)
    rejects=counterexamples()
    program,transcript=proof(result,old,new)
    record=dict(version=version,base=BASE,edition="2.0",previous="2.6",risks=risks,guide=guide,ui=ui["revision"],exploration=explorer["revision"],impact=impact,discovery=shared_check(),transitions=transitions,field=sha(fieldfile),
        snapshot=snapshot,pre=sha(pre),base_run=sha(folder/"base.json"),worker=writer["revision"],
        independent=reader["revision"],scenario=result,counterexamples=rejects,old=old,new=new,
        proxy="user commands and required document opens",human="unmeasured",adopted=False,
        lean=hashlib.sha256(program.encode()).hexdigest(),transcript=transcript,
        implementation={p.name:sha(p) for p in [*HERE.glob("*.py"),HERE/"panel.html"]})
    for name,data in [("Compatibility.lean",program.encode()),("verified.json",(json.dumps(record,
                       ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode())]:
        path=folder/name
        if path.exists():require(path.read_bytes()==data,"Preserve the previous run in a separate folder")
        else:
            with path.open("xb") as f:f.write(data)
    print("elapsed seconds: field and risks",round(at-start,3),"existing checks and proof",round(time.perf_counter()-at,3))
    print("VERIFIED",version,snapshot,"old",old,"new",new,"mutants",rejects)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("version")
    p.add_argument("--project",type=Path,default=ROOT.parent/"research/Seed20-Example")
    opts=p.parse_args()
    try:verify(opts.version,opts.project.absolute())
    except (OSError,KeyError,ValueError,RuntimeError,TypeError) as err:sys.exit("BLOCKED · "+str(err))
