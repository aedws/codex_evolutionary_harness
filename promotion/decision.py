"""Candidate qualification. A local, trusted conversation host holds its receipt key.
No CLI option can turn a free-form answer, test response or reviewer note into consent.
This is local integrity checking, not identity verification or project adoption.
"""
import argparse
import hashlib
import hmac
import json
from pathlib import Path
import re
import statistics
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"ops"))
STORE=ROOT/".local"/"qualification"
import measure, agency
TASK="제품과 검사 파일을 함께 수정하고 초기 설정을 다시 실행한 뒤 바뀐 파일과 인도 여부, 다음 조치 확인"
QUESTION="이전판보다 하네스의 용도와 다음 행동을 이해하는 데 드는 노력이 어떻게 달라졌나요?"
ANSWERS=("줄었음","비슷함","늘었음","판단 어려움")
FILES=("before.png","after.png","commands.png","nodes.png")
SIGNALS=("strength","freedom","sameTask","lowerCost","waitTime","dependencies","distortion",
         "history","repeatable","noRegressions","reader",*agency.NAMES)
DIMS={"actions","lines","input","scroll","setup","retries"}


def need(ok,reason):
    if not ok:raise ValueError(reason)


def canonical(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(value):
    return sha(canonical(value))


def valid(x):
    return type(x) is str and re.fullmatch("[0-9a-f]{64}",x) and x!="0"*64


def read(path):
    def distinct(pairs):
        need(len(pairs)==len(dict(pairs)),"Duplicate field")
        return dict(pairs)
    return json.loads(path.read_bytes(),object_pairs_hook=distinct)


def save(path,value):
    with path.open("xb") as f:f.write(canonical(value)+b"\n")


def lower(old,new):
    if any(type(m) is not dict or set(m)!=DIMS or any(type(v)!=int or v<0 for v in m.values())
           for m in (old,new)):return False
    return 0<new["actions"] and old!=new and all(new[k]<=old[k] for k in DIMS)


def inspect_trials(folder):
    import measure,receipts
    cycles=read(folder/"cycles.json")
    observations,refs=receipts.validate(cycles)
    need(receipts.controls(cycles)==16,"Missing negative controls")
    data=read(folder/"timing.json")
    cost,times=measure.assess(data)
    need(all(lower(pair["old"],pair["new"]) for pair in cost.values()),"Cost regression")
    need(measure.performance(times),"Wait time regression")
    return dict(cycles=digest(cycles),benchmark=digest(data),cost=cost,wait=times,observations=observations,
                references=refs)


def roles(root=ROOT):
    # Job names belong to a round. Required evidence and separation of roles do not.
    from agent import jobs, independent, worker_id
    items,_=jobs(root)
    names=read(root/"Work/project.json")["required_jobs"]
    need(all(name in items for name in names),"Missing required role")
    def assigned(files,mode):
        matches=[name for name in names if items[name]["assigned"]["mode"]==mode and
                 items[name]["state"]=="reviewed" and files<=set(items[name]["returned"]["evidence"])]
        need(len(matches)==1,"Missing or ambiguous independent assignment")
        return matches[0]
    # Require actual, non-overlapping 4.0 submissions and a separate reader.
    result=[assigned({"ops/flow.py","tests/test_range40.py"},"change"),
            assigned({"promotion/agency.py","tests/test_agency40.py"},"change"),
            assigned({"promotion/measure.py","promotion/receipts.py","tests/test_pair40.py"},"change"),
            assigned({"tests/sealed40.json"},"change"),
            assigned({"README.md","Wiki/index.html","Wiki/trial40.json"},"query"),
            assigned({"ops/flow.py","promotion/agency.py","journey/host40.js"},"query")]
    independent(items,result[:4],result[4:])
    workers=[worker_id(items[n]["assigned"]["worker"]) for n in result]
    need(len(set(result))==len(set(workers))==6,"Assignments not independent")
    return {k:items[k]["revision"] for k in result}


def describe(previous,folder):
    old,old_run=identify(previous)
    new,new_run=identify(ROOT)
    need(old!=new,"Same input")
    evidence=inspect_trials(folder)
    packet=read(folder/"contracts.json")
    bound=agency.bundle_digest()
    evidence.update(agency=agency.check(packet,old,new,bound),materials=bound,contracts=digest(packet))
    extra=agency.executions()
    need(not set(extra).intersection(evidence["references"]),"Repeated installation event")
    evidence["references"].extend(extra)
    images=[]
    for name in FILES:
        raw=(folder/name).read_bytes()
        need(raw.startswith(b"\x89PNG") and len(raw)>1024,"Missing screen")
        images.append(sha(raw))
    need(len(set(images))==len(FILES),"Duplicate comparison screen")
    return dict(schema="local-round-1",baseline=old,revision=new,old_run=old_run,new_run=new_run,
                task=TASK,images=images,roles=roles(),**evidence)


def comparison(previous,folder,user,pin):
    raw=read(folder/"round.json")
    need(valid(pin) and digest(raw)==pin,"Unreviewed round manifest")
    spec=describe(previous,folder)
    need(canonical(raw)==canonical(spec),"Input or evidence differs from reviewed round")
    return bind(spec["baseline"],spec["revision"],spec["old_run"],pin,
                digest(spec["images"]),digest(TASK),user)


def ensure_distinct(spec,previous):
    for record in previous:
        if record["revision"]==spec["revision"]:
            need(record["manifest"]==digest(spec),"Changed round, same revision")
        else:
            need(not set(record["references"]).intersection(spec["references"]),"Previous execution reused")


def remember(keypath,key,spec):
    # One host registry shared by successive isolated checkouts.
    from records import exclusive
    folder=keypath.parent/"round-history"
    folder.mkdir(exist_ok=True)
    with exclusive(folder,"selection"):
        prior=[]
        for path in folder.glob("*.json"):
            item=read(path)
            need(hmac.compare_digest(item["mac"],signed(key,item["record"])),"Invalid previous round")
            prior.append(item["record"])
        ensure_distinct(spec,prior)
        path=folder/(spec["revision"]+".json")
        if not path.exists():
            record=dict(manifest=digest(spec),revision=spec["revision"],references=spec["references"])
            save(path,dict(record=record,mac=signed(key,record)))


def bind(old,new,old_run,new_run,views,task,user):
    fields=dict(baseline=old,revision=new,baselineEvidence=old_run,revisionEvidence=new_run,
                views=views,task=task,user=user)
    need(all(valid(x) for x in fields.values()) and old!=new,"Incomplete comparison")
    return fields


def confirmed(expected,rows):
    if type(rows)!=list or len(rows)!=1 or type(rows[0])!=dict:return False
    row=rows[0]
    return (set(row)=={"comparison","origin","answer","message","reason"}
            and row["comparison"]==expected and row["origin"]=="direct"
            and row["answer"]==ANSWERS[0] and valid(row["message"]) and type(row["reason"]) is str)


def decide(signals,pair,rows):
    machine=(set(signals)==set(SIGNALS) and all(v is True for v in signals.values()))
    personal=confirmed(pair,rows)
    return dict(machine=machine,understanding="decreased" if personal else "unconfirmed",
                promotion="eligible" if machine and personal else "held",project_adoption=False)


def signed(key,value):
    need(len(key)==32,"Invalid local host credential")
    return hmac.new(key,canonical(value),"sha256").hexdigest()


def verify_reply(key,pair,packet):
    need(set(packet)=={"entry","mac"} and hmac.compare_digest(packet["mac"],signed(key,packet["entry"])),
         "Untrusted host event")
    row=packet["entry"]
    need(row["origin"]=="direct" and row["answer"] in ANSWERS and row["comparison"]==pair
         and valid(row["message"]) and type(row["reason"]) is str,"Unbound user reply")
    return row


def flow(directory,action):
    p=subprocess.run([sys.executable,"-B","ops/flow.py",action],cwd=directory,encoding="utf8",
                     timeout=120,capture_output=True,check=True)
    return json.loads(p.stdout)


def identify(root):
    state=flow(root,"check")
    proof=flow(root,"proof")
    need(state["snapshot"]==proof["snapshot"] and state["status"]=="verified","Stale inputs")
    return state["snapshot"],digest([state,proof["sha256"],sha((root/"README.md").read_bytes()),
                                     sha((root/"Wiki/objects.html").read_bytes())])


def certify(pair):
    command=[sys.executable,"-B","journey/certify.py","--expect-snapshot",pair["revision"]]
    p=subprocess.run(command,cwd=ROOT,check=True,capture_output=True,encoding="utf8",timeout=1200)
    result=json.loads(p.stdout)
    need(result["snapshot"]==pair["revision"] and result["status"]=="local_replay_verified"
         and result["expected_snapshot_checked"] is True and result["cases"]==236
         and result["allowed"]==18 and result["denied"]==10 and result["negative_controls"]==38,
         "Incomplete public replay")
    return result


def run_gate(action,old,folder,user,keyfile,pin):
    keypath=keyfile.resolve(strict=True)
    need(not keypath.is_relative_to(ROOT) and not keypath.is_relative_to(folder.resolve()),
         "Host credential must stay outside evidence and project")
    key=keypath.read_bytes()
    pair=comparison(old,folder,user,pin)
    lane=STORE / digest([pair["revision"],user])
    ticket=lane/"verified.json"
    issued=lane/"shown.json"
    reply=lane/"reply.json"
    if action=="qualify" and not ticket.exists():
        report=certify(pair)
        need(pair==comparison(old,folder,user,pin),"Input or screen changed")
        lane.mkdir(parents=True,exist_ok=True)
        timing=read(folder/"timing.json")
        independent=inspect_trials(folder)
        plan=read(ROOT/"Work/project.json")
        proof=flow(ROOT,"proof")
        signals=dict(strength=report["cases"]==236 and report["negative_controls"]==38,
                     freedom=report["allowed"]==18 and report["denied"]==10,
                     sameTask=timing["task"]=="review-window" and len(independent["observations"])==8,
                     lowerCost=all(lower(p["old"],p["new"]) for p in independent["cost"].values()),
                     waitTime=measure.performance(independent["wait"]),
                     dependencies=report["scope_test"]=="all_required",
                     distortion=report["cost_checks"]=="verified",
                     history=report["history_checks"]=="verified",
                     repeatable=report["snapshot"]==proof["snapshot"]==pair["revision"],
                     noRegressions=report["status"]=="local_replay_verified",
                     reader=set(roles())<=set(plan["required_jobs"]),
                     **agency.check(read(folder/"contracts.json"),pair["baseline"],pair["revision"],
                                    agency.bundle_digest()))
        need(decide(signals,pair,[])["machine"],"Incomplete machine checks")
        fact=dict(comparison=pair,certification=report,signals=signals)
        spec=read(folder/"round.json")
        need(digest(spec)==pin,"Changed receipt")
        remember(keypath,key,spec)
        save(ticket,dict(fact=fact,mac=signed(key,fact)))
    stamped=read(ticket)
    fact=stamped["fact"]
    need(hmac.compare_digest(stamped["mac"],signed(key,fact)) and pair==fact["comparison"],
         "Changed comparison or host")
    notice=dict(comparison=pair,question=QUESTION,answers=list(ANSWERS))
    if action=="present":
        if issued.exists():
            return dict(request=False,reason="이미 제시한 후보입니다.",id=digest(pair))
        save(issued,notice)
        return dict(request=True,id=digest(pair),task=TASK,question=QUESTION,answers=ANSWERS)
    if issued.exists():need(read(issued)==notice,"Different question or comparison")
    if action=="receive":
        need(issued.is_file() and not reply.exists(),"Unrequested or duplicate reply")
        record=read(folder/"host-reply.json")
        verify_reply(key,pair,record)
        save(reply,record)
    rows=[]
    if reply.exists():
        need(issued.is_file(),"No question for this reply")
        rows=[verify_reply(key,pair,read(reply))]
    result=decide(fact["signals"],pair,rows)
    selected=lane/"selection.json"
    if action=="select" or selected.exists():
        need(result["promotion"]=="eligible","승격 보류 · 현재 후보에 사용자의 직접적인 감소 확인이 필요합니다.")
        value=dict(comparison=pair,receipt=sha(reply.read_bytes()),adoption=False)
        seal=dict(selection=value,mac=signed(key,value))
        if selected.exists():
            need(canonical(read(selected))==canonical(seal),"Changed selection or reply")
        elif action=="select":
            save(selected,seal)
    result.update(id=digest(pair),selected=selected.is_file() and result["promotion"]=="eligible",
                  certification=fact["certification"])
    return result


def exercise():
    # Entirely in memory. No key, answer or approval is written by this test.
    import secrets
    key=secrets.token_bytes(32)
    pair=bind(*(digest(i) for i in range(7)))
    direct=dict(comparison=pair,origin="direct",answer=ANSWERS[0],message=digest("test-only"),reason="")
    flags=dict.fromkeys(SIGNALS,True)
    need(decide(flags,pair,[direct])["promotion"]=="eligible","Reject-all gate")
    cases=[[],[direct,direct],[{}]]+[[dict(direct,origin=o)] for o in ["proxy","simulation","automatic"]]
    cases+=[[dict(direct,answer=a)] for a in ANSWERS[1:]+("",None,True)]
    cases+=[[dict(direct,comparison={**pair,k:digest("other")})] for k in pair]
    cases+=[[dict(direct,message="")]]
    for rows in cases:
        need(decide(flags,pair,rows)["promotion"]=="held","Unconfirmed response")
    for signal in SIGNALS:
        for value in (False,None,1):
            need(decide({**flags,signal:value},pair,[direct])["promotion"]=="held","Lost machine gate")
        need(decide({k:v for k,v in flags.items() if k!=signal},pair,[direct])["promotion"]=="held",
             "Missing condition")
    packet=dict(entry=direct,mac=signed(key,direct))
    need(verify_reply(key,pair,packet)==direct,"Valid host event rejected")
    for k,p in [(key,{**packet,"entry":dict(direct,reason="altered")}),(secrets.token_bytes(32),packet)]:
        try:verify_reply(k,pair,p)
        except ValueError:pass
        else:raise ValueError("Untrusted message")
    m=dict(actions=1,lines=20,input=3,scroll=0,setup=0,retries=0)
    short=dict(m,lines=1)
    need(lower(m,short) and not lower(m,m),"One-command cost or zero improvement")
    for k in m:
        need(not lower(m,{**short,k:m[k]+1}),"Hidden effort")
    need(not lower(m,dict.fromkeys(m,0)),"Missing command")
    for slow in (1,2):
        try:measure.performance([dict(old=100000000,new=10000000000 if i<slow else 90000000) for i in range(10)])
        except ValueError:pass
        else:raise ValueError("Unbounded wait")
    try:ensure_distinct(dict(references=["repeat"],revision="later"),[dict(references=["repeat"],revision="first")])
    except ValueError:pass
    else:raise ValueError("Cross-round reuse")
    return dict(responses_blocked=len(cases),machine_blocked=len(SIGNALS)*4,synthetic=True,adoption=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["prepare","exercise","qualify","present","receive","status","select"])
    p.add_argument("--baseline",type=Path)
    p.add_argument("--evidence",type=Path)
    p.add_argument("--user")
    p.add_argument("--round-pin")
    p.add_argument("--host-key",type=Path)
    args=p.parse_args()
    if args.action=="exercise":return exercise()
    if args.action=="prepare":
        need(args.baseline and args.evidence,"Missing folder")
        spec=describe(args.baseline.resolve(),args.evidence.resolve())
        save(args.evidence/"round.json",spec)
        return dict(round_pin=digest(spec),selection=False)
    need(args.baseline and args.evidence and args.host_key and valid(args.user),
         "Provide --baseline, --evidence, --user digest, --host-key")
    return run_gate(args.action,args.baseline.resolve(),args.evidence.resolve(),args.user,args.host_key,args.round_pin)


if __name__=="__main__":
    try:print(json.dumps(main(),ensure_ascii=False))
    except (OSError,KeyError,TypeError,ValueError,IndexError,AttributeError,subprocess.SubprocessError) as exc:
        sys.exit("승격 보류 · "+str(exc))
