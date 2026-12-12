"""Check raw, pre-registered trials. No submitted program is ever imported or executed."""
from pathlib import Path
import hashlib
import json

ROOT=Path(__file__).resolve().parents[1]
NAMES=("cognitiveIndependence","expressionFreedom")
FIELDS=("inputs","outputs","effects","conditions","exceptions","recovery","unknown")


def need(ok):
    if not ok:raise ValueError("Missing, stale or inconsistent agency evidence")


def digest(raw):return hashlib.sha256(raw).hexdigest()


def pin(value):
    return isinstance(value,str) and len(value)==64 and value!="0"*64 and all(c in "0123456789abcdef" for c in value)


def unique(pairs):
    result=dict(pairs)
    need(len(result)==len(pairs))
    return result


def decode(raw):
    return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda _:need(False))


def identity(obj):
    return digest(json.dumps(obj,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(",",":")).encode())


def same(a,b):return identity(a)==identity(b)


def hashes(data):return {k:digest(v.encode("utf8")) for k,v in data.items()}


def scope(data,authority):
    # The caller supplies the approved registry, never the subject under test.
    fingerprints=hashes(data)
    need(fingerprints==authority["hashes"])
    read=lambda name:decode(data[name+".json"])
    frozen=read("frozen")
    need(set(frozen)=={"contract.json","thin.json","proposal.json","design.json","blind.json"})
    need(frozen=={k:fingerprints[k] for k in frozen})
    spec,questions,thin,cards=map(read,("design","blind","thin","contract"))
    before,after,request,raw=map(read,("before","after","proposal","raw"))
    need(set(before)==set(after)==set(spec)==set(questions) and spec)
    need(set(thin)==set(cards) and not same(cards,thin))
    anchors=request["anchors"]
    need(len(set(anchors))==len(anchors)>=2 and request["name"] not in anchors)
    need(set(anchors+[request["name"]])<=set(cards))
    need(all(isinstance(request[k],str) and request[k].strip() for k in
             ("name","request","condition","expect","unknown")))
    for card in cards.values():
        need(set(card)==set(FIELDS))
        for v in card.values():need(type(v) is list and v and all(type(x) is str and x.strip() for x in v))
    roles=authority["programs"]
    need(set(roles)=={"original","substitute","extended"} and len({fingerprints[k] for k in roles.values()})==3)
    files=set(frozen)|set(roles.values())|{"frozen.json","observe.py"}
    need(raw["sha256"]=={k:fingerprints[k] for k in files})
    need(set(data)==files|{"before.json","after.json","raw.json"})
    results={}
    for trace in raw["calls"]:
        pair=(trace["id"],trace["argv"][2])
        q,prog=pair
        need(q in spec and prog in roles.values() and pair not in results)
        argv=trace["argv"]
        need(len(argv)==4 and argv[:2]==["-I","-B"] and same(decode(argv[3]),spec[q]["input"]))
        need(type(trace["returncode"]) is int and trace["returncode"]==0 and trace["stderr"]=="")
        results[pair]=decode(trace["stdout"])
    need(len(results)==len(roles)*len(spec))
    unresolved=0
    for stage in ("base","new"):
        need({v["kind"] for v in spec.values() if v["stage"]==stage}>={"normal","edge","failure","unknown"})
    for q,item in spec.items():
        need(q.strip() and item["stage"] in ("base","new") and questions[q].strip())
        need(same(decode(questions[q][questions[q].index("{"):]),item["input"]))
        expected=item["expected"]
        need(same(after[q],expected))
        if same(before[q],{"unresolved":True}):
            need(not same(before[q],expected))
            unresolved+=1
        else:need(same(before[q],expected))
        original,swap,new=(results[q,roles[k]] for k in ("original","substitute","extended"))
        need(same(original,swap) and same(new,expected))
        if item["stage"]=="base":need(same(original,expected))
        else:need(not same(original,expected))
    need(unresolved>0)
    return {"questions":len(spec),"observations":len(results),"unresolved":unresolved}


def installed(data,policy,study,assignment,current):
    need(hashes(data)==policy["hashes"])
    read=lambda name:decode(data[name])
    request=decode(study["proposal.json"])
    cards=decode(study["contract.json"])
    programs=assignment["programs"]
    active=request["name"]
    views={}
    for phase in ("stale","failed","expanded"):
        prefix=phase+"/"
        plan=read(prefix+"Work/project.json")
        rows=[decode(row) for row in data[prefix+"Work/runs.jsonl"].splitlines()]
        need([r["kind"] for r in rows]==["started","finished"])
        previous=None
        for seq,r in enumerate(rows,1):
            need(r["stream"]=="runs" and r["seq"]==seq and r["previous"]==previous)
            previous=r.pop("hash")
            need(previous==identity(r))
        a,b=(r["data"] for r in rows)
        need(a["attempt"]==b["attempt"] and a["target"]==b["target"] and b["drift"] is False)
        need(a["review"]["installation"]==current and a["review"]["bootstrap"]["scope"]=="exercise")
        for path in ("Work/project.json",policy["checker"]):
            need(a["review"]["sources"][path]==policy["hashes"][prefix+path])
        need(a["inputs"][policy["source"]]==policy["hashes"][prefix+policy["source"]])
        cases=read(prefix+policy["samples"])["cases"]
        need(same(cases,[v for v in decode(study["design.json"]).values()
                         if phase=="expanded" or v["stage"]=="base"]))
        need(a["inputs"][policy["samples"]]==policy["hashes"][prefix+policy["samples"]])
        checks=set(plan["checks"])
        results=b["results"]
        need(checks and set(results)==checks)
        need({n["id"] for n in plan["objects"]}==set(plan["features"])==set(plan["feature_index"]))
        for name in request["anchors"]+([active] if phase=="expanded" else []):
            need(plan["features"][name]==cards[name] and plan["feature_index"][name]["card"]==identity(cards[name]))
        if phase!="failed":
            need(all(r["code"]==0 and r["evidence"][policy["samples"]]==a["inputs"][policy["samples"]]
                     for r in results.values()))
            program=programs["extended" if phase=="expanded" else "original"]
            need(data[prefix+policy["source"]]==study[program])
            proof=read(prefix+"proof.json")
            ready=read(prefix+"ready.json")
            source=data[prefix+"source.lean"]
            need(digest(source.encode())==proof["sha256"] and identity(dict(proof,program=source))==b["logic"])
            need(ready["snapshot"]==proof["snapshot"]==b["target"] and pin(proof["sha256"]))
            need(ready["scope"]=="exercise" and ready["human"]=="pending" and ready["delivery"]=="eligible_local")
            need(ready["installation"]==current and proof["object_count"]==len(plan["objects"]))
        else:need(any(r["code"]!=0 for r in results.values()))
        if phase=="expanded":
            need(same(plan["requests"][active],views["stale"]))
            need(set(request["anchors"])<={r[2] for r in plan["relations"] if r[0]==active})
            need(all(v["basis"]["snapshot"]!=b["target"] for v in views.values()))
            continue
        need(active not in plan["features"])
        row=read(prefix+"explore.json")
        need(row["delivery"]=="blocked" and row["knowledge"]=="UNKNOWN" and row["read_only"] is True)
        need(row["history"]==dict(execution=previous,snapshot=b["target"],reusable=False,
             results={k:v["code"] for k,v in results.items()}))
        d=row["draft"]
        need(row["execution"] is row["approved"] is d["execution"] is d["approved"] is False)
        need(all(d[k]==v for k,v in request.items()) and not d["evidence"] and d["inherited_evidence"]==[policy["samples"]])
        need(d["basis"]==dict(snapshot=row["input_snapshot"],execution=None,kind="unverified_inputs",installation=current))
        need(d["delivery"]=="unverified" and d["knowledge"]=="UNKNOWN" and set(d["coverage"]["required"])==checks)
        views[phase]=d
    need(views["stale"]["basis"]!=views["failed"]["basis"])


def executions():
    # Deterministic test vectors and stdout may recur. Completed installation events may not.
    data=decode((ROOT/"Wiki/studies.json").read_bytes())
    refs=[decode(raw.splitlines()[-1])["hash"] for files in data["integrated"].values()
          for path,raw in files.items() if path.endswith("/Work/runs.jsonl")]
    need(refs and len(set(refs))==len(refs) and all(pin(r) for r in refs))
    return sorted(refs)


def bundle_digest():
    return identity([digest((ROOT/f).read_bytes()) for f in ("promotion/studies.json","Wiki/studies.json")])


def evaluate(data,policy):
    current=decode((ROOT/"installation.json").read_bytes())["sha256"]
    need(policy["installation"]==current and policy["interface"]==digest((ROOT/"journey/cli.py").read_bytes()))
    need(policy["projection"]==digest((ROOT/"journey/now.py").read_bytes()))
    studies=policy["studies"]
    need(set(studies)==set(data["studies"]) and studies)
    trials={name:scope(data["studies"][name],task) for name,task in studies.items()}
    need(len({task["hashes"]["frozen.json"] for task in studies.values()})==len(studies))
    need(set(policy["integrated"])==set(data["integrated"]) and data["integrated"])
    for name,assignment in policy["integrated"].items():
        installed(data["integrated"][name],assignment,data["studies"][name],studies[name],current)
    need(data["observed"]==[v for v in trials.values()])
    return trials


def check(entries,old,new,evidence):
    need(set(entries)==set(NAMES) and old!=new and all(pin(k) for k in [old,new]))
    need(evidence==bundle_digest())
    for name in NAMES:
        row=entries[name]
        need(row==dict(contract=name,baseline=old,candidate=new,evidence=evidence,passed=True)
             and row["passed"] is True)
    evaluate(decode((ROOT/"Wiki/studies.json").read_bytes()),decode((ROOT/"promotion/studies.json").read_bytes()))
    need(evidence==bundle_digest())
    return {name:True for name in NAMES}


if __name__=="__main__":
    print(json.dumps(evaluate(decode((ROOT/"Wiki/studies.json").read_bytes()),
                              decode((ROOT/"promotion/studies.json").read_bytes())),sort_keys=True))
