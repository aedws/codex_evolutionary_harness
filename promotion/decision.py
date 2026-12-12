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
STORE=ROOT/".local"/"qualification"
BASE="82824556ed0250f5637163c78595284b211a82843250365370b09e72a740207e"
TASK="마지막 검사 뒤 파일이 바뀐 경우 하네스의 용도, 지금 믿을 결과, 다음 행동 확인"
QUESTION="이전판보다 하네스의 용도와 다음 행동을 이해하는 데 드는 노력이 어떻게 달라졌나요?"
ANSWERS=("줄었음","비슷함","늘었음","판단 어려움")
FILES=("before.png","after.png","commands.png","nodes.png")
SIGNALS=("strength","freedom","sameTask","lowerCost","waitTime","dependencies","distortion",
         "history","repeatable","noRegressions","reader")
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


def performance(timing):
    need(timing["task"]=="last-check-validity" and timing["rounds"]==len(timing["ns"])==10,
         "Ten alternate pairs required")
    stats=[]
    for key in ("old","new"):
        durations=[row[key] for row in timing["ns"]]
        need(all(type(x)==int and x>0 for x in durations),"Invalid elapsed time")
        stats.append([statistics.median(durations),sorted(durations)[8]])
    return all(b<=a for a,b in zip(*stats))


def inspect_trials(folder):
    data=read(folder/"data/report.json")
    edit=read(folder/"editor/report.json")
    trial=read(folder/"benchmark/timing.json")
    screens=read(folder/"benchmark/screens.json")
    story=read(ROOT/"Wiki/change.json")
    need(story["screen"]==screens["changednew"] and story["last"]==screens["reviewednew"],
         "Comparison must use the displayed answers")
    old=json.loads(screens["changedold"])
    need(old["delivery"]=="blocked" and old["stage"]=="review" and old["next"]["action"]=="review"
         and old["next"]["state"]=="changed" and old["human"]=="pending","Wrong baseline task")
    sys.path.insert(0,str(ROOT/"journey"))
    from boundary import measure
    from now import changed
    need(story["screen"]==changed(story["file"],story["before"],story["after"]),"Partial answer")
    for k,action in (("old","diagnose"),("new","now")):
        cmd="py -3.12 -B journey/cli.py "+action+" MOD --project ../Project"
        metric=dict(**measure([(cmd,screens["changed"+k])]),setup=0,retries=0)
        need(metric==trial["cost"][k],"Changed effort accounting")
        d,e=data[k],edit[k]
        need(d["installation"]==e["install"] and d["installation"]==read(ROOT/"installation.json")["sha256"],
             "Wrong installation")
        phases=d["phases"]
        need([v["phase"] for v in phases]==["initial","changed","reviewed","missing_map","restored"]
             and [v["ready"]["delivery"] for v in phases]==["eligible_local","blocked","eligible_local",
                 "blocked","eligible_local"] and all(v["test"]=="EXPORT_OK" for v in phases)
             and d["recovery"]["wrong_head"]=="blocked" and valid(d["recovery"]["runs"]),
             "Export or recovery unavailable")
        need([v["source"] for v in phases]==[story["before"]]+[story["after"]]*4
             and all(v["checker"]==story["checker"] and v["cases"]==story["cases"] for v in phases),
             "Different source, test or cases")
        recovery=e["recovery"]
        need(recovery["original"]==recovery["restored"] and valid(recovery["original"])
             and recovery["missing"]=="blocked" and recovery["ready"]=="eligible_local"
             and e["changed"]["stage"]=="review" and e["changed"]["check"]=="EDITOR_OK"
             and e["changed"]["ready"]==e["changed"]["diagnose"]=="blocked","Editor or recovery unavailable")
        for a,b in [(e["before"],e["after"]),(d["initial"],d["final"])]:
            for field in ("head","snapshot","proof","review"):
                need(valid(a[field]) and valid(b[field]) and a[field]!=b[field],"Reused execution evidence")
        answers=[v["result"] for v in e["cases"]]
        need(answers==[["초안","restored"],["교정","restored"],["완료","unknown"],["완료","empty"],
                       ["완료","mismatch"],["","restored"]],"History semantics changed")
    need(edit["old"]["cases"]==edit["new"]["cases"] and edit["old"]["tests"]==edit["new"]["tests"]
         and all(edit["old"][k]["source"]==edit["new"][k]["source"] for k in ("before","after")),
         "Editor cases are not comparable")
    previous=screens["changedprevious"]
    need(all(k in previous for k in ("인도 보류",story["before"][:12],story["after"][:12],"독립 검토","다시 검사")),
         "Missing prior candidate comparison")
    prior=dict(**measure([(cmd,previous)]),setup=0,retries=0)
    need(prior==trial["cost"]["previous"] and lower(prior,trial["cost"]["new"]),
         "Previous version's answer lost or no improvement")
    observed=read(ROOT/"Wiki/history.json")
    need(observed["report"]==edit and sha((folder/"editor/report.json").read_bytes())==observed["report_sha256"]
         and observed["paths"]==2 and observed["blocked"]==3,"Mismatched history")
    need(sha((folder/"data/report.json").read_bytes())=="b946773d52af982467e71bcf26cb48681076df66d2b98aa2170eb53cd1f5c8d7",
         "Cross-project evidence differs from the reviewed execution")
    need(performance(trial) and lower(trial["cost"]["old"],trial["cost"]["new"]),"Cost regression")
    return digest([data,edit,trial,screens])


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


def comparison(previous,folder,user):
    old,old_run=identify(previous)
    new,new_run=identify(ROOT)
    need(old==BASE,"Wrong baseline")
    evidence=inspect_trials(folder)
    images=[]
    for name in FILES:
        raw=(folder/name).read_bytes()
        need(raw.startswith(b"\x89PNG") and len(raw)>1024,"Missing screen")
        images.append(sha(raw))
    need(len(set(images))==len(FILES),"Duplicate comparison screen")
    return bind(old,new,old_run,digest([new_run,evidence]),digest(images),digest(TASK),user)


def certify(pair):
    command=[sys.executable,"-B","journey/certify.py","--expect-snapshot",pair["revision"]]
    p=subprocess.run(command,cwd=ROOT,check=True,capture_output=True,encoding="utf8",timeout=1200)
    result=json.loads(p.stdout)
    need(result["snapshot"]==pair["revision"] and result["status"]=="local_replay_verified"
         and result["expected_snapshot_checked"] is True and result["cases"]==236
         and result["allowed"]==18 and result["denied"]==10 and result["negative_controls"]==38,
         "Incomplete public replay")
    return result


def run_gate(action,old,folder,user,keyfile):
    keypath=keyfile.resolve(strict=True)
    need(not keypath.is_relative_to(ROOT) and not keypath.is_relative_to(folder.resolve()),
         "Host credential must stay outside evidence and project")
    key=keypath.read_bytes()
    pair=comparison(old,folder,user)
    lane=STORE / digest([pair["revision"],user])
    ticket=lane/"verified.json"
    issued=lane/"shown.json"
    reply=lane/"reply.json"
    if action=="qualify" and not ticket.exists():
        report=certify(pair)
        need(pair==comparison(old,folder,user),"Input or screen changed")
        lane.mkdir(parents=True,exist_ok=True)
        timing=read(folder/"benchmark/timing.json")
        independent=inspect_trials(folder)
        plan=read(ROOT/"Work/project.json")
        proof=flow(ROOT,"proof")
        signals=dict(strength=report["cases"]==236 and report["negative_controls"]==38,
                     freedom=report["allowed"]==18 and report["denied"]==10,
                     sameTask=timing["task"]=="last-check-validity" and bool(independent),
                     lowerCost=lower(timing["cost"]["old"],timing["cost"]["new"]),
                     waitTime=performance(timing),
                     dependencies=report["scope_test"]=="all_required",
                     distortion=report["cost_checks"]=="verified",
                     history=report["history_checks"]=="verified",
                     repeatable=report["snapshot"]==proof["snapshot"]==pair["revision"],
                     noRegressions=report["status"]=="local_replay_verified",
                     reader={"READ32","AUDIT32","DATA32","EDIT32"}<=set(plan["required_jobs"]))
        need(decide(signals,pair,[])["machine"],"Incomplete machine checks")
        fact=dict(comparison=pair,certification=report,signals=signals)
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
    return dict(responses_blocked=len(cases),machine_blocked=len(SIGNALS)*4,synthetic=True,adoption=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["exercise","qualify","present","receive","status","select"])
    p.add_argument("--baseline",type=Path)
    p.add_argument("--evidence",type=Path)
    p.add_argument("--user")
    p.add_argument("--host-key",type=Path)
    args=p.parse_args()
    if args.action=="exercise":return exercise()
    need(args.baseline and args.evidence and args.host_key and valid(args.user),
         "Provide --baseline, --evidence, --user digest, --host-key")
    return run_gate(args.action,args.baseline.resolve(),args.evidence.resolve(),args.user,args.host_key)


if __name__=="__main__":
    try:print(json.dumps(main(),ensure_ascii=False))
    except (OSError,KeyError,TypeError,ValueError,subprocess.SubprocessError) as exc:
        sys.exit("승격 보류 · "+str(exc))
