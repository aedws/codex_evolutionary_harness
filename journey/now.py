"""Read-only, conclusion-first projection. A bundled trace never authorizes a live project."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
ACTION = "다음 · 변경 내용을 검토하고 새 검토 ID로 초기 설정과 독립 검토를 거쳐 다시 검사하세요."
HOLD = "인도 보류 · 지금 파일에는 지난 검사 결과를 쓸 수 없습니다."
REASON = "이유 · 마지막 검사 뒤에 파일이 바뀌었습니다. 이 변경 이후의 검사 통과 기록이 없습니다."
PASS = "로컬 인도 가능 · 현재 파일의 검사와 검토가 일치합니다."
AFTER = "다음 · 결과와 예외를 확인하고 사람이 수락할지 결정하세요."


def sha(data):
    return hashlib.sha256(data).hexdigest()


def changed(name, before, after):
    if before == after:
        raise ValueError("Same file")
    return "\n".join([HOLD, REASON, ACTION, f"근거 · {name}  {before[:12]} → {after[:12]}",
                      "검토가 만료됐습니다. 코드 오류 여부는 재검사로 확인합니다."])


def current():
    return "\n".join([PASS, "이유 · 등록된 전체 검사와 위키 증명이 같은 판을 가리킵니다.", AFTER])


def moved(root, key, before):
    from records import safe, read, sha as file_sha
    from cli import require, read_json
    if len(before)<2 or [e["kind"] for e in before[-2:]] != ["started","finished"]:
        return None
    start, end = (e["data"] for e in before[-2:])
    if (start["attempt"]!=end["attempt"] or start["target"]!=end["target"] or end["drift"]
            or end["logic_error"] or not end["logic"] or not end["results"]
            or any(v["code"]!=0 for v in end["results"].values())):
        return None
    plan=read_json(root,"Work/project.json")
    if key not in [x["id"] for x in plan["objects"]]:
        return None
    for path,old in sorted(start["inputs"].items()):
        if not path.startswith(("Build/","Tools/","Wiki/")):
            continue
        target=safe(root,path)
        new=file_sha(target)
        if old!=new:
            require(before==read(root,"runs") and file_sha(target)==new,"Concurrent change")
            return changed(path,old,new)
    return None


def describe(root,key):
    from cli import installed, diagnose
    from records import read, safe, exclusive
    # The fast path may only reject. All positive answers use full diagnosis.
    try:
        lock=safe(root,"Work/execution.lck")
        if lock.is_file() and lock.stat().st_size:
            with exclusive(root,"execution"):
                before=read(root,"runs")
                installed(root)
                message=moved(root,key,before)
                if message:
                    # Use the same pinned readiness routine in-process only on a refusal.
                    # No success is inferred from a source diff or cached readiness.
                    from flow import ready
                    state=ready(root)
                    if (state["delivery"]=="blocked" and state["review"]=="blocked"
                            and state["reason"].startswith("Review snapshot stale.")
                            and moved(root,key,before)==message):
                        return 1,message
    except (OSError,ValueError,KeyError,TypeError,IndexError):
        pass
    result=diagnose(root,key)
    if result["delivery"]=="eligible_local":
        return 0,current()
    note=result["next"]
    return 1,"\n".join(["인도 보류", "이유 · "+result["reason"], "다음 · "+note["note"]]+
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
        if len(sys.argv)!=1:
            raise ValueError("Use journey/cli.py now MOD --project <folder> for live data")
        replay()
    except (KeyError,TypeError,ValueError,OSError) as err:
        sys.exit("기록 확인 불가 · "+str(err))
