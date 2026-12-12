"""Read available entry points without importing or running any supplied project code."""
import argparse
import ast
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"ops"))
from records import safe, key
from identity import inventory

PIN = "bc718a22480dfead241ae2aa0324b95e4f114c047e65a4b92fee73a42487eb95"
LOCAL = {
    "journey/cli.py":"00877604a6067892428cc9c759e029a2cee181fdc6fd9a06d76961140c68d68e",
    "journey/now.py":"0490f9a1dfd0c0fb3afd3ee64a220cbfdfdcc36a729f1a7d22f8adede606c345",
    "journey/desk.py":"006a49c239ebf5718c0f58e2c2949530ec117dd64f93bf2ec3a2e09ded42f560",
    "journey/panel.html":"2301cb0dcd5965c6102414e03d786dd139e32b7a21119af212b564f216582f22",
}
STANDARD = ("show","diagnose","impact","explore","desk","brief","guide","summary","now")


def choices(data, name):
    """Only literal parser choices. Reject dynamic, duplicate and ambiguous declarations."""
    if len(data)>200000:
        raise ValueError("Oversized entry")
    calls=[node for node in ast.walk(ast.parse(data)) if isinstance(node,ast.Call)
           and isinstance(node.func,ast.Attribute) and node.func.attr=="add_argument"
           and node.args and isinstance(node.args[0],ast.Constant) and node.args[0].value==name]
    call,=calls
    item,=[kw.value for kw in call.keywords if kw.arg=="choices"]
    words=ast.literal_eval(item)
    if (not isinstance(words,(list,tuple)) or not words or
        any(not isinstance(w,str) or not w.isascii() or not w.isidentifier() for w in words)
        or len(set(words))!=len(words)):
        raise ValueError("Invalid command list")
    return tuple(words)


def entry(root,path):
    f=safe(root,path)
    if not f.is_file() or f.stat().st_size>200000:
        raise ValueError("No bounded entry")
    return f.read_bytes()


ERRORS=(OSError,ValueError,KeyError,TypeError,RuntimeError,SyntaxError,UnicodeError,OverflowError)


def inspect(root,tool=ROOT,bundle="Tools/portcli/cli.py"):
    info=dict(project=[],harness=[],declared=[],bundled="absent",commands=[],installation=None,
              accepted=False,adopted=False,verification="not_run")
    try:
        target=safe(root,bundle)
        if target.exists():
            data=entry(root,bundle)
            info["declared"]=[item for item in choices(data,"action") if item in STANDARD]
            info["bundled"]="declaration_only"
    except ERRORS:
        info["bundled"]="unknown"
    try:
        if inventory(root)["sha256"]!=PIN:
            return info
        data=entry(root,".ops/flow.py")
        if sha256(data).hexdigest()!="a1db7c6fbf4158ee7d240c71e579df1571ecc5ce2496bb62ce4ffefd8bfa5e14":
            return info
        verbs=choices(data,"cmd")
        if "ready" not in verbs:
            return info
        info.update(project=list(verbs),installation=PIN)
        info["commands"].append("프로젝트 폴더 · py -3.12 -B .ops/flow.py ready")
    except ERRORS:
        return info
    try:
        files={name:entry(tool,name) for name in LOCAL}
        if any(sha256(data).hexdigest()!=LOCAL[name] for name,data in files.items()):
            return info
        actual=choices(files["journey/cli.py"],"action")
        if actual!=STANDARD:
            return info
        info["harness"]=list(actual)
        plan=safe(root,"Work/project.json")
        if plan.exists():
            spec=json.loads(entry(root,"Work/project.json"))
            names=[key(obj["id"]) for obj in spec["objects"]]
            if len(set(names))!=len(names):raise ValueError("Duplicate ID")
            modules=[obj["id"] for obj in spec["objects"] if obj.get("type")=="Module" or
                     ("type" not in obj and obj["id"]=="MOD")]
            info["modules"]=modules
            for name in modules:
                info["commands"].append(f"하네스 폴더 · py -3.12 -B journey/cli.py now {name} --project <프로젝트경로>")
        else:
            info["setup"]="프로젝트 설정 전 · py -3.12 -B .delivery/delivery.py prepare 후 py -3.12 -B .ops/start.py --help"
    except ERRORS:
        pass
    return info


def explain(info):
    if not info["installation"]:
        return "설치 미확인 · 원본 지문과 설치 폴더를 먼저 확인하세요. 실행 명령은 보류합니다."
    lines=["지금 상태를 확인하려면 해당 폴더에서 실행하세요.",*info["commands"]]
    if "setup" in info:lines.insert(0,info["setup"])
    if not info["harness"]:
        lines.append("하네스 파일 미확인 · 프로젝트에 설치한 도구만 안내합니다.")
    if info["bundled"]!="absent":
        lines.append("동봉 도구는 프로젝트 전용 진입점과 사용 조건을 먼저 확인하세요.")
    lines.append("설치와 명령 목록만 대조했습니다. 제품 검사와 사람의 수락은 별도입니다.")
    return "\n".join(lines)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description="설치와 현재 하네스의 명령을 분리합니다.")
    parser.add_argument("--project",type=Path,required=True)
    parser.add_argument("--bundle",default="Tools/portcli/cli.py",help="프로젝트 안에서 읽을 동봉 CLI 상대 경로")
    parser.add_argument("--details",action="store_true",help="동봉 파일의 선언과 실제 안내를 별도로 읽습니다.")
    args=parser.parse_args()
    view=inspect(args.project.absolute(),bundle=args.bundle)
    print(json.dumps(view,indent=2,ensure_ascii=False) if args.details else explain(view))
    sys.exit(0 if view["installation"] else 1)
