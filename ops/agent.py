"""GPT project work orders. Native subagents and the optional Codex command share one journal."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
sys.dont_write_bytecode = True
from records import append, identity, key, read, require, safe, sha

TRANSITIONS = {"assigned":{"received", "cancelled"}, "received":{"returned","failed","cancelled"},
               "returned":{"reviewed","rejected"}, "failed":set(),"cancelled":set(),"reviewed":set(),"rejected":set()}


def jobs(root):
    events = read(root,"agents")
    result = {}
    for e in events:
        body = e["data"]
        name = key(body["job"])
        state = e["kind"]
        item = result.get(name)
        if item is None:
            require(state=="assigned" and body["family"]=="gpt", "Unassigned job")
            item = result[name] = {"order":body}
        else:
            require(state in TRANSITIONS[item["state"]], "Invalid handoff")
            require(body["assignment"]==identity(item["order"]), "Stale assignment")
            if state in ("received","returned","failed"):
                require(body.get("worker")==item["order"]["worker"], "Wrong worker")
        item.update(state=state, revision=e["hash"], seq=e["seq"])
        item[state] = body
    return result,len(events)


def overlap(a,b):
    return a==b or a.startswith(b+"/") or b.startswith(a+"/")


def assign(root, job, worker, role, mode, request, scope, criteria, timeout=900):
    items, rev = jobs(root)
    require(mode in ("query","change") and mode and role.strip() and request.strip() and criteria.strip()
            and 1<=timeout<=3600 and worker!="main", "Invalid order")
    require((mode=="change")==bool(scope), "Queries are read-only. Changes require explicit paths.")
    for path in scope:
        safe(root,path)
        require(path.split("/")[0].lower() not in {".ops","work","seed",".harness",".git",".delivery"}, "Reserved scope")
    order = dict(job=key(job), family="gpt", worker=key(worker), role=role, mode=mode, request=request,
                 scope=sorted(set(scope)), criteria=criteria, timeout=timeout, assigned_by="main")
    if job in items:
        require(items[job]["order"]==order, "Conflicting assignment ID")
        return items[job]
    for item in items.values():
        if item["state"] in ("assigned","received","returned"):
            require(not any(overlap(a.casefold(),b.casefold()) for a in item["order"]["scope"] for b in scope),
                    "Overlapping work. Resolve the earlier assignment first.")
    append(root,"agents","assigned",order,rev)
    return jobs(root)[0][job]


def evidence(root, files):
    require(files and len(set(files))==len(files), "Specify distinct evidence files")
    return {n:sha(safe(root,n)) for n in sorted(files)}


def move(root, job, state, actor, revision, *, notes="", files=(), transport="native"):
    items, rev = jobs(root)
    item = items[job]
    order = item["order"]
    require(state in TRANSITIONS[item["state"]] and item["revision"]==revision, "Stale or duplicate transition")
    data = dict(job=job, assignment=identity(order), notes=notes)
    if state in ("reviewed","rejected","cancelled"):
        require(actor=="main" and notes.strip(),"Main review required")
        data["reviewer"]="main"
        if state=="reviewed":
            pins = item["returned"]["evidence"]
            require(pins==evidence(root,pins), "Changed worker evidence")
    else:
        require(actor==order["worker"], "Wrong worker")
        data["worker"]=actor
        if state=="received":
            data["transport"]=transport
        if state=="returned":
            require(notes.strip(), "Missing observation")
            if order["mode"]=="change":
                require(all(any(f==scope or f.startswith(scope+"/") for scope in order["scope"]) for f in files),
                        "Returned file outside the assignment")
            data["evidence"]=evidence(root,files)
    return append(root,"agents",state,data,rev)


def instruction(order):
    return ("메인이 배정한 독립 작업입니다. 작업 계약은 아래 JSON입니다. 변경은 scope 내부에만 허용합니다. "
            "query는 읽기 전용입니다. 추가 위임, 외부 전송, 커밋, 승격, 수락 처리는 하지 마세요. "
            "마지막 응답은 notes(관측 결과 및 한계), files(존재하는 근거 상대경로 배열)로 된 JSON 하나입니다.\n"
            + json.dumps(order,ensure_ascii=False))


def launch(root, job, revision, model, runner=subprocess.run):
    # Only explicit local invocation starts a second CLI process. No automatic retry on an ambiguous exit.
    item=jobs(root)[0][job]
    order=item["order"]
    require(model.startswith("gpt-") and key(model.replace(".","-")), "Choose an installed GPT model")
    started=move(root,job,"received",order["worker"],revision,transport="codex-exec")
    sandbox="read-only" if order["mode"]=="query" else "workspace-write"
    argv=["codex","exec","--skip-git-repo-check","--ephemeral","-C",str(root),
          "--sandbox",sandbox,"--model",model,"-"]
    try:
        result=runner(argv,input=instruction(order),cwd=root,encoding="utf8",capture_output=True,
                      timeout=order["timeout"],check=True)
        reply=json.loads(result.stdout)
        require(isinstance(reply,dict) and isinstance(reply.get("notes"),str)
                and isinstance(reply.get("files"),list) and reply["files"]
                and all(isinstance(n,str) and n for n in reply["files"]),"Malformed response")
        return move(root,job,"returned",order["worker"],started["hash"],notes=reply["notes"],files=reply["files"])
    except Exception as exc:
        move(root,job,"failed",order["worker"],started["hash"],notes=type(exc).__name__)
        raise


def cli():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path.cwd())
    cmds=p.add_subparsers(dest="cmd",required=True)
    cmds.add_parser("list")
    q=cmds.add_parser("assign")
    q.add_argument("job")
    for name in ["worker","role","mode","request","criteria"]:
        q.add_argument("--"+name,required=True)
    q.add_argument("--scope",nargs="+",default=[])
    q.add_argument("--timeout",type=int,default=900)
    for command in ("receive","return","review","reject","cancel","launch","show"):
        q=cmds.add_parser(command)
        q.add_argument("job")
        if command=="show":continue
        q.add_argument("--revision",required=True)
        if command=="launch":
            q.add_argument("--model",required=True)
            continue
        if command in ("receive","return"):
            q.add_argument("--worker",required=True)
        if command!="receive":
            q.add_argument("--notes",required=True)
        if command=="return":q.add_argument("--files",nargs="+",required=True)
    a=vars(p.parse_args())
    root=a.pop("root").resolve()
    cmd=a.pop("cmd")
    if cmd=="assign":result=assign(root,**a)
    elif cmd=="launch":result=launch(root,**a)
    elif cmd=="show":result=jobs(root)[0][a["job"]]
    elif cmd=="list":result=jobs(root)[0]
    else:
        state={"receive":"received","review":"reviewed","reject":"rejected","cancel":"cancelled","return":"returned"}[cmd]
        result=move(root,state=state,actor=a.pop("worker","main"),**a)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=="__main__":
    try:cli()
    except (ValueError,KeyError,OSError,subprocess.SubprocessError) as exc:
        sys.exit("BLOCKED · "+str(exc))
