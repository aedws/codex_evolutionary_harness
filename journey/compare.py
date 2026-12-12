"""Compare the same non-game edit with explicit review and a local delivery gate.

All writes go to a new, disposable experiment directory. Approvals never run
automatically. With no arguments, repeat the product checks and display the
published observations, without claiming to repeat someone else's review.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from difflib import unified_diff

ROOT=Path(__file__).resolve().parents[1]
SOURCE="Build/port.py"
TEST="Tools/check.py"
CASES="Wiki/results.json"
TEXT="def safe(closed):\n    return bool(closed) and all(closed)\n"
EDITS=[TEXT,TEXT.replace("all(","any("),TEXT.replace("bool(closed)","len(closed) > 0")]
CHECK="py -3.12 -B Tools/check.py"


def need(ok,why):
    if not ok:raise ValueError(why)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def get(path):
    return json.loads(path.read_bytes())


def save(path,data):
    with path.open("x",encoding="utf8",newline="\n") as f:
        json.dump(data,f,indent=2,ensure_ascii=False)
        f.write("\n")


def run(root,args,code=0):
    p=subprocess.run([sys.executable,"-B","-X","utf8",*args],cwd=root,capture_output=True,
                     timeout=150,encoding="utf8")
    need(p.returncode==code,(p.stderr+p.stdout)[-320:])
    return p.stdout,p.stderr


def flow(root,*args):
    return json.loads(run(root,[".ops/flow.py",*args])[0])


def independent(root,job):
    jobs=[json.loads(x) for x in (root/"Work/agents.jsonl").read_bytes().splitlines()]
    rows=[r for r in jobs if r["data"].get("job")==job]
    need([r["kind"] for r in rows]==["assigned","received","returned","reviewed"],"Complete independent review "+job)
    need(rows[-2]["data"]["evidence"]["Work/review.json"]==sha(root/"Work/review.json"),"Stale review")
    return rows[-1]["hash"]


def manual(root,idx):
    need((root/SOURCE).read_text("utf8")==EDITS[idx],"Different input")
    out,err=run(root,[TEST],1 if idx==1 else 0)
    line=err.strip().splitlines()[-1] if idx==1 else out.strip()
    need(line==("ValueError: Recorded result differs" if idx==1 else "PORT_OK"),"Check output changed")
    return dict(command=CHECK,source=sha(root/SOURCE),checker=sha(root/TEST),cases=sha(root/CASES),
                result=line,exit=1 if idx==1 else 0)


def pair(a,b,idx):
    for n in (SOURCE,TEST,CASES):need(sha(a/n)==sha(b/n),"Different inputs "+n)
    r=manual(a,idx)
    save(a/("check-"+str(idx)+".json"),r)
    return r


def deliver(root,job,product):
    reviewed=independent(root,job)
    flow(root,"seal",flow(root,"plan")["digest"])
    execution=flow(root,"run")
    decision=flow(root,"ready")
    proof=flow(root,"proof")
    events=[json.loads(x) for x in (root/"Work/runs.jsonl").read_bytes().splitlines()]
    evidence=events[-1]["data"]["results"]["TEST"]
    need(execution["snapshot"]==decision["snapshot"]==proof["snapshot"]
         and decision["delivery"]=="eligible_local" and decision["human"]=="pending"
         and events[-2]["data"]["inputs"][SOURCE]==product["source"]
         and evidence["code"]==product["exit"]==0 and evidence["output"].strip()==product["result"],
         "Inconsistent execution")
    return dict(review=reviewed,run=events[-1]["hash"],snapshot=decision["snapshot"],
                delivery=decision["delivery"],human=decision["human"],proof=proof["sha256"],
                output=evidence["output"].strip(),source=product["source"])


def blocked(root):
    p=subprocess.run([sys.executable,"-B","-X","utf8",".ops/flow.py","ready"],cwd=root,
                     timeout=100,encoding="utf8",capture_output=True)
    status=json.loads(p.stdout)
    need(p.returncode!=0 and status["delivery"]=="blocked" and status["review"]=="blocked"
         and "Review snapshot stale" in status["reason"],"Stale evidence did not block delivery")
    return {k:status[k] for k in ("review","delivery","reason")}


def setup(where):
    where.mkdir()
    root=where/"managed"
    run(ROOT,["scripts/example.py",str(root)])
    flow(root,"outline")
    flow(root,"draft")
    flow(root,"bootstrap","exercise")
    print("관리 사본에서 READ-1 독립 검토를 마치세요.")


def change(where):
    root=where/"managed"
    other=where/"manual"
    independent(root,"READ-1")
    need(get(root/"Work/access.json")["source"]=="exercise:isolated-offline"
         and get(root/"Work/project.json")["id"]=="PORT" and (root/SOURCE).read_text("utf8")==TEXT,
         "Use only the generated PORT exercise")
    for name in [SOURCE,TEST,CASES,"Work/project.json"]:
        f=root/name
        need(not f.is_symlink() and f.resolve().is_relative_to(root.resolve())
             and f.stat().st_nlink==1,"Unexpected exercise path")
    other.mkdir()
    for name in (SOURCE,TEST,CASES):
        dest=other/name
        dest.parent.mkdir(exist_ok=True)
        shutil.copyfile(root/name,dest)
    initial=pair(other,root,0)
    first=deliver(root,"READ-1",initial)
    for p in [root,other]:(p/SOURCE).write_bytes(EDITS[1].encode())
    old=get(other/"check-0.json")
    diff=list(unified_diff(EDITS[0].splitlines(),(other/SOURCE).read_text("utf8").splitlines(),lineterm=""))
    need(old["source"]!=sha(other/SOURCE) and len(diff)>=2,"Old result reused")
    stale=blocked(root)
    failing=pair(other,root,1)
    need(manual(root,1)==failing,"Fault not caught by both checks")
    for p in [root,other]:(p/SOURCE).write_bytes(EDITS[2].encode())
    fixed=pair(other,root,2)
    pending=blocked(root)
    spec=root/"Work/project.json"
    plan=get(spec)
    need(plan["required_jobs"]==["READ-1"],"Unexpected assignment")
    plan["required_jobs"]=["READ-2"]
    spec.write_bytes((json.dumps(plan,ensure_ascii=False,indent=2)+"\n").encode())
    flow(root,"outline")
    flow(root,"draft")
    flow(root,"bootstrap","exercise")
    save(where/"first.json",dict(initial=initial,first=first,diff=diff,stale=stale,
         changed=failing,fixed=fixed,pending=pending,checks=(root/TEST).read_text("utf8"),
         cases=get(root/CASES),inputs=EDITS,commands=[".ops/flow.py ready",".ops/flow.py bootstrap exercise",
         ".ops/flow.py plan",".ops/flow.py seal",".ops/flow.py run",".ops/flow.py ready",".ops/flow.py proof"]))
    print("두 검사에서 변경 오류 확인. 수정된 관리 사본에서 READ-2 독립 검토를 마치세요.")


def finish(where):
    report=get(where/"first.json")
    report["last"]=deliver(where/"managed","READ-2",report["fixed"])
    verify(report)
    save(where/"observations.json",report)
    print("새 판에 대한 로컬 검사와 증명 완료 · 사람 수락 미확인")


def verify(row):
    need(row["inputs"]==EDITS and row["stale"]["delivery"]==row["pending"]["delivery"]=="blocked"
        and row["stale"]["review"]==row["pending"]["review"]=="blocked","Missing blocked decision")
    for k in ["snapshot","review","run","proof"]:
        need(row["first"][k]!=row["last"][k] and all(len(row[p][k])==64 for p in ["first","last"]),
             "Reused evidence "+k)
    for stage,out in [("first","initial"),("last","fixed")]:
        x=row[stage]
        need(x["delivery"]=="eligible_local" and x["human"]=="pending"
             and x["source"]==row[out]["source"] and x["output"]==row[out]["result"],"Broken claim")
    with tempfile.TemporaryDirectory() as folder:
        p=Path(folder)/"managed"
        run(ROOT,["scripts/example.py",str(p)])
        need((p/TEST).read_text("utf8")==row["checks"] and get(p/CASES)==row["cases"],"Changed fixture")
        for i,key in enumerate(["initial","changed","fixed"]):
            if i: (p/SOURCE).write_bytes(EDITS[i].encode())
            need(manual(p,i)==row[key],"Different product trace")


def replay():
    wiki=ROOT/"Wiki" if (ROOT/"Wiki").is_dir() else ROOT.parent/"Wiki"
    trace=wiki/"observations.json"
    need(sha(trace)=="a2f1e72e9df89937730b16c0fc50a8fc31c07a792ae1695fc0d268a0e4a1b5c2",
         "Published comparison has changed")
    row=get(trace)
    verify(row)
    print("같은 검사로 방금 재현한 결과")
    for label,key in [("최초","initial"),("변경","changed"),("수정","fixed")]:
        print(label,row[key]["source"][:12],row[key]["result"])
    print("기록된 하네스 판정 · 최초",row["first"]["delivery"],"→ 변경",row["stale"]["delivery"],
          "→ 수정 후 검토 전",row["pending"]["delivery"],"→ 새 검토와 검사 후",row["last"]["delivery"])
    print("과거 검토와 승인 권한은 재현하거나 이전하지 않습니다.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step",choices=["start","change","finish"],nargs="?")
    parser.add_argument("folder",type=Path,nargs="?")
    args=parser.parse_args()
    try:
        if not args.step and not args.folder:replay()
        elif args.step and args.folder:{"start":setup,"change":change,"finish":finish}[args.step](args.folder.absolute())
        else:parser.error("Specify a stage and a new exercise folder together")
    except (OSError,KeyError,ValueError,subprocess.SubprocessError) as exc:sys.exit("검증 보류 · "+str(exc))
