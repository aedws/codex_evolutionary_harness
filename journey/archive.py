"""Export reviewed public projections without copying internal project or agent journals."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import zipfile

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def archive(folder,version):
    root=Path(__file__).resolve().parent
    base=root/"evidence"/version
    bundle=folder/("Capsule-"+version.replace(".","")+".zip")
    def check(*args):
        result=subprocess.check_output([sys.executable,"-B","-X","utf8",*args],cwd=folder)
        return json.loads(result)
    attested=check(".delivery/delivery.py","check",bundle.name)
    proof=check(".ops/flow.py","proof")
    ready=check(".ops/flow.py","ready")
    if ready["snapshot"]!=proof["snapshot"] or attested["sha256"]!=sha(bundle):raise ValueError("Snapshot mismatch")
    destination=base/"Wiki"
    destination.mkdir(exist_ok=True)
    def save(p,raw):
        if p.exists() and p.read_bytes()!=raw:raise ValueError("Preserve prior record "+p.name)
        if not p.exists():p.write_bytes(raw)
    with zipfile.ZipFile(bundle) as z:
        for path in sorted((folder/"Wiki").iterdir()):
            if path.is_file():
                data=path.read_bytes()
                if z.read("Wiki/"+path.name)!=data:raise ValueError(path.name)
                save(destination/path.name,data)
    save(base/"delivery.json",(json.dumps(dict(bundle=attested,proof=proof["sha256"],ready=ready,
        human="pending",input_review=sha(folder/"Work/review.json"),handoffs=sha(folder/"Work/agents.jsonl")),
        indent=2,ensure_ascii=False)+"\n").encode())
    print(sha(bundle))

if __name__=="__main__":
    archive(Path(sys.argv[2]).resolve(),sys.argv[1])
