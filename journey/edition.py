"""Build a new, isolated 2.0 project to certify each CLI extension and its wiki."""
import argparse
from pathlib import Path
import json
import html
import shutil
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
CHECK='''from pathlib import Path
import hashlib,json,subprocess,sys
r=json.loads(Path("Wiki/verified.json").read_bytes())
for n,h in r["implementation"].items():
    if hashlib.sha256((Path("Build/journey")/n).read_bytes()).hexdigest()!=h:
        raise ValueError(n)
if not 0<r["new"]<r["old"] or r["human"]!="unmeasured" or r["adopted"]:
    raise ValueError("Unsubstantiated conclusion")
if hashlib.sha256(Path("Wiki/Compatibility.lean").read_bytes()).hexdigest()!=r["lean"]:
    raise ValueError("Proof differs")
if not r["scenario"]["recovered"] or not r["scenario"]["refused"]:
    raise ValueError("Missing evidence")
subprocess.run([sys.executable,"-B","Build/journey/cli.py","--help"],capture_output=True,check=True)
print("JOURNEY_OK")
'''


def run(d,*args):
    p=subprocess.run([sys.executable,"-B","-X","utf8",*args],cwd=d,encoding="utf8",capture_output=True,timeout=135)
    if p.returncode:raise ValueError((p.stderr+p.stdout)[-400:])
    return p.stdout


def build(version,dest):
    if dest.exists():raise ValueError("Use a new folder")
    code=version.replace(".","")
    src=HERE/"evidence"/version
    rec=json.loads((src/"verified.json").read_bytes())
    if rec["version"]!=version:raise ValueError("Version mismatch")
    run(ROOT,"scripts/seed.py","init","--target",str(dest))
    flow=".ops/flow.py"
    run(dest,".delivery/delivery.py","prepare")
    for sub in ["Build/journey","Build/ops","Tools"]:
        (dest/sub).mkdir(parents=True)
    for name in rec["implementation"]:
        shutil.copyfile(HERE/name,dest/"Build/journey"/name)
    for name in ("identity.py","records.py"):
        shutil.copyfile(ROOT/"ops"/name,dest/"Build/ops"/name)
    if "risks" in rec:
        old="journey/evidence/2.5/verified.json"
        (dest/"Build"/old).parent.mkdir(parents=True)
        shutil.copyfile(ROOT/old,dest/"Build"/old)
    (dest/"Tools/check.py").write_bytes(CHECK.encode())
    for name in ("verified.json","Compatibility.lean"):
        shutil.copyfile(src/name,dest/"Wiki"/name)
    trial=json.loads((HERE/"field"/(code+("c.json" if code in ("22","24","25","26") else "b.json"))).read_bytes())
    title="노드 계약 "+version
    run(dest,".ops/start.py","STEP-"+code.upper(),title,"하네스의 작동 경로와 변경 전후를 확인합니다.",
        "Tools/check.py","JOURNEY_OK","Wiki/verified.json","Wiki/Compatibility.lean")
    spec=dest/"Work/project.json"
    obj=json.loads(spec.read_bytes())
    index=dest/"Wiki/index.html"
    previous=rec["previous"]
    goal={"2.6r":"현재 인도 상태·실행 지문·사람 수락·이전 위키 과제 조작 변화와 다음 확인 명령을 한 번에 읽습니다. 아래 위험 비교는 2.6 과제를 재시험한 결과입니다.",
          "2.6":"현재 인도 상태·제품 실행 지문·사람 수락 상태와 2.5 위키 검사 과제의 조작 변화를 한 번에 조회합니다. 이 판만으로 후속 승급을 확정할 수 없습니다.",
          "2.2":"현재 인도 상태와 최근 제품 실행 지문을 확인합니다. 진단은 허용 조건을 안내하며 자동으로 복구하지 않습니다.",
          "2.3":"현재 인도 상태와 모듈에 직접·간접으로 연결된 항목과 검사 파일을 찾습니다. 영향 미리보기만으로 인도를 승인할 수 없습니다.",
          "2.4":"모듈의 영향과 연결된 검사 노드 자체의 수락 조건·근거·미확인 영역을 함께 찾습니다. 새 요구는 확인 전까지 UNKNOWN입니다.",
          "2.5":"모듈의 영향을 미리 보고 검사 버튼으로 check를 실행한 뒤 판정과 제품 실행 지문을 확인합니다. 이 페이지는 저장된 기록입니다. 아래 명령으로 여는 로컬 위키에서만 조작할 수 있습니다."}[version]
    article=html.escape(trial["new_steps"][0])
    body=["<article><h2>검사한 명령</h2><p>하네스 루트에서 실행합니다. 예제 경로와 노드 ID를 본인의 검증된 프로젝트 루트와 등록된 ID로 바꾸세요.</p>",
          "<p><code>"+article+"</code></p><p>독립 과제에서 명령 실행, 버튼 클릭과 필수 문서 열기 횟수를 셌습니다. 실제 사용자의 이해도와 수락은 미측정입니다.</p>"]
    obj["required_jobs"]=["DOC-"+code.upper()]
    for key,label in [("old",previous+"에서 같은 목표에 필요한 사용자 조작은 {value}회입니다."),
                      ("new",version+"에서 같은 목표에 필요한 사용자 조작은 {value}회입니다."),
                      ("counterexamples","승격 조건을 어긴 반례 {value}건을 거부했습니다.")]:
        obj["logic"]["sources"].append(dict(id=key,test="TEST",file="Wiki/verified.json",path=[key],label=label))
        obj["logic"]["steps"].append(dict(id=key,subject=key,value=rec[key],after=["test/TEST"],inline=True))
        body.append('<p data-claim="'+key+'">'+label.format(value=rec[key])+'</p>')
    if "impact" in rec:
        body.append("<p>다음은 별도의 다중 검사 실험입니다. 선별 대상 밖의 실패는 전체 검사에서만 발견했습니다.</p>")
        for key,path,label in [("cases",["impact","cases","$length"],"선별과 전체를 대조한 시험은 {value}건입니다."),
                               ("differences",["impact","differences"],"선별과 전체의 판정이 다른 시험은 {value}건입니다.")]:
            val=len(rec["impact"]["cases"]) if key=="cases" else rec["impact"]["differences"]
            obj["logic"]["sources"].append(dict(id=key,test="TEST",file="Wiki/verified.json",path=path,label=label))
            obj["logic"]["steps"].append(dict(id=key,subject=key,value=val,after=["test/TEST"],inline=True))
            body.append('<p data-claim="'+key+'">'+label.format(value=val)+'</p>')
    if "risks" in rec:
        body.append("<h2>서로 독립적인 승급 조건</h2><p>동일 회귀의 시간은 교차 반복 중앙값으로 비교했습니다. 추가 검사 시간은 별도로 기록합니다. 읽기 비용은 100열 30행에서 필수 답이 나온 줄의 끝까지 셌습니다. 실제 이해도는 측정하지 않았습니다.</p>")
        for key,path,label in [
                ("coverage",["cost","covered"],"모든 실행에서 같은 검사 {value}건이 끝났습니다."),
                ("missed",["dependencies","misses_before"],"선별만으로는 실제 문서 결함을 놓친 경우가 {value}건입니다."),
                ("after",["dependencies","misses_after"],"관측과 대조해 검사 범위를 확대한 뒤 누락은 {value}건입니다."),
                ("reading",["metrics","previous","read"],"직전판에서 답을 찾기까지 {value}행입니다."),
                ("lines",["metrics","candidate","read"],"후보에서 답을 찾기까지 {value}행입니다."),
                ("orders",["interactions","cases"],"개인 개발 프로젝트에서 대조한 입력 순서는 {value}종입니다."),
                ("unknowns",["interactions","ambiguous_pairs"],"같은 표시 상태에서 복구 결과가 다른 입력 쌍은 {value}개입니다.")]:
            path=["risks","facts",*path]
            val=rec
            for k in path:val=val[k]
            obj["logic"]["sources"].append(dict(id=key,test="TEST",file="Wiki/verified.json",path=path,label=label))
            obj["logic"]["steps"].append(dict(id=key,subject=key,value=val,after=["test/TEST"],inline=True))
            body.append('<p data-claim="'+key+'">'+label.format(value=val)+'</p>')
        body.append("<p>이동 이력을 모르면 복구 결과는 UNKNOWN입니다. 개정은 독립적으로 확인한 입력과 실행판에만 한정합니다. 선별만으로 인도할 수 없으며, 사용자의 수락이나 공개 권한을 부여하지 않습니다.</p>")
    if "guide" in rec:
        body.append("<h2>다음 명령까지 찾는 추가 과제</h2><p>사용할 수 있는 명령 목록과 현재 권장하는 다음 명령을 구분했습니다. 필수 검사에 연결된 예외를 로컬 위키에서도 확인했습니다.</p>")
        for name,label in [("previous","직전판에서 다음 검사 명령까지 {value}행입니다."),("candidate","이번 판에서 다음 검사 명령까지 {value}행입니다.")]:
            key="guide"+name
            path=["guide",name,"read"]
            obj["logic"]["sources"].append(dict(id=key,test="TEST",file="Wiki/verified.json",path=path,label=label))
            obj["logic"]["steps"].append(dict(id=key,subject=key,value=rec["guide"][name]["read"],after=["test/TEST"],inline=True))
            body.append('<p data-claim="'+key+'">'+label.format(value=rec["guide"][name]["read"])+'</p>')
    for row in sorted(HERE.glob("evidence/*/verified.json")):
        r=json.loads(row.read_bytes())
        if r["version"]>version:continue
        node="V"+r["version"].replace(".","").upper()
        name="명령 "+r["version"]
        field=json.loads((HERE/"field"/(node[1:].lower()+("c.json" if node in ("V22","V24","V25","V26") else "b.json"))).read_bytes())
        obj["objects"].append(dict(id=node,type="Module",title=name,purpose=field["new_steps"][0],
             source="Wiki/verified.json",criteria="같은 목표의 정보와 보호 조건을 보존하며 조작 수를 줄입니다.",
             owner="메인 에이전트",next="해당 판의 기준 명령과 결과를 확인하세요.",limit="사용자 체감 미측정",tests=["TEST"],aliases=[name]))
        obj["relations"].append([node,"검증","TEST","inferred_by_static_analysis"])
    body.append('<p><a href="verified.json">판정과 반례</a> · <a href="Compatibility.lean">호환성 증명 원문</a></p></article>')
    index.write_bytes(index.read_text("utf8").replace("REPLACE_BEFORE_DELIVERY",
        "단일 로컬 역할로 시험했습니다. "+goal+" 명령 기록은 노드맵의 모듈에서 버전별로 읽으세요.").replace(
        "<h1>사용법</h1>","<h1>"+title+"</h1>").replace("</main>","".join(body)+"</main>").encode())
    spec.write_bytes((json.dumps(obj,ensure_ascii=False,indent=2)+"\n").encode())
    for args in [("outline",),("draft",),("bootstrap","exercise")]:
        run(dest,flow,*args)
    print(dest.name,"draft and bootstrap ready")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("version")
    p.add_argument("target",type=Path)
    a=p.parse_args()
    build(a.version,a.target.resolve())
