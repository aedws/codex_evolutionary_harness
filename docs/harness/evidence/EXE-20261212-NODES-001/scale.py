from pathlib import Path
import json,sys,tempfile,time
# From the harness root, pass a clean directory for the generated wiki.
repo=Path.cwd()
sys.path[:0]=[str(repo/"tests"),str(repo/"ops")]
import test_flow
from test_flow import flow, records
case=test_flow.Workflow()
case.setUp()
try:
    n=105
    dest=Path(sys.argv[1])
    dest.mkdir(exist_ok=False)
    r=case.root
    mod=next(o for o in case.plan["objects"] if o["id"]=="MOD")
    for i in range(n-len(case.plan["objects"])):
        k="EXTRA-"+str(i)
        case.plan["objects"].append(dict(mod,id=k,title="기능 문서 "+str(i),aliases=["추가항목"+str(i)]))
        case.plan["relations"].append(["MOD","포함",k,"confirmed_by_code"])
    for i in range(n-1):
        (r/("Wiki/chapter-%03d.md"%i)).write_text(str(i),"utf8")
    case.write_plan()
    (r/"Work/policy.json").write_bytes(records.canonical(flow.contract(r,case.plan)))
    start=time.monotonic()
    run=flow.execute(r)
    assert run["logic"]["map"]["documents"]==105
    assert flow.verify(r)==run
    elapsed=round(time.monotonic()-start,3)
    for f in (r/"Wiki").iterdir():
        (dest/f.name).write_bytes(f.read_bytes())
    observed=dict(scope="synthetic project",objects=len(case.plan["objects"]),relations=len(case.plan["relations"]),
                  map=run["logic"]["map"],verified=run["status"],elapsed=elapsed,target=run["snapshot"],proof=run["logic"]["sha256"])
    print(json.dumps(observed))
    Path(__file__).with_name("scale.json").write_text(json.dumps(observed,indent=2),"utf8")
finally:
    case.doCleanups()
