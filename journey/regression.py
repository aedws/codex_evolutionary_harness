"""Replay the protected 2.0 suite and remember exactly which cases ran."""
from pathlib import Path
import hashlib
import json
import math
import subprocess
import sys
from bench import trial

CASES="275c6bb063b878ffc245866ec7171ed78f14a15bc295b71e26c3fdfedc203672"


def coverage(row):
    return (set(row)=={"ids","count","seconds","workers","skips","retries"} and
            all(type(row[k]) is int for k in ["count","workers","skips","retries"]) and
            type(row["seconds"]) in (int,float) and math.isfinite(row["seconds"]) and row["ids"]==CASES and row["count"]==236 and row["skips"]==row["retries"]==0 and
            row["seconds"]>0 and row["workers"] in (1,2))

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = "a02af3ff85ba82229ebaf333750560f96cc9ba51"
SEED = "6b978ebd7d0be205634b5609e18f0b95f86f9dde"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def protected():
    paths = ["seed","seed-manifest.json","ops","standards","scripts","tests","promotion","installation.json",
             "Work/suite.py","Work/samples.py","examples"]
    for commit, names in [(SEED,paths[:2]),(BASE,paths)]:
        if git("diff","--name-only",commit,"--",*names).strip():
            raise ValueError("Baseline implementation or checks changed")
    return git("rev-parse", BASE+"^{tree}").decode().strip()


def replay(version):
    tree = protected()
    prompt = HERE/"reports"/(version.replace(".","")+"-pre.html")
    spec = hashlib.sha256(prompt.read_bytes()).hexdigest()
    outcome=trial(ROOT,2)
    if not coverage(outcome):raise ValueError("Changed coverage")
    if protected()!=tree or hashlib.sha256(prompt.read_bytes()).hexdigest()!=spec:
        raise ValueError("Inputs changed")
    return dict(version=version,baseline=BASE,seed=SEED,tree=tree,pre=spec,suite=outcome)


if __name__=="__main__":
    version = sys.argv[1]
    out = HERE/"evidence"/version/"base.json"
    out.parent.mkdir(parents=True,exist_ok=True)
    record = replay(version)
    with out.open("x",encoding="utf8",newline="\n") as f:
        json.dump(record,f,ensure_ascii=False,indent=2)
        f.write("\n")
    print(record["suite"])
