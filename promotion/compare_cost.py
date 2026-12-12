"""Replay 729 different cost vectors against both implementations."""
from pathlib import Path
from itertools import product
import subprocess,sys
from decision import lower
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ops"))
from wiki_lean import executable


def run():
    text=Path(__file__).with_name("Eligibility.lean").read_text("utf8")
    dims=("actions","lines","input","scroll","setup","retries")
    fields="actions rows typed scrolls setup retries".split()
    before=dict.fromkeys(dims,1)
    examples=list(product((0,1,2),repeat=6))
    def cost(row):
        return "⟨"+",".join(map(str,row))+"⟩"
    rows=["#eval lower "+cost(before.values())+" "+cost(x) for x in examples]
    p=subprocess.run([executable(),"--stdin"],input=text+"\n"+"\n".join(rows)+"\n",timeout=75,
                     encoding="utf8",capture_output=True,check=True)
    values=[line for line in p.stdout.splitlines() if line in ("true","false")]
    expected=[str(lower(before,dict(zip(dims,x)))).lower() for x in examples]
    if values!=expected or set(values)!={"true","false"}:raise ValueError("Lean and executable costs differ")
    print("COST_OK",len(values))


if __name__=="__main__":run()
