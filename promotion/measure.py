"""A paired CLI task. Work only on a newly created disposable example."""
from pathlib import Path
import hashlib
import json
import os
import re
import statistics
import subprocess
import sys
import time
import unicodedata

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"journey"))
from names import RESULT, CHECK, SOURCE
FILES=(SOURCE,"Tools/check.py")
EDIT=b"\n# independent edit\n"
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
    # Two preparation commands per fresh installation and one project variable.
    # The task counts the query only. Setup time remains in the raw trace.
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


OLD="056a070ca429629c71ba9929eba404cef2c709745c34d117ef6e13e2a2c346ac"
NEW=json.loads((ROOT/"installation.json").read_bytes())["sha256"]
# The literal PowerShell input is also the source of the executed argv.
# Both sessions already have one $Project variable. Neither uses an alias.
COMMANDS={"old":"py -3.12 -B journey/cli.py now MOD --project $Project",
          "new":"py -3.12 -B journey/now.py MOD $Project"}
BOOT="py -3.12 -B .ops/flow.py bootstrap exercise"
# For this Names task, bootstrap.evaluate hashes the same atlas on both
# releases. Only the event heads and review snapshots identify distinct runs.
NAMES_BINDING="631d58f62363d815e03681889f2b66743a742b996fb49350de3d86741976dbe6"
PREPARATION="""격리 시연 · 명단을 내보낼 때 이름 양끝의 공백만 지워 주세요.
Unexpected conversion {"name": "  이 하나  ", "city": " 부산 "}
EXPORT_OK {"name": "이 하나", "city": " 부산 "}
도시 칸도 바뀌었나요? 이름 안의 공백과 도시 칸은 그대로 둡니다.
미확인 · 중복 열 이름과 다른 문자 인코딩은 확인하지 않았습니다.
복원한 파일 · Wiki/objects.html"""


def expected_hashes():
    def sha(raw):
        return hashlib.sha256(raw).hexdigest()
    return {key:[sha(raw),sha(raw+EDIT)] for key,raw in
            zip(FILES,(RESULT.encode(),CHECK.encode()),strict=True)}


def check_step(step,cmd,code):
    need(set(step)=={"cmd","out","err","code","ns","retry"} and step["cmd"]==cmd
         and type(step["code"]) is int and step["code"]==code and step["retry"] is False
         and type(step["ns"]) is int and step["ns"]>0 and step["err"]==""
         and type(step["out"]) is str and step["out"].strip(),"Invalid command, result or timing")


def changed_view(changes,action,details=False):
    """Independent oracle for the two edited files, in display order."""
    lines=["인도 보류 · 등록 범위 2건 변경 · 검토 만료, 오류 여부 미확인"]
    for label,(name,(before,after)) in zip(("제품","검사"),changes.items(),strict=True):
        lines.append(f"{label} 수정 · {name}  {before[:12]} → {after[:12]}")
        if details:
            lines.extend(("  이전 "+before,"  현재 "+after))
    lines.append("다음 · "+action)
    if details:
        lines.extend(("등록된 제품·위키·검사와 검토 자료를 비교했습니다. 미등록 파일은 범위 밖입니다.",
                      "경로가 바뀌면 삭제와 추가를 구분합니다. 자동으로 원복하지 않습니다."))
    return "\n".join(lines)


def distinct(pairs):
    need(len(pairs)==len(dict(pairs)),"Duplicate field in bootstrap receipt")
    return dict(pairs)


def assess(data):
    need(set(data)=={"task","widths","ceiling_ns","setup","hashes","project","pairs"} and
         data["widths"]==list(WIDTHS) and all(type(w) is int for w in data["widths"]) and
         type(data["ceiling_ns"]) is int and data["ceiling_ns"]==CAP_NS and
         data["task"]=="review-window" and len(data["pairs"])==10,"Changed task")
    path=data["project"]
    need(re.fullmatch(r"[A-Za-z0-9_-]+",path),"Invalid project alias")
    setup=data["setup"]
    need(set(setup)=={"old","new"} and OLD!=NEW,"Missing pair")
    seen={NAMES_BINDING,OLD,NEW}
    for side,pin in (("old",OLD),("new",NEW)):
        prep=setup[side]
        need(len(prep)==2,"Preparation differs")
        check_step(prep[0],"py -3.12 -B journey/names.py --create ../"+path+side,0)
        check_step(prep[1],BOOT,0)
        info=json.loads(prep[1]["out"],object_pairs_hook=distinct)
        release=info["release"]
        canonical=json.dumps({k:v for k,v in release.items() if k!="sha256"},
                             sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()
        boot=info["bootstrap"]
        need(release["sha256"]==pin==hashlib.sha256(canonical).hexdigest()
             and boot["state"]=="bootstrap_ready" and boot["scope"]=="exercise"
             and prep[0]["out"]==PREPARATION,"Preparation differs")
        need(boot.get("binding")==NAMES_BINDING,"Wrong Names task binding")
        for ref in (boot.get("head"),info.get("review")):
            need(type(ref) is str and re.fullmatch("[0-9a-f]{64}",ref)
                 and ref!="0"*64 and ref not in seen,"Missing or reused preparation")
            seen.add(ref)
    hashes=expected_hashes()
    need(data["hashes"]==hashes,"Incorrect inputs")
    expected=changed_view(hashes,"새 ID로 초기 설정과 독립 검토 후 봉인하고 다시 검사하세요.")
    timings=[]
    for i,pair in enumerate(data["pairs"]):
        order=["old","new"] if i%2==0 else ["new","old"]
        need(set(pair)=={"order","old","new"} and pair["order"]==order,"Order changed")
        elapsed={}
        for side in order:
            steps=pair[side]
            need(len(steps)==1,"Expected one query")
            step=steps[0]
            check_step(step,COMMANDS[side],1)
            need(step["ns"]<=CAP_NS,"Slow query")
            need(step["out"]==expected,"Wrong review status, file revisions or next action")
            elapsed[side]=step["ns"]
        timings.append(elapsed)
    return {str(w):{s:metrics(setup[s],data["pairs"][0][s],w) for s in ("old","new")} for w in WIDTHS},timings


def collect(baseline,work,output):
    need(not work.exists() and work.parent==ROOT.parent==baseline.parent and not output.exists(),"New sibling required")
    need(re.fullmatch(r"[A-Za-z0-9_-]+",work.name) and baseline!=ROOT and
         not any(output.is_relative_to(root) for root in (baseline,ROOT)),"Fresh external paths required")
    tools={"old":baseline,"new":ROOT}
    projects={s:work.with_name(work.name+s)/"Names" for s in tools}
    for side,tool in tools.items():
        need(json.loads((tool/"installation.json").read_bytes())["sha256"]=={"old":OLD,"new":NEW}[side]
             and not os.path.lexists(projects[side].parent),"Wrong release or existing project")
    setup={}
    def launch(side,cwd,cmd,expected=0):
        start=time.perf_counter_ns()
        argv=[str(projects[side]) if x=="$Project" else x for x in cmd.split()]
        proc=subprocess.run(argv,cwd=cwd,timeout=150,capture_output=True,encoding="utf8",
                            env=dict(os.environ,PYTHONIOENCODING="utf-8"))
        ns=time.perf_counter_ns()-start
        need(proc.returncode==expected,cmd+" failed "+proc.stderr[-200:])
        # Keep blank lines, padding and control characters visible to assess().
        return dict(cmd=cmd,out=proc.stdout.removesuffix("\n"),err=proc.stderr,ns=ns,code=proc.returncode,retry=False)
    sha=lambda b:hashlib.sha256(b).hexdigest()
    hashes={}
    for side,folder in projects.items():
        setup[side]=[launch(side,tools[side],"py -3.12 -B journey/names.py --create ../"+work.name+side)]
        for k in FILES:
            raw=(folder/k).read_bytes()
            (folder/k).write_bytes(raw+EDIT)
            pair=[sha(raw),sha((folder/k).read_bytes())]
            need(hashes.setdefault(k,pair)==pair,"Different change")
        setup[side].append(launch(side,folder,BOOT))
    pairs=[]
    for i in range(10):
        pair=dict(order=["old","new"] if i%2==0 else ["new","old"])
        for side in pair["order"]:
            pair[side]=[launch(side,tools[side],COMMANDS[side],1)]
        pairs.append(pair)
    need(all(sha((p/k).read_bytes())==hashes[k][1] for k in FILES for p in projects.values()),"Concurrent edit")
    data=dict(task="review-window",widths=list(WIDTHS),ceiling_ns=CAP_NS,setup=setup,hashes=hashes,
              project=work.name,pairs=pairs)
    with output.open("x",encoding="utf8") as stream:json.dump(data,stream,ensure_ascii=False,indent=2)
    cost,t=assess(data)
    print(cost)
    for key in ("old","new"):
        xs=sorted(i[key]/1e6 for i in t)
        print(key,"median_ms",statistics.median(xs),"p90_ms",xs[8],"max_ms",max(xs))
    need(performance(t),"Timing regression")


if __name__=="__main__":
    collect(*(Path(x).resolve() for x in sys.argv[1:4]))
