"""Recompute four disjoint gates. A partial comparison cannot certify promotion."""
import ast
from copy import deepcopy
import json
import hashlib
import os
from pathlib import Path
import re
from statistics import median
import subprocess
import sys
import tempfile
from cli import HERE,require,influence,guarded_influence
from metrics import history,improved,FLAWS
from probe import sha
from regression import BASE,coverage,git

CONTROL26="836b31ef73a639a3e0eb7738c1172c49907ce82e"


def canonical(value):
    return json.dumps(value,sort_keys=True,allow_nan=False,separators=(",",":"))
from transitions import amend,predict

COST="78f40da11236898cf4ee42a8ae30d8852614f80052ef16c8286d70469c17584a"


def timing():
    root=HERE/"evidence/2.6"
    file=root/"cost26.json"
    data=json.loads(file.read_bytes())
    rows=data["samples"]
    require(data["core"]==BASE and sha(file)==COST and sha(HERE/"bench.py")==data["script"] and
            [json.loads(line) for line in (root/"cost26.events").read_text("utf8").splitlines()]==rows and
            [x["workers"] for x in rows]==[1,2,2,1] and all(map(coverage,rows)),"Invalid ABBA runs")
    a,b=[median(x["seconds"] for x in rows if x["workers"]==n) for n in (1,2)]
    require(a==data["serial_median"] and b==data["parallel_median"] and a>b,"No improvement")
    return dict(serial=a,parallel=b,percent=round(100*(a-b)/a,2),covered=rows[0]["count"],experiment=COST)


def full_success(plan,results):
    return bool(results) and set(results)==set(plan["checks"]) and all(type(x)==int and x==0 for x in results.values())


def dependencies():
    """Use the exact live panel parser on a real isolated template mutation."""
    source=(HERE/"panel.html").read_text("utf8")
    parser=ast.parse((HERE/"panel_checks.py").read_text("utf8"))
    pattern,=[n.value for n in ast.walk(parser) if isinstance(n,ast.Constant) and
              isinstance(n.value,str) and '<script id="snapshot"' in n.value]
    runtime="confirmed_by_runtime"
    p=dict(objects=[dict(id=k,type="Test" if k in "SU" else "Module",tests=[t]) for k,t in zip("RABSU","SSUSU")],
           checks={"S":{"file":"desk.py"},"U":{"file":"panel_checks.py"}},
           relations=[[a,"feeds",b,runtime] for a,b in ["RA","RB","AS","BU"]])
    with tempfile.TemporaryDirectory() as d:
        target=Path(d)/"panel.html"
        def run(keys):
            reads={}
            def read(k):
                reads.setdefault(k,set()).add("A")
                return target.read_text("utf8")
            out={}
            for k in keys:
                template=read(k)
                ok=template.count("__SNAPSHOT__")==1 if k=="S" else bool(re.search(pattern,template,re.S))
                out[k]=0 if ok else 1
            return out,reads
        target.write_text(source,"utf8")
        initial,observed=run(p["checks"])
        require(full_success(p,initial),"Invalid clean fixture")
        target.write_text(source.replace('id="snapshot"','id="snapshot2"'),"utf8")
        full,_=run(p["checks"])
        require(full=={"S":0,"U":1} and not full_success(p,full) and not full_success(p,{"S":0}),"Full run must block")
        cases={}
        for name,extra in [("missing",[]),("reversed",[["B","feeds","A",runtime]]),
                           ("ambiguous",[["A","unknown","B",runtime]]),
                           ("unconfirmed",[["A","feeds","B","inferred_by_static_analysis"]]),
                           ("corrected",[["A","feeds","B",runtime]])]:
            plan=deepcopy(p)
            plan["relations"].extend(extra)
            raw=influence(plan,"A")
            before,_=run(raw["checks"])
            current=guarded_influence(plan,"A",observed)
            after,_=run(current["checks"])
            require(after==full and not full_success(plan,after) and
                    bool(current["fallback"])==(name!="corrected"),"Dependency was missed "+name)
            require((not any(before.values()))==(name in ("missing","reversed")),"Wrong control")
            cases[name]=dict(declared=before,checked=after,reasons=current["fallback"])
        for partial in [None,{},{"S":{"A"},"U":{"B"}},{"S":{"A"}},{"S":{"A"},"U":{"?"}}]:
            require(set(guarded_influence(p,"A",partial)["checks"])==set(full),"Missing observation")
        return dict(cases=cases,reads={k:sorted(v) for k,v in observed.items()},full=full,misses_before=2,misses_after=0,
                    scope="template marker and actual parser regular expression")


def interactions():
    source=Path(os.environ["FIELD_BUILD"])
    record=json.loads((HERE/"field/interaction.json").read_bytes())
    def files():return sorted(sha(p) for p in source.rglob("*") if p.is_file())
    require(record["build"]==files() and record["project"]=="개인 개발 프로젝트","Wrong source")
    entry,=[p for p in source.glob("*.py") if "--json" in p.read_text("utf8")]
    samples=record["samples"]
    def run(keys):
        out=subprocess.check_output([sys.executable,"-B","-X","utf8",entry.name,"--json"],cwd=source,
                                    input=(keys+"\n").encode(),timeout=12)
        return [json.loads(line) for line in out.splitlines()]
    observed={k:run(k) for k in samples}
    require(observed==samples and record["build"]==files() and len(samples)>=20,"Independent replay failed")
    for a,b in [("WSDZ","DWSZ"),("WSWDZ","WDADZ")]:
        require(samples[a][-2]==samples[b][-2] and samples[a][-1]!=samples[b][-1]
                and predict(samples[a][-2],None)["knowledge"]=="UNKNOWN","History omission")
    key=hashlib.sha256(json.dumps(samples,sort_keys=True).encode()).hexdigest()
    update=amend(samples,key,observed)
    require(update["delivery"]=="replay_only" and not update["execution"],"Scope widened")
    wrong=deepcopy(observed)
    wrong["WSDZ"][-1]=wrong["DWSZ"][-1]
    wrong_id=hashlib.sha256(json.dumps(wrong,sort_keys=True).encode()).hexdigest()
    extra=deepcopy(samples)
    extra["X"]=run("X")
    extra_id=hashlib.sha256(json.dumps(extra,sort_keys=True).encode()).hexdigest()
    for args in [(extra,extra_id,extra),(samples,None,observed),(wrong,key,wrong),(samples,key,wrong),(wrong,wrong_id,wrong)]:
        require(amend(*args)["delivery"]=="blocked","Stale or contradictory transition")
    return dict(**update,ambiguous_pairs=2,events=sum(len(x)-1 for x in samples.values()),denied_mutations=5)


def verdict(facts):
    require(set(facts)=={"cost","dependencies","metrics","interactions"},"Missing independent criterion")
    control=json.loads(git("show",CONTROL26+":journey/evidence/2.6/verified.json"))
    require(canonical(control["risks"]["facts"])==canonical(facts),"Different evidence from reviewed 2.6")
    cost,dep,met,inter=[facts[k] for k in ("cost","dependencies","metrics","interactions")]
    require(cost==timing() and cost["covered"]==236 and cost["serial"]>cost["parallel"]>0,"No equivalent speedup")
    require(set(dep["cases"])=={"missing","reversed","ambiguous","unconfirmed","corrected"} and
            dep==dependencies() and dep["misses_after"]==0 and dep["misses_before"]>0 and all(
            v["checked"]==dep["full"] and any(v["checked"].values()) for v in dep["cases"].values()),"Unexplained omission")
    improved(met["previous"],met["candidate"])
    require(met["rejected"]==list(FLAWS) and met["human"]=="unmeasured","Cost gaming")
    require(inter["cases"]==20 and inter["events"]==90 and inter["denied_mutations"]==5 and
            inter["undo"]==16 and inter["held"]==10 and inter["delivery"]=="replay_only" and inter["ambiguous_pairs"]>=2 and
            inter["held"]>0 and inter["undo"]>0 and not inter["execution"],"Unproven state")
    return sorted(facts)


def qualify(metrics):
    facts=dict(cost=timing(),dependencies=dependencies(),metrics=metrics,interactions=interactions())
    approved=verdict(facts)
    for k in facts:
        try:verdict({n:v for n,v in facts.items() if n!=k})
        except ValueError:continue
        raise ValueError("Missing criterion accepted")
    bad=[("dependencies","cases",{}),("dependencies","cases",{"fake":1}),("metrics","rejected",["fake"]*13),
         ("interactions","cases",0),("interactions","events",0),("cost","covered",235)]
    for group,field,value in bad:
        test=deepcopy(facts)
        test[group][field]=value
        try:verdict(test)
        except ValueError:continue
        raise ValueError("Forged "+field)
    from multi import inspect
    return dict(facts=facts,passed=approved,prior=history(),multi=inspect(),upgrade="additional_retest_required")
