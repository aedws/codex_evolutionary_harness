"""Prepare owner-editable records. No test, authority, approval or observation is invented."""
import argparse
from pathlib import Path
import sys
sys.dont_write_bytecode=True
from records import key, safe, require
import json
import readiness
import wiki_lean
import nodes


def create(root, project, title, intent, checker, marker, evidence, kind="project"):
    key(project)
    require(safe(root,checker).is_file() and checker.endswith(".py") and marker.strip(), "Specify a real checker and marker")
    require(evidence and all(safe(root,f).is_file() for f in evidence),"Record evidence first")
    spec=[
        ("REQ","Requirement",title,intent,"사용자","요청 범위 확인","위키에서 대상 기능과 한계를 확인하세요."),
        ("TASK","Task","기능 변경 및 재검증","입력과 출력이 바뀌면 영향받는 기능을 다시 검사합니다.","메인 에이전트","Work/agents.jsonl","작업 범위를 정해 담당자를 배정하세요."),
        ("DEC","Decision","검증 범위 결정","실행 결과와 사람의 수락을 따로 기록합니다.","메인 에이전트","Work/project.json","승인된 범위를 넘는 작업은 분리하세요."),
        ("MOD","Module",title+" 동작","Build에 담은 기능은 명시한 검사기로 확인합니다.","프로젝트 개발 담당","Build","원본 코드와 의존성을 inputs에 포함하세요."),
        ("TEST","Test","필수 검사",marker+" 신호와 종료 코드를 검사합니다.","검증 담당",checker,"실패 원인을 고친 뒤 run을 실행하세요."),
        ("REL","Release","로컬 묶음","제품과 위키를 한 버전으로 묶습니다.","메인 에이전트",".delivery/delivery.py","검사 후 package와 check를 실행하세요.")]
    objects=[dict(id=k,type=t,title=name,purpose=desc,owner=owner,source=source,criteria="필수 검사 "+marker+" 통과",
                  next=action,limit="실제 배포와 사용성은 별도 확인이 필요합니다.",tests=["TEST"],aliases=[name])
             for k,t,name,desc,owner,source,action in spec]
    p=dict(id=project,logic=wiki_lean.defaults(),version=1,node_view=nodes.CONTRACT,kind=kind,title=title,headline=title,purpose=intent,objects=objects,
           limit="미등록 의존성, 사람의 수락과 운영 배포",boundary="등록된 제품과 근거만 검사합니다.",
           command="python -B .ops/flow.py",inputs=["Build","Wiki",".delivery"],policy_files=[],
           checks={"TEST":dict(file=checker,marker=marker,timeout=60,evidence=evidence)},
           relations=[[a,r,b,"inferred_by_static_analysis"] for a,r,b in
                      [("REQ","구현","TASK"),("TASK","대상","MOD"),("DEC","기준","TEST"),("MOD","검사","TEST"),("REL","조건","TEST")]],
           roles=[["시작","REQ"],["개발","TASK"],["검증","TEST"]],
           topics=[[a,"안내",k] for a,k in [("시작","REQ"),("동작","MOD"),("데이터","MOD"),("구조","MOD"),
                    ("작업 순서","TASK"),("검증과 문제 해결","TEST"),("결정","DEC"),("버전","REL"),("역할","TASK")]])
    if readiness.installed(root):
        p.update(profile=readiness.PROFILE,required_jobs=["READ-1"])
    dest=safe(root,"Work/project.json")
    dest.parent.mkdir(exist_ok=True)
    with dest.open("x",encoding="utf8") as f:
        json.dump(p,f,indent=2,ensure_ascii=False)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ("project","title","intent","checker","marker"):cli.add_argument(name)
    cli.add_argument("--kind",choices=readiness.PRODUCT_KINDS,default="project")
    cli.add_argument("evidence",nargs="+")
    try:
        create(Path.cwd(),**vars(cli.parse_args()))
        print("Work/project.json · 소스와 의존성 경로, 승인 기준, 역할과 관계를 검토한 뒤 plan을 실행하세요.")
    except (ValueError,OSError) as exc:
        sys.exit("BLOCKED · "+str(exc))
