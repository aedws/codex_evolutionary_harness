"""Replay the protected 2.0 suite and remember exactly which cases ran."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = "a02af3ff85ba82229ebaf333750560f96cc9ba51"
SEED = "6b978ebd7d0be205634b5609e18f0b95f86f9dde"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def protected():
    paths = ["seed","seed-manifest.json","ops","standards","scripts","tests","promotion","installation.json",
             "Work/suite.py","Work/samples.py","examples/Harbor"]
    for commit, names in [(SEED,paths[:2]),(BASE,paths)]:
        if git("diff","--name-only",commit,"--",*names).strip():
            raise ValueError("Baseline implementation or checks changed")
    return git("rev-parse", BASE+"^{tree}").decode().strip()


def replay(version):
    tree = protected()
    prompt = HERE/"reports"/(version.replace(".","")+"-pre.html")
    spec = hashlib.sha256(prompt.read_bytes()).hexdigest()
    outcome = subprocess.run([sys.executable,"-B","-X","utf8","Work/suite.py"],cwd=ROOT,
        capture_output=True,text=True,encoding="utf8",timeout=360)
    if outcome.returncode or "HARNESS_SUITE_OK 236" not in outcome.stdout:
        raise RuntimeError((outcome.stderr+outcome.stdout)[-1000:])
    if protected()!=tree or hashlib.sha256(prompt.read_bytes()).hexdigest()!=spec:
        raise ValueError("Inputs changed")
    return dict(version=version,baseline=BASE,seed=SEED,tree=tree,pre=spec,log=outcome.stdout.strip())


if __name__=="__main__":
    version = sys.argv[1]
    out = HERE/"evidence"/version/"base.json"
    out.parent.mkdir(parents=True,exist_ok=True)
    record = replay(version)
    with out.open("x",encoding="utf8",newline="\n") as f:
        json.dump(record,f,ensure_ascii=False,indent=2)
        f.write("\n")
    print(record["log"][-92:])
