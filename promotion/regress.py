"""Synthetic attacks and a positive re-registration. Never record synthetic consent."""
from copy import deepcopy
import json
from agency import (ROOT, NAMES, PHASES, need, digest, bundle_digest, decode, scope, check,
                    hashes, archive35, historical, trials_for_registry, evaluate, identity)


def encode(value):return json.dumps(value,ensure_ascii=False)


def renamed(files,authority):
    data=deepcopy(files)
    index={k:"case-"+str(i) for i,k in enumerate(reversed(decode(files["design.json"])))}
    for path in ("before.json","after.json","design.json","blind.json"):
        data[path]=encode({index[k]:v for k,v in decode(data[path]).items()})
    raw=decode(data["raw.json"])
    for row in raw["calls"]:row["id"]=index[row["id"]]
    data["frozen.json"]=encode({k:hashes(data)[k] for k in decode(data["frozen.json"])})
    raw["sha256"]={k:hashes(data)[k] for k in raw["sha256"]}
    data["raw.json"]=encode(raw)
    return data,dict(authority,hashes=hashes(data))


def routing_controls():
    import sys
    sys.path.insert(0,str(ROOT/"ops"))
    from context import read, routing, TOPICS, identity
    for topic in TOPICS:need("공통 판단" in read([topic]))
    base=dict(subject="reader",project="fixture",target="docs",scope="local",action="inspect",
              revision="current",question="purpose",kind="answer",occasion="one")
    entry=dict(request=base,answer="view",active=True,origin="direct",binding=identity([base,"view"]))
    response=routing(base,[entry],trusted=True)
    need(not response["ask"] and not response["execute"] and response["answer"]=="view")
    for key in base:
        other={**base,key:("external" if key=="kind" else "another")}
        need(routing(other,[entry],trusted=True)["ask"])
    for name in ("understanding","acceptance"):
        direct=routing(dict(base,kind=name),[entry],trusted=True)
        need(direct["state"]=="dedicated_gate" and not direct["accept"])
    need(routing(base,[entry],trusted=False)["ask"])
    need(routing(base,[dict(entry,active=False)],trusted=True)["ask"])


def counterexamples(data,policy,tested,*,current):
    h=bundle_digest()
    old,new=digest(b"test baseline"),digest(b"test candidate")
    rows={n:dict(contract=n,baseline=old,candidate=new,evidence=h,passed=True) for n in NAMES}
    rejected=[]
    def deny(tag,fn,*args):
        try:fn(*args)
        except (ValueError,TypeError,KeyError):rejected.append(tag)
        else:raise ValueError("Control accepted "+tag)
    deny('missing E03',check,rows,old,new,h)
    if current:
        rows["matrix"]=identity(policy["population"])
        need(check(rows,old,new,h)==dict.fromkeys(NAMES,True))
        deny("wrong matrix",check,dict(rows,matrix=old),old,new,h)
    for name in NAMES:
        for key,value in (("passed",False),("candidate",old),("baseline",new),("evidence",new),
                          ("contract","wrong"),("passed",1),(None,None)):
            bad=deepcopy(rows)
            if key is None:del bad[name]
            else:bad[name][key]=value
            deny(name+str(key),check,bad,old,new,h)
    for name,task in policy["studies"].items():
        files=data["studies"][name]
        alias,registry=renamed(files,task)
        deny("unregistered",scope,alias,task)
        need(scope(alias,registry)==tested[name])
        for file in files:
            bad=files.copy()
            del bad[file]
            deny("missing "+file,scope,bad,task)
        for op in ("paired","answer","short","extra","fake","substitution","question"):
            ans,raw=decode(files["after.json"]),decode(files["raw.json"])
            q=next(iter(ans))
            bad=files.copy()
            if op=="paired":
                ans[q]=["different"]
                for r in raw["calls"]:
                    if r["id"]==q:r["stdout"]=encode(ans[q])
            if op=="answer":ans[q]=["different"]
            if op=="short":
                del ans[q]
                raw["calls"]=[r for r in raw["calls"] if r["id"]!=q]
            if op=="extra":raw["calls"].append(raw["calls"][0])
            if op=="fake":raw["sha256"]["contract.json"]=old
            if op=="substitution":raw["calls"][0]["stdout"]='{"fake":true}'
            if op=="question":
                argv=raw["calls"][0]["argv"]
                argv[-1]='{}' if decode(argv[-1])!={} else '[]'
            bad.update({"raw.json":encode(raw),"after.json":encode(ans)})
            deny(op,scope,bad,task)
            # Even if the proponent rehashes its own modified observations, the design still governs.
            deny("rehashed "+op,scope,bad,dict(task,hashes=hashes(bad)))
        bad=deepcopy(data)
        del bad["studies"][name]
        deny("cherry-picked study",trials_for_registry,bad,policy)
    for name,task in policy["integrated"].items():
        for tag in ("omitted","changed","approval","permission","unseen","proof","forged","transcript","ledger","capability"):
            bad,rules=deepcopy(data),deepcopy(policy)
            if tag=="omitted":del bad["integrated"][name]
            else:
                files=bad["integrated"][name]
                p="stale/explore.json"
                if tag in ("proof","forged","transcript"):p="expanded/proof.json"
                if tag=="ledger":p="expanded/Work/runs.jsonl"
                if tag=="capability":p="expanded/Work/project.json"
                if tag=="ledger":
                    events=list(map(decode,files[p].splitlines()))
                    events[-1]["data"]["drift"]=True
                    files[p]="".join(encode(row)+"\n" for row in events)
                else:
                    x=decode(files[p])
                    if tag=="proof":x["snapshot"]=old
                    elif tag=="forged":x["sha256"]=old
                    elif tag=="transcript":x["transcript"]="unverified"
                    elif tag=="approval":x["draft"]["approved"]=True
                    elif tag=="permission":x["execution"]=True
                    elif tag=="changed":x["draft"]["condition"]="changed"
                    elif tag=="unseen":x["draft"]["unknown"]=""
                    elif tag=="capability":del x["features"]
                    files[p]=encode(x)
                rules["integrated"][name]["hashes"]=hashes(files)
            deny(tag,trials_for_registry,bad,rules)
    if current:
        projects=policy["population"]["projects"]
        # Shrinking both sides in lockstep must not turn a local sample into a core pass.
        names=list(policy["studies"])
        for n in (0,1,2):
            bad,rules=deepcopy(data),deepcopy(policy)
            for obj in bad,rules:
                for key in ("studies","integrated"):
                    obj[key]={k:obj[key][k] for k in names[:n]}
            rules["population"]["projects"]={k:projects[k] for k in names[:n]}
            bad["observed"]=bad["observed"][:n]
            deny("reduced core "+str(n),evaluate,bad,rules)
        for name,row in projects.items():
            for key,value in (("passed",False),("eligible",False),("available",False),
                              ("shared",True),("reader",row["evaluator"]),
                              ("proposer",row["implementer"]),("design",old)):
                rules=deepcopy(policy)
                rules["population"]["projects"][name][key]=value
                deny("invalid registration "+key,evaluate,data,rules)
            rules=deepcopy(policy)
            del rules["population"]["projects"][name]
            deny("unregistered observation",evaluate,data,rules)
            bad,rules=deepcopy(data),deepcopy(policy)
            del bad["integrated"][name],rules["integrated"][name]
            deny("cherry-picked installation",evaluate,bad,rules)
            for phase in PHASES:
                bad,rules=deepcopy(data),deepcopy(policy)
                files=bad["integrated"][name]
                del files[phase+"/Work/runs.jsonl"]
                rules["integrated"][name]["hashes"]=hashes(files)
                deny("absent "+phase,evaluate,bad,rules)
        deny("omitted observation",evaluate,dict(data,observed=data["observed"][:-1]),policy)
        deny("extra observation",evaluate,dict(data,observed=data["observed"]*2),policy)
    return len(rejected)


def controls():
    routing_controls()
    count35=counterexamples(*archive35(),historical(),current=False)
    need(count35==83)
    policy=decode((ROOT/"promotion/studies.json").read_bytes())
    data=decode((ROOT/"Wiki/studies.json").read_bytes())
    tested=evaluate(data,policy)
    count40=counterexamples(data,policy,tested,current=True)
    print(encode(dict(rejected=count35+count40,historical_rejected=count35,
                      current_rejected=count40,registered=len(tested),synthetic=True)))


if __name__=="__main__":controls()
