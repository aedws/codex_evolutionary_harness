"""Rebuild a source-only inspection copy. Never relocate a live authority database."""
import argparse
from pathlib import Path, PurePosixPath
import json
import subprocess
import sys
from cli import ROOT, installed, call, read_json, require
from records import safe, sha


def relative(name):
    path=PurePosixPath(name)
    require(path.as_posix()==name and not path.is_absolute()
            and all(not k.startswith(".") and k not in {"__pycache__","Work"} for k in path.parts)
            and path.parts[0] in ("Build","Wiki","Tools")
            and name not in ("Wiki/objects.html","Wiki/ui.json")
            and path.suffix not in (".lck",".sqlite3",".pyc"),"Non-portable input "+name)
    return path


def source(root):
    ready=call(root,"check")
    require(ready["status"]=="verified","Verify before preparing the copy")
    plan=read_json(root,"Work/project.json")
    receipt=read_json(root,"Work/review.json")
    require(receipt["bootstrap"]["scope"]=="exercise","Only isolated exercises can be exported")
    files={}
    for name,digest in receipt["sources"].items():
        if name in ("Work/access.json",".harness-seed.json",".harness-release.json") or name.startswith(".delivery/"):continue
        if name!="Work/project.json":relative(name)
        require(sha(safe(root,name))==digest,"Source changed")
        files[name]=digest
    require("Work/project.json" in files and "Wiki/index.html" in files and
            any(n.startswith("Build/") for n in files),"Missing project inputs")
    return ready["snapshot"],files


def rebuild(root,new):
    require(not new.exists() and not new.is_symlink() and not new.is_junction()
            and not new.resolve().is_relative_to(root.resolve()),"Use a new sibling directory")
    snapshot,files=source(root)
    subprocess.run([sys.executable,"-B","-X","utf8","scripts/seed.py","init","--target",str(new)],
                   cwd=ROOT,check=True,capture_output=True,timeout=90)
    installed(new)
    for name,digest in sorted(files.items()):
        dest=safe(new,name)
        dest.parent.mkdir(parents=True,exist_ok=True)
        with dest.open("xb") as stream:stream.write(safe(root,name).read_bytes())
        require(sha(dest)==digest,"Copied bytes differ")
    require(source(root)==(snapshot,files),"Input changed during export")
    require(not any((new/k).exists() for k in (".harness",".local","Work/access.json","Work/agents.jsonl",
                    "Work/review.json","Work/runs.jsonl","Wiki/objects.html")),"Unexpected authority")
    return dict(source=snapshot,files=len(files),delivery="blocked",authority=False,
                next="사본에서 입력을 확인하고 outline, draft, bootstrap exercise와 별도 독립 검토를 진행하세요.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project",type=Path)
    parser.add_argument("destination",type=Path)
    args=parser.parse_args()
    try:print(json.dumps(rebuild(args.project.absolute(),args.destination.absolute()),ensure_ascii=False))
    except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError) as exc:sys.exit("BLOCKED · "+str(exc))
