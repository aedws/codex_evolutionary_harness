"""Rebuild project objects from a reviewed test contract and append-only execution facts."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import uuid
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from records import append, atomic, canonical, digest, exclusive, identity, key, read, require, safe, sha
import agent
import readiness
import views
import nodes
import wiki_lean

if (HERE/"audit.py").exists():
    import audit
else:
    sys.path.insert(0,str(HERE.parent/"standards"))
    import audit

TYPES=("Requirement","Task","Decision","Module","Test","Release")
VERSION="project-v6-joint"
MEDIA={"Wiki/objects.html","Wiki/ui.json"}


def wiki(root):
    if (root/"Wiki").is_dir():
        return safe(root,"Wiki")
    require(root.name=="Build" and (root/"seed-manifest.json").is_file(),"Missing wiki")
    return safe(root.parent,"Wiki")


def locate(root,name):
    if name=="Wiki":return wiki(root)
    if name.startswith("Wiki/"):return safe(wiki(root),name[5:])
    return safe(root,name)


def files(root,names):
    result={}
    def add(n):
        p=locate(root,n)
        if p.is_dir():
            for child in sorted(p.iterdir()):
                if n=="Build" and child.name.endswith("_BurstDebugInformation_DoNotShip"):continue
                add(n+"/"+child.name)
        elif n not in MEDIA:
            require(p.is_file(),"Missing input "+n)
            result[n]=sha(p)
    for n in names:add(n)
    return result


FIELDS=("inputs","outputs","conditions","effects","exceptions","recovery","unknown")


def validate_features(plan):
    import re, unicodedata
    ids={o["id"]:o for o in plan["objects"]}
    features=plan.get("features")
    index=plan.get("feature_index")
    help_text=" · .ops/start.py --features 로 초안을 확인하고 누락을 보완한 뒤 새 검토를 받으세요."
    require(isinstance(features,dict) and set(features)==set(ids),"One feature contract per node required"+help_text)
    require(isinstance(index,dict) and set(index)==set(ids),"Missing feature binding"+help_text)
    def norm(text):
        require(isinstance(text,str) and text.isprintable(),"Invalid contract text")
        return "".join(c for c in unicodedata.normalize("NFKC",text).casefold() if c.isalnum())
    empty={"","todo","tbd","fixme","placeholder","na","미작성","작성예정","추후작성","입력하세요","예시","복사"}
    seen=set()
    raw=set()
    labels=sorted({name.casefold() for n in ids.values() for name in [n["id"],n["title"]]},key=len,reverse=True)
    for k,obj in ids.items():
        card=features[k]
        require(isinstance(card,dict) and set(card)==set(FIELDS),"Incomplete contract "+k+help_text)
        text=[]
        for key_name in FIELDS:
            values=card[key_name]
            require(isinstance(values,list) and values and all(norm(t) not in empty for t in values),
                    "Empty feature "+k+" · "+key_name)
            require(len({norm(t) for t in values})==len(values),"Repeated entry "+k+" · "+key_name)
            text.append(" ".join(values))
        # Node labels, punctuation and serial numbers alone cannot justify distinct contracts.
        def shape(row):
            value=unicodedata.normalize("NFKC",row).casefold()
            for name in labels:
                value=re.sub(r"(?<![a-z0-9_])"+re.escape(name.casefold())+r"(?![a-z0-9_])","",value)
            return re.sub(r"[\W\d_]+","",value)
        copies=tuple(map(norm,text))
        require(copies not in raw, "Copied contract "+k)
        raw.add(copies)
        pattern=tuple(map(shape,text))
        require(len(set(pattern))>=4 and pattern not in seen and any(len(v)>2 for v in pattern),
                "Repeated or indistinguishable feature "+k)
        seen.add(pattern)
        require(index[k]==dict(role=obj["type"],checks=sorted(obj["tests"]),card=identity(card)),
                "Feature binding differs "+k+" · 검토한 뒤 --reindex로 계약을 다시 연결하세요.")


def unique_fields(pairs):
    obj=dict(pairs)
    require(len(obj)==len(pairs),"Duplicate key in project contract")
    return obj


def load_plan(root,*,draft=False):
    plan=json.loads(safe(root,"Work/project.json").read_bytes(),object_pairs_hook=unique_fields)
    require(plan["version"]==1 and plan["kind"] in (*readiness.PRODUCT_KINDS,"harness"),"Unknown contract")
    key(plan["id"])
    if readiness.installed(root):readiness.validate(root,plan)
    if plan["kind"]=="harness":
        require("README.md" in plan["inputs"] and "README.md" in plan["policy_files"],
                "Harness README required in both input and policy inventory")
    required={"id","type","title","purpose","owner","source","criteria","next","limit","tests","aliases"}
    ids={}
    for obj in plan["objects"]:
        require(set(obj)==required and all(isinstance(obj[k],str) and obj[k].strip()
                for k in required-{"tests","aliases"}),"Incomplete or unauthorized object fields")
        k=key(obj["id"])
        require(k not in ids and obj["type"] in TYPES and isinstance(obj["aliases"],list),"Invalid object")
        ids[k]=obj
    require({o["type"] for o in ids.values()}==set(TYPES),"Six object families required")
    test_ids={k for k,v in ids.items() if v["type"]=="Test"}
    checks=plan["checks"]
    require(test_ids==set(checks) and all(x["tests"] and set(x["tests"])<=test_ids for x in ids.values()),
            "Unknown or empty test selection")
    for name,c in checks.items():
        require(c["file"].endswith(".py") and c["marker"].strip() and c["evidence"]
                and 1<=c["timeout"]<=300 and ids[name]["tests"]==[name],"Invalid test")
        safe(root,c["file"])
    for subject,anchor in plan.get("guides",{}).items():
        require(subject in ids and anchor.startswith("#") and key(anchor[1:]),"Unknown document anchor")
    for group in ("roles","topics"):
        require(plan.get(group) and all(x[-1] in ids for x in plan[group]), "Unresolved navigation")
    require(len(set(plan.get("required_jobs",[])))==len(plan.get("required_jobs",[])),"Duplicate required handoff")
    linked=set()
    for a,rel,b,basis in plan["relations"]:
        require(a in ids and b in ids and a!=b and rel and basis in
                {"confirmed_by_user","confirmed_by_code","confirmed_by_test","confirmed_by_runtime","inferred_by_static_analysis"},
                "Unknown relation or provenance")
        linked.update((a,b))
    require(linked==set(ids),"Orphan object")
    require(len(plan["topics"])>=9 and all(t[2] in ids and t[1] for t in plan["topics"]), "Navigation gaps")
    require(plan["inputs"] and "Wiki" in plan["inputs"] and
            (plan["kind"]=="harness" or "Build" in plan["inputs"]), "Incomplete input inventory")
    nodes.validate(plan)
    if not draft:validate_features(plan)
    return plan


def contract(root,plan):
    validate_features(plan)
    modules=[Path(x.__file__) for x in (agent,readiness,views,nodes,audit,wiki_lean,wiki_lean.manual,sys.modules["records"])]+[Path(__file__),wiki_lean.MODEL,nodes.STYLE,nodes.CONTROLS]
    rule={"rule":VERSION,"project":identity(plan),"prose":wiki_lean.outline(wiki(root)),"engine":{p.name:sha(p) for p in modules},
            "verifiers":files(root,[c["file"] for c in plan["checks"].values()]+plan["policy_files"])}

    if readiness.installed(root):
        rule.update(readiness.snapshot(root,plan,files))
    return rule


def configured(root):
    plan=load_plan(root)
    rule=contract(root,plan)
    require(json.loads(safe(root,"Work/policy.json").read_bytes())==rule,
            "Policy changed. Verification stale. Inspect the plan, test sources and generator before sealing.")
    return plan,rule


def target(root,plan,rule):
    names=plan["inputs"]+[p for c in plan["checks"].values() for p in c["evidence"]]
    facts=files(root,names)
    require(facts and all(k in facts for c in plan["checks"].values() for k in c["evidence"]),
            "Evidence outside the input inventory")
    if plan["kind"] in readiness.PRODUCT_KINDS:require(any(k.startswith("Build/") for k in facts),"No product")
    jobs,rev=agent.jobs(root)
    for name in plan.get("required_jobs",[]):
        job=jobs.get(name,{})
        require(job.get("state")=="reviewed","Missing independent review "+name)
        pins=job["returned"]["evidence"]
        require(pins,"Empty reviewed handoff "+name)
        for rel,pin in pins.items():
            path=locate(root,rel)
            require(path.is_file() and sha(path)==pin,"Reviewed handoff changed "+name+" · "+rel+
                    " · Preserve the previous review and request a new one before sealing.")
    if readiness.installed(root):readiness.reviewed(jobs,plan,rule)
    return dict(policy=identity(rule),inputs=facts,environment=dict(python=sys.version.split()[0],platform=sys.platform),
                reviewed={n:jobs[n]["revision"] for n in plan.get("required_jobs",[])})


def reduce_events(events, snapshot, tests):
    # No editable 'passed' field. Only the most recent, correctly paired attempt is eligible.
    if not events:return "unverified",{}
    active=None
    for e in events:
        record=e["data"]
        if e["kind"]=="started":
            if active:return "conflicted",{}
            active=record
        elif e["kind"]=="finished" and active and active["attempt"]==record["attempt"]:
            if record["target"]!=active["target"]:return "conflicted",{}
            active=None
        else:return "conflicted",{}
    if active:return "running",{}
    if record["target"]!=snapshot:return "stale",{}
    rows=record["results"]
    if record.get("cancelled") or record.get("logic_error"):return "failed",{}
    if not tests or set(rows)!=set(tests):return "unknown",{}
    verdict={}
    for id_,r in rows.items():
        good=(r["code"]==0 and r["marker"]==tests[id_]["marker"] and r["log"]
              and set(r["evidence"])==set(tests[id_]["evidence"]) and not record["drift"])
        verdict[id_]="verified" if good else "failed"
    return ("verified" if all(v=="verified" for v in verdict.values()) else "failed"),verdict


def claim_map(plan,status,results):
    claims={}
    for obj in plan["objects"]:
        checks=obj["tests"]
        state=status
        if results:state="verified" if all(results[k]=="verified" for k in checks) else "failed"
        claims[obj["id"]]=dict(state=state,tests=checks,acceptance="pending",
            delivery="local_only",reason=views.REASONS[state])
    return claims


def materialize(root, plan, rule, t, events, certified=None):
    snapshot=identity(t)
    status,results=reduce_events(events,snapshot,plan["checks"])
    last=events[-1] if events else {}
    if status in ("verified","failed") and results:
        first=events[-2]["data"]
        require(set(first["selection"])==set(plan["checks"]) and all(first[k]==t[k] for k in t),
                "Run selection or target record mismatch")
        for id_,item in last["data"]["results"].items():
            require(item["log"]==digest(item["output"].encode()) and
                    (not item["marker"] or matched(item["marker"],item["output"])),"Altered test output")
            require(item["evidence"]=={k:t["inputs"][k] for k in item["evidence"]},"Evidence conflict")
    claims=claim_map(plan,status,results)
    proof=None
    if status=="verified":
        proof=certified or wiki_lean.certify(plan,wiki(root),snapshot,last["data"]["results"],claims,t["inputs"],root)
        require(last["data"].get("logic")==identity(proof),"Wiki proof receipt differs")
    joint=dict(bootstrap=rule["bootstrap"],edition=rule["release"]["edition"],installation=rule["release"]["sha256"],
               review=rule["review"],human="pending") if "bootstrap" in rule else None
    return dict(joint=joint,status=status,claims=claims,logic=proof,snapshot=snapshot,rule=rule["rule"],policy=identity(rule),
                seq=last.get("seq",0),at=last.get("time",""),head=last.get("hash"),results=results,
                documents=nodes.documents(t["inputs"]),agents=t["reviewed"],provenance=last.get("data",{}).get("results",{}))


def binding(project,state,html):
    return dict(joint=state["joint"],project=project["id"],rule=state["rule"],policy=state["policy"],target=state["snapshot"],
                seq=state["seq"],head=state["head"],claims=state["claims"],output=digest(html),
                logic={k:v for k,v in (state["logic"] or {}).items() if k!="program"},
                nodes=nodes.checked(project,state["claims"],state["documents"],html),
                ownership={"author":"Work/project.json","generated":"Wiki/objects.html"},
                relations=identity(project["relations"]),evaluation_time=state["at"])


def validate_site(root,p):
    if p["kind"] in readiness.PRODUCT_KINDS:
        return audit.validate(root)
    with tempfile.TemporaryDirectory(prefix="wiki-review-") as temp:
        stage=Path(temp)
        (stage/"Build").mkdir()
        shutil.copyfile(root/"seed-manifest.json",stage/"Build/seed-manifest.json")
        shutil.copytree(wiki(root),stage/"Wiki")
        return audit.validate(stage)


def matched(marker,output):
    # A negative line such as "NOT_OK" must never satisfy an "OK" expectation.
    return any(line.strip()==marker or line.strip().startswith(marker+" ") for line in output.splitlines())


def repair(root,head):
    """Only deterministic derived files may be restored. Preserve every displaced byte."""
    with exclusive(root,"execution"):
        p,rule=configured(root)
        t=target(root,p,rule)
        events=read(root,"runs")
        state=materialize(root,p,rule,t,events)
        require(state["status"]=="verified" and state["head"]==head,"No matching verified head")
        html=views.render(p,state)
        outputs=[(safe(wiki(root),"objects.html"),html),
                 (safe(root,"Work/projection.json"),canonical(binding(p,state,html)))]
        changed={}
        for path,data in outputs:
            if path.exists():
                original=path.read_bytes()
                if original==data:continue
                pin=digest(original)
                backup=safe(root,"Work/recovery/"+pin+"-"+path.name)
                if backup.exists():
                    require(sha(backup)==pin,"Recovery copy conflicts")
                else:atomic(backup,original)
                require(sha(backup)==pin and sha(path)==pin,"Concurrent edit during repair")
                changed[path.name]=pin
            else:changed[path.name]="missing"
        if changed:
            require(target(root,p,rule)==t,"Changed inputs during repair")
            for path,data in outputs:
                if path.name in changed:
                    require((sha(path) if path.exists() else "missing")==changed[path.name],"Concurrent edit")
                    atomic(path,data)
        verify(root)
        if changed:
            append(root,"repairs","derived_restored",dict(head=head,prior=changed,restored=digest(html)),
                   len(read(root,"repairs")))
        return dict(head=head,preserved=changed,verified=True)


def close_interrupted(root,head):
    with exclusive(root,"execution"):
        events=read(root,"runs")
        require(events and events[-1]["kind"]=="started" and events[-1]["hash"]==head,
                "Specify the exact interrupted head")
        last=events[-1]["data"]
        return append(root,"runs","finished",dict(attempt=last["attempt"],target=last["target"],
                       drift=True,cancelled=True,results={},reason="interrupted execution closed"),len(events))


def verify(root,certified=None):
    p,rule=configured(root)
    t=target(root,p,rule)
    events=read(root,"runs")
    state=materialize(root,p,rule,t,events,certified)
    require(state["status"]=="verified","Verification "+state["status"])
    html=views.render(p,state)
    require((wiki(root)/"objects.html").read_bytes()==html,"Object projection differs")
    require(json.loads(safe(root,"Work/projection.json").read_bytes())==binding(p,state,html),
            "Projection receipt differs")
    audited=validate_site(root,p)
    for name,h in audited.items():
        if name.startswith("Wiki/") and name not in MEDIA:
            require(t["inputs"].get(name)==h,"Unbound wiki input")
    return state


def execute(root):
    with exclusive(root,"execution"):
        p,rule=configured(root)
        t=target(root,p,rule)
        snap=identity(t)
        events=read(root,"runs")
        status,_=reduce_events(events,snap,p["checks"])
        require(status not in ("running","conflicted"),"Resolve incomplete attempt")
        page=safe(wiki(root),"objects.html")
        receipt=safe(root,"Work/projection.json")
        if page.exists() or receipt.exists():
            require(page.exists() and receipt.exists() and sha(page)==json.loads(receipt.read_bytes())["output"],
                    "Generated page edited. Preserve the diff before restoring.")
        run=uuid.uuid4().hex
        history={}
        if "review" in rule:
            review=json.loads(safe(root,readiness.REVIEW).read_bytes())
            require(identity(review)==rule["review"],"Review changed at start")
            history=dict(review=review,rule=rule)
        append(root,"runs","started",dict(**history,attempt=run,target=snap,selection=list(p["checks"]),
               policy=t["policy"],inputs=t["inputs"],environment=t["environment"],reviewed=t["reviewed"]),len(events))
        results={}
        for name,c in p["checks"].items():
            try:
                proc=subprocess.run([sys.executable,"-X","utf8","-B",c["file"]],cwd=root,stdout=subprocess.PIPE,
                     stderr=subprocess.STDOUT,timeout=c["timeout"],env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1",**({"HARNESS_LEAN":str(wiki_lean.executable())} if p["kind"]=="harness" else {})))
                code=proc.returncode
                output=proc.stdout.decode("utf8",errors="replace")[-4096:]
            except (OSError,ValueError,subprocess.TimeoutExpired) as exc:
                code,output=124,str(exc) if isinstance(exc,ValueError) else type(exc).__name__
            results[name]=dict(code=code,marker=c["marker"] if matched(c["marker"],output) else "",
                 output=output,log=digest(output.encode()),evidence={k:t["inputs"][k] for k in c["evidence"]})
        try:
            p2,rule2=configured(root)
            changed=target(root,p2,rule2)!=t
        except (ValueError,OSError,KeyError):
            changed=True
        proof=None
        problem=""
        if not changed and all(r["code"]==0 and r["marker"] for r in results.values()):
            try:
                passed={k:"verified" for k in results}
                proof=wiki_lean.certify(p,wiki(root),snap,results,claim_map(p,"verified",passed),t["inputs"],root)
                p2,rule2=configured(root)
                changed=target(root,p2,rule2)!=t
            except (ValueError,TypeError,KeyError,IndexError,OSError,RuntimeError) as exc:
                problem=str(exc) or type(exc).__name__
        append(root,"runs","finished",dict(attempt=run,target=snap,results=results,drift=changed,
               logic=identity(proof) if proof else None,logic_error=problem),len(events)+1)
        require(not problem,"Wiki logic failed · "+problem)
        require(not changed,"Inputs changed during execution")
        state=materialize(root,p,rule,t,read(root,"runs"),proof)
        html=views.render(p,state)
        atomic(page,html)
        atomic(receipt,canonical(binding(p,state,html)))
        if state["status"]!="verified":
            raise ValueError("Check failed "+str({k:r["output"][-380:] for k,r in results.items()}))
        return verify(root,proof)


def ready(root):
    """Recompute gates in order. Do not expose a successful leaf as overall readiness."""
    report=dict(installation="pending",bootstrap="pending",review="pending",
                verification="pending",delivery="blocked",human="pending")
    gate="installation"
    try:
        require(readiness.installed(root),"Use this command in an installed project")
        report[gate]=readiness.release(root)["sha256"]
        gate="bootstrap"
        require(safe(root,"Work/project.json").is_file(),
                "프로젝트 설정 전입니다. py -3.12 -B .delivery/delivery.py prepare 후 py -3.12 -B .ops/start.py --help 로 입력을 확인하세요.")
        p=load_plan(root,draft=True)
        report[gate]=readiness.original(root,p)["state"]
        gate="review"
        target(root,p,contract(root,p))
        report[gate]="reviewed"
        gate="verification"
        state=verify(root)
        report[gate]=state["status"]
        report.update(delivery="eligible_local",scope=state["joint"]["bootstrap"]["scope"],
                      snapshot=state["snapshot"])
    except (OSError,ValueError,TypeError,KeyError,IndexError,RuntimeError) as exc:
        report[gate]="blocked"
        report["reason"]=str(exc)
    return report


def cli():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root",type=Path,default=Path.cwd())
    cli.add_argument("cmd",choices=["ready","bootstrap","inventory","plan","seal","run","check","ask","status","view","recover","repair","head","proof","outline","draft"])
    cli.add_argument("args",nargs="*")
    a=cli.parse_args()
    root=a.root.resolve()
    if a.cmd=="ready":
        report=ready(root)
        print(json.dumps(report,ensure_ascii=False))
        if report["delivery"]=="blocked":sys.exit("BLOCKED · "+report["reason"])
        return
    if a.cmd=="inventory":
        print(json.dumps(readiness.release(root),ensure_ascii=False,indent=2))
        return
    if a.cmd=="bootstrap":
        require(a.args in ([],["--exercise"],["exercise"]),"Use bootstrap [exercise]")
        print(json.dumps(readiness.bootstrap(root,load_plan(root,draft=True),files,bool(a.args)),ensure_ascii=False,indent=2))
        return
    if a.cmd=="draft":
        p=load_plan(root,draft=True)
        print(json.dumps(wiki_lean.draft(p,wiki(root),files(root,["Wiki"]+(["README.md"] if p["kind"]=="harness" else [])),root),ensure_ascii=False,indent=2))
        return
    if a.cmd=="outline":
        prose=wiki_lean.outline(wiki(root))
        if load_plan(root,draft=True)["kind"]=="harness":prose["README.md"]=sha(safe(root,"README.md"))
        print(json.dumps({"prose":prose,"inline":wiki_lean.displayed(wiki(root)),
               "logic":load_plan(root,draft=True).get("logic")},ensure_ascii=False,indent=2))
        return
    if a.cmd=="proof":
        proof=verify(root)["logic"]
        if a.args==["source"]:sys.stdout.buffer.write(proof["program"].encode())
        else:print(json.dumps({k:v for k,v in proof.items() if k!="program"},ensure_ascii=False,indent=2))
        return
    if a.cmd in ("plan","seal"):
        p=load_plan(root)
        rule=contract(root,p)
        if a.cmd=="seal":
            if readiness.installed(root):target(root,p,rule)
            require(a.args==[identity(rule)],"Review the current contract digest first")
            atomic(safe(root,"Work/policy.json"),canonical(rule))
        print(json.dumps({"digest":identity(rule),"policy":rule},ensure_ascii=False))
        return
    if a.cmd=="head":
        events=read(root,"runs")
        print(json.dumps({k:events[-1][k] for k in ("kind","seq","hash","time")} if events else {}))
        return
    if a.cmd in ("recover","repair"):
        require(len(a.args)==1,"Supply the hash from head")
        print(json.dumps((close_interrupted if a.cmd=="recover" else repair)(root,a.args[0])))
        return
    if a.cmd in ("run","check"):
        state=(execute if a.cmd=="run" else verify)(root)
    else:
        p,rule=configured(root)
        t=target(root,p,rule)
        state=materialize(root,p,rule,t,read(root,"runs"))
        if state["status"]=="verified":verify(root)
        if a.cmd in ("view","ask"):
            print(views.answer(p,state," ".join(a.args),a.cmd=="view"))
            return
    print(json.dumps({k:state[k] for k in ("status","seq","snapshot","results","agents","joint")},ensure_ascii=False))


if __name__=="__main__":
    try:cli()
    except (ValueError,OSError,KeyError,IndexError,TypeError,RuntimeError) as exc:
        sys.exit("BLOCKED · "+str(exc))
