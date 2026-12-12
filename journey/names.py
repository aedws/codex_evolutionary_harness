"""An executable change request in a fresh exercise. No account, existing project or acceptance."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from trial_data import CASES, CHECKER, CODE, ROOT, SOURCE, digest, need, write

REQUEST = "명단을 내보낼 때 이름 양끝의 공백만 지워 주세요."
KEEP = "이름 안의 공백과 도시 칸은 그대로 둡니다."
LIMIT = "중복 열 이름과 다른 문자 인코딩은 확인하지 않았습니다."
QUESTION = "도시 칸도 바뀌었나요?"
CASES9 = CASES + [
    {"csv": "name,city\n  이 하나  , 부산 \n", "json": [{"name":"이 하나","city":" 부산 "}]},
    {"csv": "name,city\n   ,서울\n", "json": [{"name":"","city":"서울"}]},
    {"csv": "city\n 전주 \n", "json": [{"city":" 전주 "}]},
]
PATCH = 'for row in rows:\n    if "name" in row:\n        row["name"] = row["name"].strip(" ")\n'
RESULT = CODE.replace("print(",PATCH+"print(")
CHECK = CHECKER.replace("!= 6:", "!= 9:")


def launch(root, file, stdin="", code=0):
    p=subprocess.run([sys.executable,"-B","-X","utf8",file],input=stdin,cwd=root,
                     capture_output=True,encoding="utf8",timeout=25)
    need(p.returncode==code,(file,p.returncode,p.stderr[:140]))
    return (p.stderr if code else p.stdout).strip()


def compare(root):
    # The same tests, files and request are supplied on both paths.
    for folder in ("Build","Tools","Wiki"):
        (root/folder).mkdir(exist_ok=True)
    write(root/SOURCE,CODE)
    write(root/"Tools/check.py",CHECK)
    write(root/"Wiki/results.json",{"cases":CASES9})
    sample=CASES9[6]["csv"]
    def read():
        return dict(sha=digest(root/SOURCE),row=json.loads(launch(root,SOURCE,sample))[0])
    old=read()
    old["test"]=launch(root,"Tools/check.py",code=1)
    need(old["test"]=="Unexpected conversion","Expected the old behavior to miss the new requirement")
    write(root/SOURCE,RESULT)
    new=read()
    new["test"]=launch(root,"Tools/check.py")
    need(old["row"]=={"name":"  이 하나  ","city":" 부산 "} and new["row"]==CASES9[6]["json"][0]
         and new["test"]=="EXPORT_OK","Wrong export")
    return dict(before=old,after=new,change=PATCH,file=SOURCE,cases=len(CASES9),
                checker=digest(root/"Tools/check.py"),inputs=digest(root/"Wiki/results.json"))


def create(out):
    from probe import invoke, flow, fixture_review
    out.mkdir()
    manual=out/"manual"
    manual.mkdir()
    pair=compare(manual)
    root=out/"Names"
    invoke(ROOT,["scripts/seed.py","init","--target",str(root)])
    invoke(root,[".delivery/delivery.py","prepare"])
    need(compare(root)==pair,"Unmatched cases")
    page=root/"Wiki/index.html"
    intro=page.read_text("utf8").replace("REPLACE_BEFORE_DELIVERY",REQUEST+" "+KEEP+" "+LIMIT)
    write(page,intro.replace("</article>",'<p data-claim="names">명단 검사에 쓴 입력은 9가지입니다.</p></article>'))
    invoke(root,[".ops/start.py","NAMES","명단 내보내기",REQUEST,
                 "Tools/check.py","EXPORT_OK","Wiki/results.json"])
    path=root/"Work/project.json"
    plan=json.loads(path.read_bytes())
    cards={item["id"]:item for item in plan["objects"]}
    cards["MOD"].update(source=SOURCE,purpose=QUESTION,criteria=KEEP,limit=LIMIT,
                        next="검사 근거에서 내보낸 값과 입력을 확인하세요.")
    cards["TEST"].update(criteria="기존 입력과 공백이 있는 새 입력을 함께 검사합니다.",limit=LIMIT)
    cards["DEC"].update(purpose="영문 name 열의 양끝에서 일반 공백만 제거합니다.",criteria=KEEP)
    plan["logic"]["sources"].append(dict(id="names",test="TEST",file="Wiki/results.json",
         path=["cases","$length"],label="명단 검사에 쓴 입력은 {value}가지입니다."))
    plan["logic"]["steps"].append(dict(id="names",subject="names",value=9,inline=True,after=["test/TEST"]))
    write(path,plan)
    flow(root,"outline")
    flow(root,"draft")
    flow(root,"bootstrap","exercise")
    fixture_review(root)
    flow(root,"seal",flow(root,"plan")["digest"])
    state=flow(root,"run")
    proof=flow(root,"proof")
    def ask(action):
        return invoke(ROOT,["journey/cli.py",action,"MOD","--project",str(root)])
    detail=json.loads(ask("explore"))
    view=detail["exploration"]
    node=detail["node"]
    need(view["verified_for"]==state["snapshot"]==proof["snapshot"] and node["guarantee"]==KEEP
         and view["coverage"]["required"]==["TEST"] and LIMIT in view["unknown"],"Wrong node")
    wiki=root/"Wiki/objects.html"
    need(all(w in wiki.read_text("utf8") for w in [QUESTION,KEEP,LIMIT,REQUEST]),"Incomplete map")
    saved=wiki.read_bytes()
    wiki.unlink()  # Only the generated test projection in the newly created exercise.
    head=flow(root,"head")["hash"]
    flow(root,"repair",head)
    need(wiki.read_bytes()==saved and digest(root/SOURCE)==pair["after"]["sha"],"Wrong recovery scope")
    record=dict(request=REQUEST,question=node["intent"],answer=node["guarantee"],unknown=node["lookup"]["unknown"][0] if "lookup" in node else node["UNKNOWN"][0],
                coverage=view["coverage"],map=digest(wiki),snapshot=state["snapshot"],head=head,
                proof=proof["sha256"],repair="objects.html",mode="synthetic review",human=detail["human"],
                now=ask("now").strip(),**pair)
    write(out/"names.json",record)
    return record


def validate_record(record):
    payload=json.dumps(record,sort_keys=True,separators=(",",":")).encode()
    need(sha256(payload).hexdigest()=="6d704a198f213b7d6df4e4c2079259453bd81853e4fe6fea14d4586e688c49cf",
         "The saved exercise changed. Verify the source and restore the reviewed record.")


def replay(record):
    validate_record(record)
    show_results(record)


def show_results(record):
    from now import current
    with tempfile.TemporaryDirectory() as d:
        proof=compare(Path(d))
    need(proof=={k:record[k] for k in proof} and record["now"]==current()
         and [record[k] for k in ("request","question","answer","unknown")]==[REQUEST,QUESTION,KEEP,LIMIT]
         and record["human"]=="pending" and record["mode"]=="synthetic review"
         and record["coverage"]["required"]==["TEST"] and record["repair"]=="objects.html",
         "Saved story differs")
    print("격리 시연 · "+REQUEST)
    for key in ["before","after"]:
        print(record[key]["test"],json.dumps(record[key]["row"],ensure_ascii=False))
    print(QUESTION,KEEP)
    print("미확인 · "+LIMIT)
    print("복원한 파일 · Wiki/objects.html")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create",type=Path,help="Create a fresh exercise with an independent wiki")
    args=parser.parse_args()
    if args.create:
        show_results(create(args.create.resolve()))
    else:
        replay(json.loads((ROOT/"Wiki/names.json").read_bytes()))
