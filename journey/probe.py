"""Replay the original commands and the adapter on the same disposable fixture.

Synthetic reader records are confined to the test fixture. Real field projects
must have an independent agent history and never use fixture_review.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from cli import ROOT, FLOW, PIN, show, require, diagnose

sys.path.insert(0,str(ROOT/"tests"))
from test_joint import fixture_review


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def digest(root):
    return {p.relative_to(root).as_posix():sha(p) for p in root.rglob("*") if p.is_file()}


def invoke(root,args,success=True):
    p = subprocess.run([sys.executable,"-B","-X","utf8",*args],cwd=root,capture_output=True,
                       timeout=100,encoding="utf8")
    require((p.returncode==0)==success, str(args)+p.stderr[-240:])
    return p.stdout


def flow(root,*args):
    return json.loads(invoke(root,[".ops/flow.py",*args]))


@contextmanager
def isolated():
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)/"port"
        invoke(ROOT,["scripts/example.py",str(root)])
        yield root


def inspect_card(result,baseline,plan,key):
    require(result["delivery"]==baseline["delivery"],"Eligibility changed")
    if baseline["delivery"]=="blocked":
        stage=next(k for k in ("installation","bootstrap","review","verification") if baseline[k]=="blocked")
        require(result["stage"]==stage and result["reason"]==baseline["reason"] and
                bool(result["recovery"]),"Different refusal reason")
        return
    for k in ("snapshot","scope","verification","human","bootstrap","review","installation"):
        require(result[k]==baseline[k],"Node differs from source "+k)
    node=dict(result["node"])
    if "lookup" in node:node["UNKNOWN"]=node["lookup"]["unknown"]
    source=next(x for x in plan["objects"] if x["id"]==key)
    require(node["id"]==key and node["guarantee"]==source["criteria"] and
            source["limit"] in node["UNKNOWN"] and result["check"]==FLOW+"check" and
            "루트" in result["check_cwd"],"Loss of command or meaning")
    require(node["checks"]=={k:plan["checks"][k] for k in source["tests"]},"Checks missing")
    require(set(node["rules"])=={"MUST","MAY","MUST NOT"} and all(node["rules"].values()),"Bad modality")
    require(all(node[k] for k in ("inputs","outputs","exceptions","impact","UNKNOWN","evidence","recovery","effects")),
            "Incomplete node")


def pair(root,key="TEST"):
    before=digest(root)
    p=subprocess.run([sys.executable,"-B","-X","utf8",".ops/flow.py","ready"],cwd=root,
                     capture_output=True,encoding="utf8",timeout=100)
    reference=json.loads(p.stdout)
    result=show(root,key)
    require((p.returncode==0)==(reference["delivery"]=="eligible_local"),"Reference mismatch")
    plan=json.loads((root/"Work/project.json").read_bytes())
    inspect_card(result,reference,plan,key)
    require(before==digest(root),"Read changed files")
    return result


def exercise():
    accepted=[]
    refused={}
    with isolated() as r:
        def job(*a):
            val=flow(r,*a)
            accepted.append(" ".join(a[:1]))
            return val
        def deny(label,stage):
            result=pair(r)
            require(result["delivery"]=="blocked" and result["stage"]==stage,label)
            refused[label]=stage
        job("inventory")
        job("outline")
        job("draft")
        deny("no access","bootstrap")
        job("bootstrap","exercise")
        deny("no review","review")
        fixture_review(r)
        job("seal",job("plan")["digest"])
        init=job("run")
        job("status")
        job("check")
        job("proof")
        head=job("head")["hash"]
        job("ready")
        for cmd in ("ask","view"):
            require("PORT_OK" in invoke(r,[".ops/flow.py",cmd,"TEST"]),cmd)
            accepted.append(cmd)
        invoke(r,[".delivery/delivery.py","package","Test.zip"])
        accepted.append("package")
        ref=pair(r)
        require(ref["snapshot"]==init["snapshot"] and ref["installation"]==PIN,"Wrong edition")
        # A valid but old input must never inherit the previous success.
        first=(r/"Build/port.py").read_bytes()
        for path,stage in [("AGENTS.md","installation"),(".ops/node-map.css","installation"),
                           ("Work/access.json","bootstrap"),("Build/port.py","review"),
                           ("Wiki/results.json","review")]:
            p=r/path
            orig=p.read_bytes()
            try:
                if path=="Wiki/results.json":
                    p.unlink()
                elif path=="Work/access.json":
                    p.write_bytes(orig.replace(b"local",b"visitor"))
                else:
                    p.write_bytes(orig+b"\n")
                deny(path,stage)
            finally:
                p.write_bytes(orig)
        require((r/"Build/port.py").read_bytes()==first,"restore")
        missing=show(r,"NOT-A-NODE")
        require(missing["delivery"]=="blocked" and missing["stage"]=="lookup" and
                missing["project_delivery"]=="eligible_local" and "TEST" in missing["available"],"Bad ID diagnosis")
        saved=sha(r/"Wiki/objects.html")
        (r/"Wiki/objects.html").unlink()
        deny("missing projection","verification")
        suggestion=diagnose(r,"TEST")
        require(suggestion["next"]["command"]==FLOW+"repair "+head,"Missing valid repair")
        job("repair",head)
        receipt=r/"Work/projection.json"
        original_receipt=receipt.read_bytes()
        receipt.write_bytes(b"broken")
        require(diagnose(r,"TEST")["next"]["command"]==FLOW+"repair "+head,"Cannot restore damaged receipt")
        job("repair",head)
        require(receipt.read_bytes()==original_receipt,"Different receipt after repair")
        require(sha(r/"Wiki/objects.html")==saved and pair(r)["snapshot"]==ref["snapshot"],"Repair lost state")
        invoke(r,[".delivery/delivery.py","check","Test.zip"])
        accepted.append("archive check")
        # Interrupt after the start event, with no forged finish event.
        script="""import os,sys
sys.path.insert(0,'.ops')
import flow
def stop(*a,**k):os._exit(71)
flow.subprocess.run=stop
flow.execute(flow.Path.cwd())
"""
        crashed=subprocess.run([sys.executable,"-B","-c",script],cwd=r,timeout=50)
        require(crashed.returncode==71,"Interruption not observed")
        deny("interrupted","verification")
        from records import exclusive
        with exclusive(r,"execution"):
            require(diagnose(r,"TEST")["next"]["action"]=="wait","Recovery recommended during execution")
        last=job("head")["hash"]
        require(diagnose(r,"TEST")["next"]["command"]==FLOW+"recover "+last,"Missing recovery")
        job("recover",last)
        require(job("run")["snapshot"]==ref["snapshot"],"Retry changed target")
        require(pair(r)["snapshot"]==ref["snapshot"],"Retry did not restore the result")
        # Other project history must not authorize this installation.
        with isolated() as other:
            flow(other,"bootstrap","exercise")
            fixture_review(other)
            flow(other,"seal",flow(other,"plan")["digest"])
            flow(other,"run")
            records=r/"Work/runs.jsonl"
            original=records.read_bytes()
            try:
                records.write_bytes((other/"Work/runs.jsonl").read_bytes())
                deny("other snapshot","verification")
            finally:
                records.write_bytes(original)
        from panel_checks import panel_tests
        panel=panel_tests(r)
        return dict(accepted=accepted,refused=refused,recovered=True,panel=panel,fixture="synthetic, isolated")


if __name__=="__main__":
    print(json.dumps(exercise(),indent=2))
