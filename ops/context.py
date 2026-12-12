"""Read the common policy plus task sections. Never issues permission or starts work."""
import argparse
from pathlib import Path
import json
from records import identity, require

TOPICS={
    "query":("명령과 질문",),
    "change":("명령과 질문","객체와 실행","모든 프로젝트"),
    "install":("2.0 설치","객체와 실행"),
    "wiki":("위키 작성","모든 프로젝트"),
    "recover":("중단과 위키",),
    "publish":("공개와 인도","로컬 배포","위키 작성","객체와 실행"),
    "promote":("공개와 인도","명령과 질문","객체와 실행","위키 작성"),
}


def read(topics):
    text=Path(__file__).with_name("README.md").read_text("utf8")
    sections=text.split("\n## ")
    selected={"공통 판단"}
    for topic in topics:
        if topic=="all":return text
        selected.update(TOPICS[topic])
    for k in selected:
        require(sum(s.startswith(k) for s in sections[1:])==1,"Missing or ambiguous section "+k)
    return "\n## ".join([sections[0]]+[s for s in sections[1:] if s.startswith(tuple(selected))]).strip()


def routing(request,records,*,trusted):
    """Only a trusted host supplies current, non-revoked decisions. No authority is conveyed."""
    fields={"subject","project","target","scope","action","revision","question","kind","occasion"}
    require(isinstance(request,dict) and set(request)==fields and
            all(type(x) is str and x.isprintable() and x.strip() for x in request.values()),
            "Incomplete scope")
    require(request["kind"] in {"answer","permission","external","acceptance","understanding"},"Unknown kind")
    base=dict(execute=False,accept=False,adopt=False)
    if request["kind"] in {"acceptance","understanding"}:
        return dict(base,state="dedicated_gate",ask=False)
    # For a new external operation the host must supply a new occasion, even for the same target.
    same=[r for r in records if r.get("request")==request]
    if trusted is not True or not same:
        return dict(base,state="missing",ask=True)
    if any(r.get("active") is not True or r.get("origin")!="direct" or
           not isinstance(r.get("answer"),str) or not r["answer"].strip() or
           r.get("binding")!=identity([request,r["answer"]]) for r in same):
        return dict(base,state="unconfirmed",ask=True)
    if len({r["answer"] for r in same})!=1:return dict(base,state="conflict",ask=True)
    return dict(base,state="known",ask=False,answer=same[0]["answer"])


def dispatch(request, history, *, trusted, send, dedicated):
    """The host owns history, clock, identity and both callbacks. Never run a product."""
    route=routing(request,history,trusted=trusted)
    if route["state"]=="dedicated_gate":
        dedicated(request.copy())
    elif route["ask"]:
        send(request.copy())
    return route


def console():
    import sys
    envelope=json.load(sys.stdin)
    payload={}
    result=dispatch(envelope["request"],envelope["history"],trusted=envelope["trusted"],
                    send=lambda r:payload.update(prompt=r),
                    dedicated=lambda r:payload.update(gate=r))
    print(json.dumps(dict(result,**payload),ensure_ascii=False))


def owner(root):
    from readiness import scope, release
    try:
        release(root)
        result=scope(root)
        # The owner record concerns only the local, read-only role in this installation.
        return dict(state=result,ask_owner=result!="owner_recorded",execute=False,adopt=False)
    except (ValueError,KeyError,TypeError,OSError):
        return dict(state="unconfirmed",ask_owner=True,execute=False,adopt=False)


if __name__=="__main__":
    import sys
    if sys.argv[1:]==["--dispatch"]:
        console()
        sys.exit()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("topics",nargs="+",choices=[*TOPICS,"all"])
    parser.add_argument("--owner",action="store_true",help="Recheck an installed read-only scope")
    args=parser.parse_args()
    print(read(args.topics))
    if args.owner:print(json.dumps(owner(Path.cwd()),ensure_ascii=False))
