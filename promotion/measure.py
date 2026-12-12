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


OLD="c803fd3ff7560a3413c492553fa04978fe40dd609f903855a78aeabe09a7a93c"
NEW=json.loads((ROOT/"installation.json").read_bytes())["sha256"]
COMMAND="py -3.12 -B journey/cli.py now MOD --project $Project"
# Independent fallback using public local records, with the same two SHA-256 prefixes.
FALLBACK="""from pathlib import Path;import json,hashlib,sys;p=Path(sys.argv[1]);a=json.loads((p/'Work/runs.jsonl').read_bytes().splitlines()[-2])['data']['inputs'];a.update(json.loads((p/'Work/policy.json').read_bytes())['verifiers']);b={k:hashlib.sha256((p/k).read_bytes()).hexdigest() for k in a if (p/k).is_file()};[print(k,a[k][:12],b[k][:12]) for k in sorted(b) if b[k]!=a[k]]"""
EXTRA='py -3.12 -B -c "'+FALLBACK+'" $Project'
BOOT="py -3.12 -B .ops/flow.py bootstrap exercise"


def assess(data):
    import re
    need(data["widths"]==list(WIDTHS) and data["ceiling_ns"]==CAP_NS and
         data["task"]=="review-window" and len(data["pairs"])==10,"Changed task")
    path=data["project"]
    need(re.fullmatch(r"[A-Za-z0-9_-]+",path),"Invalid project alias")
    setup=data["setup"]
    for side,pin in (("old",OLD),("new",NEW)):
        prep=setup[side]
        need([x["cmd"] for x in prep]==["py -3.12 -B journey/names.py --create ../"+path+side,BOOT]
             and all(x["code"]==0 and x["ns"]>0 and x["retry"] is False for x in prep)
             and json.loads(prep[1]["out"])["release"]["sha256"]==pin and NEW!=OLD,"Preparation differs")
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
            need([x["cmd"] for x in steps]==([COMMAND,EXTRA] if side=="old" else [COMMAND])
                 and [x["code"] for x in steps]==([1,0] if side=="old" else [1])
                 and all(type(x["ns"]) is int and x["ns"]>0 and x["retry"] is False for x in steps),
                 "Task or retry differs")
            now=steps[0]["out"]
            need("인도 보류" in now and "다음" in now and "검토" in now,"Incomplete result")
            if side=="old":
                need(all(k not in now for k in FILES) and steps[1]["out"].splitlines()==[
                    " ".join([k,*[h[:12] for h in hashes[k]]]) for k in FILES],"Different manual comparison")
            else:
                need("2건" in now and "다시 검사" in now and "오류" in now and "독립 검토" in now and
                     all(f"{k}  {a[:12]} → {b[:12]}" in now for k,(a,b) in hashes.items()),"Incomplete evidence")
            output=[x["out"] for x in steps]
            need(screens.setdefault(side,output)==output,"Unstable output")
            elapsed[side]=sum(x["ns"] for x in steps)
        timings.append(elapsed)
    return {str(w):{s:metrics(setup[s],data["pairs"][0][s],w) for s in ("old","new")} for w in WIDTHS},timings


def collect(baseline,work,output):
    need(not work.exists() and work.parent==ROOT.parent==baseline.parent and not output.exists(),"New sibling required")
    tools={"old":baseline,"new":ROOT}
    projects={s:work.with_name(work.name+s)/"Names" for s in tools}
    setup={}
    def launch(side,cwd,cmd,expected=0):
        start=time.perf_counter_ns()
        argv=["py","-3.12","-B","-c",FALLBACK,"$Project"] if cmd==EXTRA else cmd.split()
        argv=[str(projects[side]) if x=="$Project" else x for x in argv]
        proc=subprocess.run(argv,cwd=cwd,timeout=150,capture_output=True,encoding="utf8")
        ns=time.perf_counter_ns()-start
        need(proc.returncode==expected,cmd+" failed "+proc.stderr[-200:])
        return dict(cmd=cmd,out=proc.stdout.strip(),ns=ns,code=proc.returncode,retry=False)
    sha=lambda b:hashlib.sha256(b).hexdigest()
    hashes={}
    for side,folder in projects.items():
        setup[side]=[launch(side,tools[side],"py -3.12 -B journey/names.py --create ../"+work.name+side)]
        for k in FILES:
            raw=(folder/k).read_bytes()
            (folder/k).write_bytes(raw+b"\n# independent edit\n")
            pair=[sha(raw),sha((folder/k).read_bytes())]
            need(hashes.setdefault(k,pair)==pair,"Different change")
        setup[side].append(launch(side,folder,BOOT))
    pairs=[]
    for i in range(10):
        pair=dict(order=["old","new"] if i%2==0 else ["new","old"])
        for side in pair["order"]:
            pair[side]=[launch(side,tools[side],COMMAND,1)]
            if side=="old":pair[side].append(launch(side,tools[side],EXTRA))
        pairs.append(pair)
    need(all(sha((p/k).read_bytes())==hashes[k][1] for k in FILES for p in projects.values()),"Concurrent edit")
    data=dict(task="review-window",widths=list(WIDTHS),ceiling_ns=CAP_NS,setup=setup,hashes=hashes,
              project=work.name,pairs=pairs)
    with output.open("x",encoding="utf8") as stream:json.dump(data,stream,ensure_ascii=False,indent=2)
    cost,t=assess(data)
    print(cost)
    for key in ("old","new"):
        xs=sorted(i[key]/1e6 for i in t)
        print(key,statistics.median(xs),xs[8],max(xs))
    need(performance(t),"Timing regression")


if __name__=="__main__":
    collect(*(Path(x).resolve() for x in sys.argv[1:4]))
