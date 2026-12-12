"""Read-only, conclusion-first projection. A bundled trace never authorizes a live project."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
ACTION = "다음 · 변경을 검토하고 새 검토 ID로 초기 설정과 독립 검토를 마친 뒤 다시 검사하세요."
HOLD = "인도 보류 · 검사 뒤 파일이 바뀌어 검토가 만료됐습니다. 새 통과 기록이 없고 오류 여부는 모릅니다."
PASS = "로컬 인도 가능 · 현재 파일의 검사와 검토가 일치합니다."
AFTER = "다음 · 결과와 예외를 확인하고 사람이 수락할지 결정하세요."


def sha(data):
    return hashlib.sha256(data).hexdigest()


def changed(name, before, after):
    if before == after:
        raise ValueError("Same file")
    return "\n".join([HOLD, ACTION, f"근거 · {name}  {before[:12]} → {after[:12]}"])


def current():
    return "\n".join([PASS, "이유 · 등록된 전체 검사와 위키 증명이 같은 판을 가리킵니다.", AFTER])


def reviewed_delta(root, key, before):
    """A bounded diff of last reviewed resources. It can only veto delivery."""
    from records import safe, sha as file_sha, identity, require
    from cli import read_json
    from flow import files
    if len(before)<2 or [e["kind"] for e in before[-2:]] != ["started","finished"]:
        return
    start,end=(e["data"] for e in before[-2:])
    if (start["attempt"]!=end["attempt"] or start["target"]!=end["target"] or end["drift"]
            or end["logic_error"] or not end["logic"] or not end["results"]
            or any(v["code"]!=0 for v in end["results"].values())):
        return
    from readiness import scope
    scope(root)
    policy=start.get("rule") or read_json(root,"Work/policy.json")
    require(identity(policy)==start["policy"],"Policy and run differ")
    review=start.get("review") or read_json(root,"Work/review.json")
    require(identity(review)==policy["review"],"Review and run differ")
    old=review["sources"]
    require(old["Work/access.json"]==file_sha(safe(root,"Work/access.json")),"Access changed")
    if "Work/owner.json" in old:
        require(old["Work/owner.json"]==file_sha(safe(root,"Work/owner.json")),"Decision changed")
    require(all(old.get(k)==v for k,v in {**start["inputs"],**policy["verifiers"]}.items()),"Mismatched sources")
    plan=read_json(root,"Work/project.json")
    if key not in [x["id"] for x in plan["objects"]]:
        return
    # A changed plan cannot expand the paths we are entitled to traverse.
    same_plan=identity(plan)==policy["project"]
    current={}
    if same_plan:
        require(set(plan["checks"])==set(start["selection"])==set(end["results"]),"Changed test list")
        paths=plan["inputs"]+plan["policy_files"]
        for name in dict.fromkeys(paths):
            if safe(root,name).exists():
                current.update(files(root,[name]))
    for name in old.keys()-current.keys():
        path=safe(root,name)
        if path.is_file():
            current[name]=file_sha(path)
    changes=[]
    for name in sorted(set(old)|set(current)):
        a,b=old.get(name),current.get(name)
        if a!=b:
            require(name.isprintable(),"Unprintable name")
            changes.append((name,a,b))
    return changes,same_plan


def explain_delta(delta,details,step=None):
    changes,same=delta
    if not changes:
        return None
    title="등록 범위" if same else "기존 목록 기준 · 새 범위 미확인"
    status="이전 검사 만료" if step and step.startswith(("검토 완료","새 검토와 봉인")) else "검토 만료"
    lines=[f"인도 보류 · {title} {len(changes)}건 변경 · {status}, 오류 여부 미확인"]
    labels={"Build":"제품","Wiki":"위키","Tools":"검사","Work":"계약",".delivery":"인도 도구"}
    for name,a,b in changes:
        event="추가" if a is None else "삭제" if b is None else "수정"
        desc=labels.get(name.split("/")[0],"입력")
        lines.append(f"{desc} {event} · {name}  {(a or '없음')[:12]} → {(b or '없음')[:12]}")
        if details:
            lines.extend(["  이전 "+(a or "없음"),"  현재 "+(b or "없음")])
    lines.append("다음 · "+(step or "변경을 확인하고 새 검토 ID로 초기 설정과 독립 검토 후 다시 검사하세요."))
    if details:
        lines.extend(["등록된 제품·위키·검사와 검토 자료를 비교했습니다. 미등록 파일은 범위 밖입니다.",
                      "경로가 바뀌면 삭제와 추가를 구분합니다. 자동으로 원복하지 않습니다."])
    return "\n".join(lines)


def expired_review(root,start):
    """Veto only. The same required jobs no longer cover the review in this installation."""
    from agent import jobs
    from records import safe,sha,identity
    from cli import read_json
    plan=read_json(root,"Work/project.json")
    if identity(plan)!=start["rule"]["project"] or not plan.get("required_jobs"):
        return False
    current,_=jobs(root)
    if {j:current[j]["revision"] for j in plan["required_jobs"]}!=start["reviewed"]:
        return False
    actual=sha(safe(root,"Work/review.json"))
    return any(current[j]["state"]=="reviewed" and
               current[j]["returned"]["evidence"].get("Work/review.json",actual)!=actual
               for j in plan["required_jobs"])


def describe(root,key,details=False):
    from cli import installed, diagnose, read_json
    from records import read, safe, exclusive
    try:
        lock=safe(root,"Work/execution.lck")
        if lock.is_file() and lock.stat().st_size:
            with exclusive(root,"execution"):
                before=read(root,"runs")
                installed(root)
                delta=reviewed_delta(root,key,before)
                if delta and delta[0]:
                    # Once an immutable handoff is stale, recomputing a positive delivery
                    # policy cannot restore it. Re-read the delta and handoff under the lock.
                    if delta[1] and not details and expired_review(root,before[-2]["data"]):
                        if (before==read(root,"runs") and reviewed_delta(root,key,before)==delta
                                and expired_review(root,before[-2]["data"])):
                            return 1,explain_delta(delta,False,"새 ID로 초기 설정과 독립 검토 후 봉인하고 다시 검사하세요.")
                    from flow import load_plan, target, contract
                    step=None
                    hint=None
                    try:
                        plan=load_plan(root)
                        rule=contract(root,plan)
                        target(root,plan,rule)
                        # The distribution carries the installation manual, not the publisher's.
                        # inventory was checked above. Compare every engine entry against that copy.
                        from records import sha as file_sha
                        rule["engine"]={k:file_sha(safe(root,".ops/"+k)) for k in rule["engine"]}
                        if read_json(root,"Work/policy.json")==rule:
                            step="새 검토와 봉인 완료 · 현재 판을 다시 검사하세요."
                        else:
                            step="검토 완료 · 새 정책을 대조하고 봉인한 뒤 다시 검사하세요."
                    except (ValueError,OSError) as error:
                        reason=str(error)
                        if reason.startswith("Reviewed handoff changed"):
                            step="새 ID로 초기 설정과 독립 검토 후 봉인하고 다시 검사하세요."
                        elif reason.startswith(("Missing independent review","A separate reader")):
                            step="새 판의 독립 검토를 마치고 봉인한 뒤 다시 검사하세요."
                        elif "bootstrap binding" in reason.lower():
                            step="설정 변경을 확인하고 초기 설정과 독립 검토 후 다시 검사하세요."
                        elif not reason.startswith("Review snapshot stale."):
                            hint="다른 확인 조건도 충족되지 않았습니다. diagnose로 먼저 확인하세요."
                            step="diagnose로 검토 조건을 확인한 뒤 다시 검사하세요."
                    if before==read(root,"runs") and reviewed_delta(root,key,before)==delta:
                        message=explain_delta(delta,details,step)
                        if details and hint:message+="\n"+hint
                        return 1,message
    except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError):
        pass
    result=diagnose(root,key)
    if result["delivery"]=="eligible_local":
        return 0,current()+("\n등록된 범위의 현재 기록을 읽었습니다. 새 실행은 하지 않았습니다." if details else "")
    if result.get("stage")=="lookup" and result.get("available"):
        return 1,"노드 미등록 · 프로젝트 자체의 검사와 별개입니다.\n다음 · ID 선택 · "+", ".join(result["available"])
    note=result["next"]
    return 1,"\n".join(["인도 보류 · 변경 범위 미확인", "이유 · "+result["reason"], "다음 · "+note["note"]]+
                         ([note["command"]] if note["command"] else []))

def replay():
    record=json.loads((ROOT/"Wiki/change.json").read_bytes())
    old,new=record["before"],record["after"]
    if (record["status"]!=["eligible_local","blocked","eligible_local"]
            or record["review"]!="blocked" or old==new or record["human"]!="pending"
            or record["screen"]!=changed(record["file"],old,new)
            or record["last"]!=current() or record["exit"]!=[0,0]):
        raise ValueError("Inconsistent saved comparison")
    print("저장된 실행 사례 · 파일을 고친 직후")
    print(record["screen"])
    print("\n새 검토와 재검사를 마친 뒤")
    print(record["last"])
    print("\n다른 프로젝트의 현재 상태는 해당 폴더를 지정해 now로 조회하세요.")


if __name__=="__main__":
    try:
        if len(sys.argv)==1:
            replay()
        else:
            import argparse
            from cli import main
            parser=argparse.ArgumentParser(description="등록한 노드의 변경과 인도 여부를 확인합니다.")
            parser.add_argument("node")
            parser.add_argument("project")
            parser.add_argument("--details",action="store_true")
            args=parser.parse_args()
            sys.exit(main(["now",args.node,"--project",args.project]+(["--details"] if args.details else [])))
    except (KeyError,TypeError,ValueError,OSError) as err:
        sys.exit("기록 확인 불가 · "+str(err))
