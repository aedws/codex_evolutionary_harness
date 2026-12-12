"""A paired CLI task. Work only on a newly created disposable example."""
from pathlib import Path
import hashlib
import json
import os
import statistics
import subprocess
import sys
import time
import unicodedata

ROOT=Path(__file__).resolve().parents[1]
FILES=("Build/export.py","Tools/check.py")
WIDTHS=(80,100,120)
CAP_NS=5_000_000_000


def need(ok,why):
    if not ok:raise ValueError(why)


def metrics(path,task,width):
    lines=scroll=0
    for step in task:
        count=0
        for line in step["out"].splitlines():
            need(line.isprintable(),"Hidden controls")
            length=sum(2 if unicodedata.east_asian_width(c) in "WF" else 1
                       for c in line if not unicodedata.combining(c))
            count+=max(1,(length+width-1)//width)
        lines+=count
        scroll+=(count-1)//30
    # The common project variable is one extra setup step. Cold setup is shared on the exact same installed copy. The full separate
    # installation and recovery traces are verified in the round dossier.
    return dict(actions=len(task),lines=lines,input=sum(len(x["cmd"]) for x in task),
                scroll=scroll,setup=len(path)+1,retries=sum(int(x["retry"]) for x in task))


def performance(samples):
    need(len(samples)==10,"Need ten alternating paired attempts")
    times=[]
    for side in ("old","new"):
        xs=[x[side] for x in samples]
        need(all(type(n) is int and 0<n<=CAP_NS for n in xs),"Missing or slow attempt")
        times.append([statistics.median(xs),sorted(xs)[8]])
    return all(b<=a for a,b in zip(*times))


def assess(data):
    need(data["widths"]==list(WIDTHS) and data["ceiling_ns"]==CAP_NS and
         data["task"]=="two-files" and len(data["pairs"])==10,"Changed task")
    path=data["project"]
    import re
    need(re.fullmatch(r"\.\./[A-Za-z0-9_-]+/Names",path),"Invalid project alias")
    command="py -3.12 -B journey/cli.py now MOD --project $Project"
    extra="git -C $Project diff --name-only"
    setup=data["setup"]
    need([x["cmd"] for x in setup]==["py -3.12 -B journey/names.py --create "+path[:-6],
         "git -C "+path+" init --quiet --template=", "git -C "+path+" add -- "+" ".join(FILES)]
         and all(x["code"]==0 and x["ns"]>0 for x in setup),"Preparation not recorded")
    hashes=data["hashes"]
    need(set(hashes)==set(FILES) and all(len(v)==2 and v[0]!=v[1] and
         all(re.fullmatch('[a-f0-9]{64}',h) for h in v) for v in hashes.values()),"Incorrect inputs")
    timings=[]
    screens={}
    for i,pair in enumerate(data["pairs"]):
        order=["old","new"] if i%2==0 else ["new","old"]
        need(pair["order"]==order,"Order changed")
        elapsed={}
        for side in order:
            steps=pair[side]
            need([x["cmd"] for x in steps]==([command,extra] if side=="old" else [command])
                 and [x["code"] for x in steps]==([1,0] if side=="old" else [1])
                 and all(type(x["ns"]) is int and x["ns"]>0 and x["retry"] is False for x in steps),
                 "Task or retry differs")
            now=steps[0]["out"]
            need(all(x in now for x in ["인도 보류","다음","검토","다시 검사","오류",FILES[0],
                       *(h[:12] for h in hashes[FILES[0]])]),"Incomplete result")
            if side=="old":
                need(FILES[1] not in now and steps[1]["out"].splitlines()==list(FILES),"Unnecessary command")
            else:
                need(all(x in now for x in ["2건",FILES[1],*(h[:12] for h in hashes[FILES[1]])]),"Missing checker")
            output=[x["out"] for x in steps]
            need(screens.setdefault(side,output)==output,"Unstable output")
            elapsed[side]=sum(x["ns"] for x in steps)
        timings.append(elapsed)
    cost={str(w):{s:metrics(setup,data["pairs"][0][s],w) for s in ("old","new")} for w in WIDTHS}
    return cost,timings


def collect(baseline,work,output):
    need(not work.exists() and work.parent==ROOT.parent==baseline.parent and not output.exists(),
         "Use a new sibling example and a new receipt")
    rel="../"+work.name
    active=rel+"/Names"
    p=work/"Names"
    env={k:v for k,v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL=os.devnull)
    def launch(cwd,cmd,expected=0):
        start=time.perf_counter_ns()
        argv=[str(p.resolve()) if x=="$Project" else x for x in cmd.split()]
        proc=subprocess.run(argv,cwd=cwd,env=env,timeout=150,capture_output=True,encoding="utf8")
        ns=time.perf_counter_ns()-start
        need(proc.returncode==expected,cmd+" failed "+proc.stderr[-200:])
        return dict(cmd=cmd,out=proc.stdout.strip(),ns=ns,code=proc.returncode,retry=False)
    setup=[launch(ROOT,"py -3.12 -B journey/names.py --create "+rel),
           launch(ROOT,"git -C "+active+" init --quiet --template="),
           launch(ROOT,"git -C "+active+" add -- "+" ".join(FILES))]
    saved={k:(p/k).read_bytes() for k in FILES}
    sha=lambda b:hashlib.sha256(b).hexdigest()
    command="py -3.12 -B journey/cli.py now MOD --project $Project"
    pairs=[]
    try:
        for k,raw in saved.items():(p/k).write_bytes(raw+b"\n# independent edit\n")
        hashes={k:[sha(raw),sha((p/k).read_bytes())] for k,raw in saved.items()}
        for i in range(10):
            pair=dict(order=["old","new"] if i%2==0 else ["new","old"])
            for side in pair["order"]:
                cwd=baseline if side=="old" else ROOT
                pair[side]=[launch(cwd,command,1)]
                if side=="old":pair[side].append(launch(cwd,"git -C $Project diff --name-only"))
            pairs.append(pair)
        need(all(sha((p/k).read_bytes())==hashes[k][1] for k in FILES),"Concurrent edit")
    finally:
        for k,raw in saved.items():(p/k).write_bytes(raw)
    need("로컬 인도 가능" in launch(ROOT,command)["out"],"Restoration failed")
    data=dict(task="two-files",widths=list(WIDTHS),ceiling_ns=CAP_NS,setup=setup,hashes=hashes,
              project=active,pairs=pairs)
    with output.open("x",encoding="utf8") as stream:json.dump(data,stream,ensure_ascii=False,indent=2)
    cost,t=assess(data)
    print(cost)
    for key in ("old","new"):
        xs=sorted(i[key]/1e6 for i in t)
        print(key,statistics.median(xs),xs[8],max(xs))
    need(performance(t),"Timing regression")


if __name__=="__main__":
    collect(*(Path(x).resolve() for x in sys.argv[1:4]))
