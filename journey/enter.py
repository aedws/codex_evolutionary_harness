"""Local, read-only first visit. The address identifies the tool, never a permission."""
from pathlib import Path
import argparse, json, hashlib, ast
from cli import summary, installed, safe

ADDRESS="https://github.com/aedws/codex_evolutionary_harness"
QUESTIONS=["누구의 어떤 일을 줄일까요?", "어떤 입력에서 무엇을 기대하나요?",
           "바꿔도 되는 부분과 허용 손실은 어디까지인가요?"]

def visit(root, address, answers, resume=None):
    if address.rstrip("/").removesuffix(".git")!=ADDRESS:
        raise ValueError("다른 저장소입니다.")
    if not root.is_dir() or root.is_symlink() or root.is_junction():
        raise ValueError("로컬 작업 폴더를 확인하세요.")
    state=dict(execution=False,approval=False,intent="기록되지 않은 의도는 미확인",
               coverage="최상위 및 Build·Tools의 Python 원본 각 256 KiB 이하, 하위 폴더 제외")
    entries=[p for p in root.iterdir() if p.name not in {".git",".gitignore"}]
    if not entries:
        state.update(mode="new",interview=dict(zip(QUESTIONS,answers)),
                     preview=[answers[0] or "목적 미결정",answers[1] or "입력 예 → 예상 결과 미결정",
                              answers[2] or "허용 손실 미결정 · 적용 보류"])
        return state
    debt=[]
    files={}
    for folder in (root,safe(root,"Build"),safe(root,"Tools")):
        if not folder.is_dir():continue
        for path in sorted(folder.glob("*.py")):
            rel=path.relative_to(root).as_posix()
            item=safe(root,rel)
            if not item.is_file() or item.stat().st_size>262144:
                debt.append([rel,"검토 범위 밖"])
                continue
            raw=item.read_bytes()
            files[rel]=hashlib.sha256(raw).hexdigest()
            try:ast.parse(raw)
            except (SyntaxError,ValueError):debt.append([rel,"문법 확인 필요"])
            if b"TODO" in raw or b"FIXME" in raw:debt.append([rel,"미결 표시"])
    for rel in ("Work/project.json","Work/runs.jsonl","Wiki/index.html"):
        if not safe(root,rel).is_file():debt.append([rel,"근거 없음"])
    state.update(mode="existing",files=files,review=debt,health="검토 필요" if debt else "정적 확인만 완료")
    if resume:
        installed(root)
        status,text=summary(root,resume)
        state.update(current=status==0,report=text)
    return state

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("address")
    p.add_argument("--project",type=Path,default=Path.cwd())
    p.add_argument("--resume")
    for name in ("goal","example","loss"):p.add_argument("--"+name)
    a=p.parse_args()
    print(json.dumps(visit(a.project.absolute(),a.address,[a.goal,a.example,a.loss],a.resume),
                     ensure_ascii=False,indent=2))
