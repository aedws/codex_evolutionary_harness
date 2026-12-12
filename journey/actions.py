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
