"""Prepare owner-editable records. No test, authority, approval or observation is invented."""
import argparse
from pathlib import Path
import sys
sys.dont_write_bytecode=True
from records import atomic, digest, exclusive, identity, key, read, safe, require
import json
import readiness
import wiki_lean
import nodes


def feature(plan, node):
    """Draft a role-specific reading of declarations, never a result of a run."""
    source=node["source"]
    tests=", ".join(node["tests"])
    kind=node["type"]
    if kind=="Requirement":
        return dict(
            inputs=["요청 출처 "+source, "요청 문장 "+" ".join(node["purpose"].split())],
            outputs=["요청과 대조할 검사 목록", tests],
            conditions=["요구사항의 기준과 연결된 검사 범위를 함께 읽습니다."],
            effects=["요청을 바꾸면 이전 검토가 새 요청까지 뒷받침하지 않습니다."],
            exceptions=["연결된 검사가 통과해도 작성하지 않은 요구를 확인할 수 없습니다."],
            recovery=["보존한 요청과 현재 요청을 대조하고 빠진 조건을 다시 등록하세요."],
            unknown=["사용자가 실제로 기대한 동작과 문서에 적은 요청의 차이"])
    if kind=="Task":
        return dict(
            inputs=[source, node["owner"]],
            outputs=["배정과 수신, 회신 파일의 지문, 메인의 검토 기록"],
            conditions=["담당자와 변경 범위를 정한 뒤 작업을 배정합니다."],
            effects=["작업 이력이 원장에 추가됩니다. 회신만으로 검토가 끝나지는 않습니다."],
            exceptions=["필수 검토가 없거나 회신한 파일이 바뀌면 그 검토로 인도할 수 없습니다."],
            recovery=["기존 회신을 남기고 새 작업 ID로 현재 파일을 다시 검토하세요."],
            unknown=["작업자 이름으로는 실제 신원을 확인할 수 없습니다."])
    if kind=="Decision":
        return dict(
            inputs=[source, "판정에 연결한 검사", tests],
            outputs=["검사할 범위와 별도 수락이 필요한 범위", plan.get("boundary",node["limit"])],
            conditions=["검사 기준과 사람의 수락 범위를 구분합니다."],
            effects=["판정 기준을 고치면 정책과 검토 근거를 다시 대조해야 합니다."],
            exceptions=["검사 성공을 사용자의 수락으로 기록하지 않습니다."],
            recovery=["이전 기준과 차이를 검토하고 현재 기준으로 새 검토와 검사를 진행하세요."],
            unknown=["기록한 검증 범위 밖의 운영 결정"])
    if kind=="Module":
        return dict(
            inputs=["등록된 입력 경로", *plan["inputs"]],
            outputs=["이 기능에 연결한 검사별 판정", tests],
            conditions=["동작을 확인할 제품 파일과 의존성을 입력에 포함합니다."],
            effects=["등록한 제품 파일을 바꾸면 이전 실행은 현재 버전의 근거가 될 수 없습니다."],
            exceptions=["제품 파일이 없거나 실행 도중 입력이 달라지면 다시 확인해야 합니다."],
            recovery=["제품은 보존한 원본에서 복원하고 연결된 검사와 전체 검사를 다시 확인하세요."],
            unknown=["등록하지 않은 의존성과 실제 사용자 입력에서의 동작"])
    if kind=="Test":
        check=plan["checks"][node["id"]]
        return dict(
            inputs=[check["file"], *check["evidence"]],
            outputs=["종료 코드, 출력 기록과 근거 지문", "기대 신호 "+check["marker"]],
            conditions=[f"제한 시간 {check['timeout']}초 안에 종료 코드 0과 기대 신호가 필요합니다."],
            effects=["실행하면 검사기를 호출하고 결과를 Work/runs.jsonl에 기록합니다."],
            exceptions=["시간 초과, 신호 누락 또는 근거 불일치로 검사가 실패할 수 있습니다."],
            recovery=["출력과 근거를 대조한 뒤 원인을 고치고 현재 판으로 다시 실행하세요."],
            unknown=["검사기가 다루지 않은 사례와 검사기 자체의 오류"])
    require(kind=="Release","Unknown object type")
    return dict(
        inputs=[source, "Build", "Wiki", "필요한 검사", tests],
        outputs=["로컬 인도용 제품과 위키 묶음"],
        conditions=["현재 판의 검토와 검사 결과를 확인하고 묶음도 따로 검사합니다."],
        effects=["묶음을 만들면 로컬 파일이 생깁니다. 운영 배포는 별도 절차입니다."],
        exceptions=["다른 판의 검사 결과나 손상된 묶음으로 인도하지 않습니다."],
        recovery=["기존 묶음을 보존하고 검증한 입력에서 새 묶음을 만들어 대조하세요."],
        unknown=["수신 환경의 호환성과 실제 배포 권한"])


def features(plan):
    authored=plan.get("features",{})
    require(isinstance(authored,dict),"Invalid features")
    require(plan["objects"],"Missing objects")
    result={}
    for node in plan["objects"]:
        name=key(node["id"])
        require(name not in result,"Duplicate object ID")
        require(isinstance(node["tests"],list) and node["tests"] and
                all(k in plan["checks"] for k in node["tests"]),"Unknown or empty test selection")
        spec=feature(plan,node)
        existing=authored.get(name,{})
        require(isinstance(existing,dict) and existing.keys()<=spec.keys(),"Unknown feature field "+name)
        spec.update(existing)
        require(all(isinstance(rows,list) and rows and all(
            isinstance(row,str) and row.strip() and row.isprintable() for row in rows)
            for rows in spec.values()),"Review invalid feature values for "+name)
        result[name]=spec
    require(authored.keys()<=result.keys(),"Feature without an object")
    return result


def feature_index(plan, cards):
    return {o["id"]:dict(role=o["type"],checks=sorted(o["tests"]),card=identity(cards[o["id"]]))
            for o in plan["objects"]}


def unique(pairs):
    data=dict(pairs)
    require(len(data)==len(pairs),"Repeated JSON key")
    return data


def migrate(root, write=False, reindex=False):
    path=safe(root,"Work/project.json")
    original=path.read_bytes()
    plan=json.loads(original,object_pairs_hook=unique)
    if write:
        readiness.release(root)
        access=readiness.scope(root)
        from flow import load_plan, validate_features
        require(load_plan(root,draft=True)==plan,"Project changed during feature review")
    elif safe(root,readiness.ACCESS).exists():
        readiness.scope(root)
    merged=features(plan)
    nodes.validate(plan)
    index=feature_index(plan,merged)
    if not write:
        print(json.dumps(dict(features=merged,feature_index=index),ensure_ascii=False,indent=2))
        return
    if reindex:
        require(merged==plan.get("features"),"Complete and review the feature contracts before --reindex")
    else:
        existing=plan.get("feature_index",{})
        require(isinstance(existing,dict) and all(k in index and index[k]==v for k,v in existing.items()),
                "Feature index conflict. Review every changed contract before --reindex")
    validate_features(dict(plan,features=merged,feature_index=index))
    if merged==plan.get("features") and index==plan.get("feature_index"):
        print("추가할 항목이 없습니다. 원본을 유지했습니다.")
        return
    plan["features"]=merged
    plan["feature_index"]=index
    updated=json.dumps(plan,ensure_ascii=False,indent=2,allow_nan=False).encode("utf8")
    with exclusive(root,"execution"):
        events=read(root,"runs")
        require(not events or events[-1]["kind"]=="finished","Resolve incomplete execution first")
        backup=safe(root,"Work/recovery/"+digest(original)+"-project.json")
        backup.parent.mkdir(exist_ok=True)
        if not backup.exists():
            with backup.open("xb") as f:
                f.write(original)
        require(backup.read_bytes()==original,"Conflicting recovery copy")
        require(readiness.scope(root)==access and path.read_bytes()==original,"Project or access changed")
        atomic(path,updated)
    print("기능 계약 색인을 갱신했습니다." if reindex else "누락된 기능 계약과 색인을 보완했습니다.",
          "변경 전 원본",backup.relative_to(root).as_posix())
    print("기존 검토를 보존하세요. required_jobs에 새 검토 ID를 지정하고 outline, draft, bootstrap,"
          " 독립 검토, plan, seal, run, check, proof 순으로 다시 확인하세요.")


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
    p["features"]=features(p)
    p["feature_index"]=feature_index(p,p["features"])
    dest=safe(root,"Work/project.json")
    dest.parent.mkdir(exist_ok=True)
    with dest.open("x",encoding="utf8") as f:
        json.dump(p,f,indent=2,ensure_ascii=False)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__,allow_abbrev=False,
        epilog="기존 프로젝트에서 --features만 주면 JSON 초안을 표시합니다. "
               "--write-features만 주면 누락된 항목을 보완합니다. 기존 색인이 다르면 계약을 확인한 뒤 "
               "--reindex로 색인만 교체하세요. 변경 뒤 독립 검토를 다시 받아야 합니다.")
    for name in ("project","title","intent","checker","marker"):cli.add_argument(name)
    cli.add_argument("--kind",choices=readiness.PRODUCT_KINDS,default="project")
    cli.add_argument("evidence",nargs="+")
    try:
        if sys.argv[1:] in (["--features"],["--write-features"],["--reindex"]):
            migrate(Path.cwd(),sys.argv[1]!="--features",sys.argv[1]=="--reindex")
        else:
            create(Path.cwd(),**vars(cli.parse_args()))
            print("Work/project.json · 소스와 의존성 경로, 승인 기준, 역할과 관계를 검토한 뒤 plan을 실행하세요.")
    except (ValueError,OSError,KeyError,TypeError) as exc:
        sys.exit("BLOCKED · "+str(exc))
