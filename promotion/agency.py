"""Check raw, pre-registered trials. No submitted program is ever imported or executed."""
from pathlib import Path
import ast
import re
from collections import Counter
import hashlib
import json

ROOT=Path(__file__).resolve().parents[1]
NAMES=("cognitiveIndependence","expressionFreedom")
FIELDS=("inputs","outputs","effects","conditions","exceptions","recovery","unknown")
PHASES=("stale","failed","expanded")
ARCHIVE35="1d0a9186b1f840a2e5556606262b403df19f3b7c41aedaf72cba2a81b66151ae"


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


def installed(data,policy,study,assignment,current,project=None):
    need(hashes(data)==policy["hashes"])
    need({p for p in data if p.endswith("/Work/runs.jsonl")} ==
         {phase+"/Work/runs.jsonl" for phase in PHASES})
    read=lambda name:decode(data[name])
    request=decode(study["proposal.json"])
    cards=decode(study["contract.json"])
    programs=assignment["programs"]
    active=request["name"]
    views={}
    attempts,events=set(),set()
    for phase in PHASES:
        prefix=phase+"/"
        plan=read(prefix+"Work/project.json")
        if project is not None:
            need(identifier(plan["id"])==identifier(project))
        rows=[decode(row) for row in data[prefix+"Work/runs.jsonl"].splitlines()]
        need([r["kind"] for r in rows]==["started","finished"])
        previous=None
        for seq,r in enumerate(rows,1):
            need(r["stream"]=="runs" and r["seq"]==seq and r["previous"]==previous)
            previous=r.pop("hash")
            need(previous==identity(r))
        a,b=(r["data"] for r in rows)
        need(a["attempt"]==b["attempt"] and a["target"]==b["target"] and b["drift"] is False)
        need(type(a["attempt"]) is str and a["attempt"].strip() and pin(a["target"]))
        attempts.add(a["attempt"])
        events.add(previous)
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
        need(all(type(result["code"]) is int for result in results.values()))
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
    need(len(attempts)==len(events)==len(PHASES))
    return attempts,events


def executions():
    # Deterministic test vectors and stdout may recur. Completed installation events may not.
    data=decode((ROOT/"Wiki/studies.json").read_bytes())
    refs=[decode(raw.splitlines()[-1])["hash"] for files in data["integrated"].values()
          for path,raw in files.items() if path.endswith("/Work/runs.jsonl")]
    need(refs and len(set(refs))==len(refs) and all(pin(r) for r in refs))
    return sorted(refs)


def bundle_digest():
    return identity([digest((ROOT/f).read_bytes()) for f in ("promotion/studies.json","Wiki/studies.json")])


def identifier(value):
    need(type(value) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", value))
    return value.casefold().replace("-", "").replace("_", "")


def independent_inputs(data, studies):
    # Case IDs, insertion order and duplicate rows do not create a new fixture.
    fixtures, programs = set(), set()
    for name, task in studies.items():
        files = data["studies"][name]
        rows = decode(files["design.json"]).values()
        fixture = frozenset(identity(row["input"]) for row in rows)
        need(fixture and fixture not in fixtures)
        fixtures.add(fixture)
        current = set()
        for path in task["programs"].values():
            tree = ast.parse(files[path])
            # Ignore documentation, comments and simple local renamings.
            for node in ast.walk(tree):
                if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    if ast.get_docstring(node, clean=False) is not None:
                        node.body.pop(0)
                if isinstance(node, ast.Name):
                    node.id = "_"
                if isinstance(node, ast.arg):
                    node.arg = "_"
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    node.name = "_"
            current.add(digest(ast.dump(tree).encode()))
        need(current.isdisjoint(programs))
        programs.update(current)


def population(registry, studies):
    # The approved registry is part of the reviewed candidate. IDs and ancestry
    # are declarations to audit, not authentication or proof of independence.
    level = registry["level"]
    need(level in ("project", "domain", "core"))
    rows = registry["projects"]
    need(set(rows) == set(studies) and len(rows) >= 2)
    need(len({identifier(k) for k in rows}) == len(rows))
    for field in ("cause", "applicability", "exclusions", "counterexamples",
                  "removedAssumptions", "uncertainty"):
        need(type(registry[field]) is str and registry[field].strip())
    domains = Counter()
    seen = {field: set() for field in ("project", "source", "ancestry", "fixture")}
    assignments, cohorts = {}, set()
    for name, row in rows.items():
        need(row["eligible"] is True and row["available"] is True)
        need(row["passed"] is True and row["shared"] is False)
        need(row["design"] == studies[name]["hashes"]["frozen.json"])
        domain = identifier(row["domain"])
        domains[domain] += 1
        for field, values in seen.items():
            value = identifier(row[field])
            need(value not in values)
            values.add(value)
        # A proposer may cover the ordinary and withheld work of one domain.
        # The other three roles are independent for every project.
        for role in ("proposer", "implementer", "reader", "evaluator"):
            person = identifier(row.get(role))
            assignment = (role, domain if role == "proposer" else name)
            need(assignments.setdefault(person, assignment) == assignment)
        need(type(row["holdout"]) is bool)
        cohorts.add((domain, row["holdout"]))
    need(all((domain, True) in cohorts for domain in domains))
    if level == "domain":
        need(len(domains) == 1)
    if level == "core":
        need(len(domains) >= 2)
        need(all((domain, False) in cohorts for domain in domains))
    if level != "project":
        need(min(domains.values()) >= 2)


def trials_for_registry(data,policy):
    """Check the contents of a supplied archive, without asserting currency."""
    current=policy["installation"]
    studies=policy["studies"]
    need(pin(current) and type(studies) is dict and type(data["studies"]) is dict)
    need(set(studies)==set(data["studies"]) and len(studies)>=2)
    need(set(policy["integrated"])==set(data["integrated"])<=set(studies) and data["integrated"])
    projects={}
    if "population" in policy:
        population(policy["population"], studies)
        if policy["population"]["level"]=="core":
            projects=policy["population"]["projects"]
            need(set(policy["integrated"])==set(studies))
    trials={name:scope(data["studies"][name],task) for name,task in studies.items()}
    need(same(data["observed"],list(trials.values())))
    independent_inputs(data, studies)
    need(len({task["hashes"]["frozen.json"] for task in studies.values()})==len(studies))
    attempts,events=set(),set()
    for name,assignment in policy["integrated"].items():
        project=projects[name]["project"] if projects else None
        ids,refs=installed(data["integrated"][name],assignment,data["studies"][name],
                           studies[name],current,project)
        need(attempts.isdisjoint(ids) and events.isdisjoint(refs))
        attempts.update(ids)
        events.update(refs)
    return trials


def archive35():
    policy = (ROOT/"promotion/studies35.json").read_bytes()
    data = (ROOT/"Wiki/studies35.json").read_bytes()
    need(identity([digest(policy), digest(data)]) == ARCHIVE35)
    return decode(data), decode(policy)


def historical():
    """The shipped 3.5 archive can be inspected but cannot qualify this candidate."""
    return trials_for_registry(*archive35())


def evaluate(data,policy):
    need(len(policy["studies"]) >= 2 and "population" in policy)
    current=decode((ROOT/"installation.json").read_bytes())["sha256"]
    need(policy["installation"]==current and policy["interface"]==digest((ROOT/"journey/cli.py").read_bytes()))
    need(policy["projection"]==digest((ROOT/"journey/now.py").read_bytes()))
    return trials_for_registry(data,policy)


def replay():
    """Replay only a complete current core study. Historical controls are separate."""
    policy = decode((ROOT/"promotion/studies.json").read_bytes())
    need("population" in policy and policy["population"]["level"]=="core")
    return evaluate(decode((ROOT/"Wiki/studies.json").read_bytes()), policy)


def check(entries,old,new,evidence):
    need(old!=new and all(pin(k) for k in [old,new]))
    need(evidence==bundle_digest())
    for name in NAMES:
        need(name in entries)
        row=entries[name]
        need(row==dict(contract=name,baseline=old,candidate=new,evidence=evidence,passed=True)
             and row["passed"] is True)
    need(set(entries)==set(NAMES)|{"matrix"})
    policy=decode((ROOT/"promotion/studies.json").read_bytes())
    # decision.py selects the harness core. A local trial must never lower this gate.
    need("population" in policy and policy["population"]["level"]=="core")
    need(entries["matrix"]==identity(policy["population"]))
    evaluate(decode((ROOT/"Wiki/studies.json").read_bytes()),policy)
    need(evidence==bundle_digest())
    return {name:True for name in NAMES}


if __name__=="__main__":
    print(json.dumps(replay(),sort_keys=True))
