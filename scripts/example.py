"""Prepare a separate, never-overwritten example for the README workflow."""
from pathlib import Path
import argparse
import json
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
CHECKER='''from pathlib import Path
import json
import runpy
safe=runpy.run_path("Build/port.py")["safe"]
data=json.loads(Path("Wiki/results.json").read_bytes())
if len(data["cases"])!=3:
    raise ValueError("Missing cases")
for case in data["cases"]:
    if safe(case["closed"]) is not case["safe"]:
        raise ValueError("Recorded result differs")
if safe([]) or safe([True,False]) or not safe([True,True]):
    raise ValueError("Port behavior changed")
print("PORT_OK")
'''

def create(target):
    if target.exists():raise FileExistsError("Choose a new directory")
    def run(cwd,*args):
        subprocess.run([sys.executable,"-X","utf8","-B",*args],cwd=cwd,check=True)
    run(ROOT,"scripts/seed.py","init","--target",str(target))
    run(target,".delivery/delivery.py","prepare")
    for name in ("Build","Tools"):(target/name).mkdir()
    (target/"Build/port.py").write_text("def safe(closed):\n    return bool(closed) and all(closed)\n","utf8")
    (target/"Tools/check.py").write_text(CHECKER,"utf8")
    cases=[dict(closed=inputs,safe=value) for inputs,value in (([],False),([True,False],False),([True,True],True))]
    (target/"Wiki/results.json").write_text(json.dumps(dict(cases=cases),indent=2),"utf8")
    page=target/"Wiki/index.html"
    page.write_text(page.read_text("utf8").replace("REPLACE_BEFORE_DELIVERY",
        "수문이 하나 이상 있고 모두 닫혀야 안전합니다. 수문이 없거나 하나라도 열려 있으면 위험합니다."),"utf8")
    run(target,".ops/start.py","PORT","개인 개발 프로젝트","모든 수문을 닫아 항구를 지킵니다.","Tools/check.py","PORT_OK","Wiki/results.json","--kind","game")
    spec=target/"Work/project.json"
    p=json.loads(spec.read_bytes())
    p["logic"]["sources"].append({"id":"cases","test":"TEST","file":"Wiki/results.json","path":["cases","$length"],
                                "label":"등록한 수문 사례는 {value}건입니다."})
    p["logic"]["steps"].append({"id":"cases","subject":"cases","value":3,"inline":True,"after":["test/TEST"]})
    spec.write_text(json.dumps(p,ensure_ascii=False,indent=2),"utf8")
    page.write_text(page.read_text("utf8").replace("</article>",'<p data-claim="cases">등록한 수문 사례는 3건입니다.</p></article>'),"utf8")
    print("Isolated trial: run outline, draft, then .ops/flow.py bootstrap exercise. "
          "A reader must return Work/review.json and Wiki/index.html under READ-1 before seal.")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target",type=Path)
    try:create(parser.parse_args().target.absolute())
    except (OSError,subprocess.CalledProcessError) as e:sys.exit("BLOCKED · "+str(e))
