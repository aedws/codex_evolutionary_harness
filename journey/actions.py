"""Bidirectional tests for the public node commands. Compare with the real CLI."""
import json
import subprocess
import tempfile
from pathlib import Path
import sys
from cli import require, ROOT, FLOW, transition, diagnose, show
from probe import digest, flow, pair, sha
from regression import git


def previous(root,ref,*args):
    with tempfile.TemporaryDirectory() as t:
        base=Path(t)
        for name in ("journey/cli.py","ops/identity.py","ops/records.py"):
            target=base/name
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(git("show",ref+":"+name))
        return json.loads(subprocess.check_output([sys.executable,"-B","-X","utf8",str(base/"journey/cli.py"),
                          *args,"--project",str(root)],timeout=100))


def consistency(root):
    initial=digest(root)
    current=pair(root)
    control=previous(root,"de9426943452635ed03657eb76a565c759336f3e","show","TEST")
    for k,v in control.items():
        if k!="version":require(v==current[k],"2.1 lost "+k)
    info=diagnose(root,"TEST")
    head=flow(root,"head")
    require(info["run_head"]==head and info["next"]["action"]=="check" and
            info["next"]["command"]==FLOW+"check","Invalid recovery advice for a healthy project")
    require(initial==digest(root),"Read affected project")
    return current,control,head,info


def check22(field,root):
    current,control,head,info=consistency(root)
    expected={k:current[k] for k in ("installation","bootstrap","review","verification","delivery","human","scope","snapshot")}
    require(field["base"]==[expected,head] and field["previous"]==[control,head],"Wrong baseline or previous release")
    target=" TEST --project ../research/Seed20-Example"
    prior="py -3.12 -B ../research/Field-arcade/de9426943452/journey/cli.py show"
    require(field["base_steps"]==[FLOW+"ready",FLOW+"head"],"Wrong baseline commands")
    require(field["old_steps"]==[prior+target,FLOW+"head"],"Wrong control trace")
    require(field["new_steps"]==["py -3.12 -B journey/cli.py diagnose"+target],"Wrong candidate")
    return info


def validate_routes():
    head={"kind":"finished","hash":"a"*64}
    started=dict(head,kind="started")
    ok=dict(delivery="eligible_local")
    def blocked(stage,message=""):return dict(stage=stage,reason=message,delivery="blocked")
    verification=blocked("verification","Object projection differs")
    cases=[(ok,head,False,"check"),(verification,head,False,"repair"),
           (verification,started,True,"wait"),(verification,started,False,"recover"),
           (blocked("review"),head,False,"review"),(blocked("bootstrap"),started,False,"inspect"),
           (blocked("installation"),head,False,"inspect"),(blocked("lookup"),head,False,"select"),
           (blocked("verification","Verification failed"),head,False,"run"),
           (blocked("verification","Verification stale"),head,False,"run"),
           (blocked("verification","Projection receipt differs"),head,False,"repair")]
    for state,record,locked,expected in cases:
        advice=transition(state,record,locked)
        require(advice["action"]==expected and not advice["changes"],"Excessive or missing block")
        for action in ("repair","recover"):
            require((action in advice["denied"])==(action!=expected),"Ambiguous permission")
            if expected==action:require(advice["command"]==FLOW+action+" "+record["hash"],"Wrong revision")
    # Reverse reachability from completed or deliberately stopped states.
    edges={"check":[],"repair":["check"],"recover":["run"],"run":["check"],"select":["check"],
           "wait":["check","recover"],"review":["run"],"inspect":["review"]}
    seen={"check"}
    for _ in edges:seen.update(k for k,v in edges.items() if set(v)&seen)
    require(set(edges)==seen=={x[3] for x in cases},"Unreachable recovery")
    return len(cases)


def compare_impact():
    """A selected subset can agree with or miss a full run. Only the latter decides."""
    from copy import deepcopy
    from cli import influence
    runtime="confirmed_by_runtime"
    plan=dict(objects=[dict(id=n,type="Module",tests=["T"+n]) for n in "ABC"]+
                      [dict(id="T"+n,type="Test",tests=["T"+n]) for n in "ABC"],
              checks={k:dict(file=k+".py") for k in ("TA","TB","TC")},
              relations=[["A","feeds","B",runtime],["B","depends_on","C",runtime]]+
                        [[n,"feeds","T"+n,runtime] for n in "ABC"])
    def view(p):return influence(p,"A")
    selected=view(plan)
    require(set(selected["checks"])=={"TA","TB"} and selected["indirect"]==["C","TB","TC"],"Not selective")
    cycle=deepcopy(plan)
    cycle["relations"].append(["B","affects","A",runtime])
    require(set(view(cycle)["checks"])=={"TA","TB"},"Cycle")
    unknown=[]
    for changed in ["endpoint","provenance","direction","checks","mapping","disconnected","loop","lost_test","null"]:
        p=deepcopy(plan)
        if changed=="endpoint":p["relations"][0][2]="?"
        if changed=="provenance":p["relations"][0][3]="inferred_by_static_analysis"
        if changed=="direction":p["relations"][0][1]="?"
        if changed=="checks":p["objects"][0]["tests"]=[]
        if changed=="mapping":p["objects"][0]["tests"]=["TA","MISSING"]
        if changed=="disconnected":p["relations"].pop()
        if changed=="loop":p["relations"].append(["A","feeds","A",runtime])
        if changed=="lost_test":
            p["relations"].pop()
            p["objects"].pop()
        if changed=="null":p["objects"][0]["tests"]=None
        impact=view(p)
        require(impact["fallback"] and set(impact["checks"])==set(plan["checks"]),changed)
        unknown.append(changed)
    rows=[]
    with tempfile.TemporaryDirectory() as t:
        folder=Path(t)
        for key,spec in plan["checks"].items():
            (folder/spec["file"]).write_text("from pathlib import Path\nraise SystemExit(int(Path('fault').read_text()=='"+key+"'))\n","utf8")
        def run(keys):
            return {k:subprocess.run([sys.executable,"-B",plan["checks"][k]["file"]],cwd=folder,timeout=10).returncode
                    for k in keys}
        for fault in ["none","TA","TB","TC"]:
            (folder/"fault").write_text(fault,"utf8")
            subset=run(selected["checks"])
            full=run(selected["full"])
            require(all(subset[k]==full[k] for k in subset) and {k for k,c in full.items() if c}==
                    ({fault} if fault!="none" else set()),"Observation mismatch")
            rows.append(dict(fault=fault,selected=subset,full=full,disagree=any(subset.values())!=any(full.values()),
                             eligible=not any(full.values())))
    require([row["fault"] for row in rows if row["disagree"]]==["TC"] and
            [row["fault"] for row in rows if row["eligible"]]==["none"],"Release weakened")
    return dict(cases=rows,differences=1,expanded=unknown,disposition="full_required")


def check23(field,root):
    from cli import impact
    ref="8c4d3d2224ed2546b8be2b952f56cf37ac16aa58"
    current,control,head,info=consistency(root)
    baseline={k:current[k] for k in ("installation","bootstrap","review","verification","delivery","human","scope","snapshot")}
    plan=root/"Work/project.json"
    previous_card=previous(root,ref,"show","MOD")
    prior_diagnosis=previous(root,ref,"diagnose","TEST")
    require(all(info[k]==v for k,v in prior_diagnosis.items() if k!="version"),"2.2 regression")
    require(field["base"]==[baseline,sha(plan)] and field["previous"]==[previous_card,sha(plan)],"Different task")
    read="Get-Content Work/project.json -Encoding UTF8"
    target=" MOD --project ../research/Seed20-Example"
    require(field["base_steps"]==[FLOW+"ready",read] and field["old_steps"]==[
            "py -3.12 -B ../research/Field-arcade/"+ref[:12]+"/journey/cli.py show"+target,read]
            and field["new_steps"]==["py -3.12 -B journey/cli.py impact"+target],"Wrong commands")
    obs=impact(root,"MOD")
    links=obs["impact"]
    require(links["direct"]==["TASK","TEST"] and links["indirect"]==["DEC","REL","REQ"] and
            links["checks"]=={"TEST":"Tools/check.py"} and links["paths"]==json.loads(plan.read_bytes())["relations"]
            and links["fallback"] and not links["verified_by_preview"] and links["release"]=="full_required",
            "Bad impact graph")
    return obs
