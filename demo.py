"""A replayable, read-only example of a verified module. No installation authority is exported."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import shutil
import webbrowser

ROOT=Path(__file__).resolve().parent
PRODUCT=ROOT/"Demo"
RECEIPT="83183b2f501014f722004fcef08c63f31f0bd4a429fca477b8dcbc980b9b6299"


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def require(condition,message):
    if not condition:
        raise ValueError(message)


def replay():
    path=PRODUCT/"record.json"
    require(not path.is_symlink() and sha(path)==RECEIPT,"예제 인도 기록이 변경됐습니다.")
    data=json.loads(path.read_bytes())
    actual={}
    for folder in ("Build","Tools","Wiki"):
        for item in (PRODUCT/folder).rglob("*"):
            require(not item.is_symlink() and not item.is_junction(),"예제에 외부 경로가 있습니다.")
            if item.is_file() and "__pycache__" not in item.parts:
                actual[item.relative_to(PRODUCT).as_posix()]=sha(item)
    require(actual==data["files"] and actual,"예제 파일이 인도본과 다릅니다.")
    require(data["delivery"]=="eligible_local" and data["human"]=="pending" and data["head"]["kind"]=="finished",
            "확인된 기록이 없습니다.")
    with tempfile.TemporaryDirectory() as directory:
        temp=Path(directory)
        for key,h in actual.items():
            source=PRODUCT/key
            target=temp/key
            target.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(source,target)
            require(sha(target)==h,"실행 중 예제 입력이 바뀌었습니다.")
        check=subprocess.run([sys.executable,"-B","-X","utf8","Tools/check.py"],cwd=temp,capture_output=True,
                             encoding="utf8",timeout=90)
        require(check.returncode==0 and data["marker"] in check.stdout,"제품 검사 실패")
        require(sha(temp/"Wiki/trace.json")==actual["Wiki/trace.json"],"표본과 현재 실행이 다릅니다.")
    return data


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wiki",action="store_true",help="Open the offline example node map")
    parser.add_argument("--check",action="store_true",help="Show the replay receipt and verified source hashes")
    args=parser.parse_args()
    data=replay()
    live=any((PRODUCT/key).exists() for key in (".ops",".delivery","Work",".harness-release.json",".harness-seed.json",".harness"))
    if live:require((PRODUCT/".ops/flow.py").is_file(),"설치가 불완전합니다. 원본을 확인하세요.")
    if live:
        sys.path.insert(0,str(ROOT/"journey"))
        from cli import diagnose
        current=diagnose(PRODUCT,"MOD")
        require(current["delivery"]==data["delivery"] and current["snapshot"]==data["snapshot"] and
                current["run_head"]==data["head"] and current["next"]["action"]=="check","현장 지문이 다릅니다.")
    print("MOD  /  한 수 되돌리기     Z")
    print("연료가 0이어도 위치·부표·연료를 한 수씩 복원합니다. 이력이 남으면 반복할 수 있습니다.")
    print("입항을 마쳤거나 이력이 없으면 그대로입니다. 이력을 모르면 결과도 미확인입니다.")
    print("D A D A Z   ·   연료 0 → 1   ·   이동 재개   ·   입항은 보장하지 않습니다.")
    print("현장 원본 인도 "+data["delivery"]+" · 사람 수락 "+data["human"])
    print("제품 실행 "+data["head"]["hash"])
    print("현장 원본에서 다음 근거 대조   py -3.12 -B .ops/flow.py check")
    print(f'이 사본의 제품 검사 통과 · {data["cases"]}개 입력 순서 · 현장 권한 이전 없음')
    print("자세한 기록   py -3.12 -B demo.py --check     지도   py -3.12 -B demo.py --wiki")
    if args.check:print(json.dumps(data,ensure_ascii=False,indent=2))
    if args.wiki:
        require(webbrowser.open((PRODUCT/"Wiki/objects.html").as_uri()+"#node-MOD"),"기본 브라우저를 열 수 없습니다.")


if __name__=="__main__":
    try:main()
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as exc:
        sys.exit("검증 보류 · "+str(exc))
