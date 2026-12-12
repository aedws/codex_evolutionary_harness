"""Local isolated canary channel. There is deliberately no project adoption command."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
import variant

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE/".local"/"promotion"
PIN="143c68a99a823f838a2c07e02eba33673b72602addaa8cd51be551d780f74449"
RULE=dict(scope="local_canary_only",workload="static-wiki-v1",minimum_pairs=3,minimum_seconds=2,
          required=10,max_failures=0,retained_regression_tests=13,automatic_project_adoption=False)


def must(cond,why):
    if not cond:raise ValueError(why)
def sha(data):return hashlib.sha256(data).hexdigest()
def encode(data):return json.dumps(data,sort_keys=True,separators=(",",":")).encode()
def read(p):return json.loads(p.read_bytes())
def files(p):return {f.relative_to(p).as_posix():sha(f.read_bytes()) for f in sorted(p.rglob("*")) if f.is_file()}
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def put(p,data):
    tmp=p.with_name(uuid.uuid4().hex)
    tmp.write_bytes(encode(data))
    os.replace(tmp,p)
def append(action,**data):
    p=ROOT/"journal.jsonl"
    chain=history()
    event=dict(n=len(chain)+1,at=now(),action=action,previous=chain[-1]["hash"] if chain else "0"*64,**data)
    with p.open("ab") as out:
        out.write(encode(dict(event,hash=sha(encode(event))))+b"\n")
        out.flush();os.fsync(out.fileno())
def history():
    p=ROOT/"journal.jsonl"
    rows=[]
    for line in p.read_bytes().splitlines() if p.exists() else []:
        event=json.loads(line)
        h=event.pop("hash")
        must(h==sha(encode(event)) and event["previous"]==(rows[-1]["hash"] if rows else "0"*64)
             and event["n"]==len(rows)+1,"Broken channel history")
        rows.append(dict(event,hash=h))
    return rows
def validate_base():
    m=BASE/"seed-manifest.json"
    must(sha(m.read_bytes())==PIN and files(BASE/"seed")==read(m)["files"],"Unexpected seed")
    return sha(encode(files(BASE/"seed")))
def bundle(folder):
    manifest=files(folder)
    key=sha(encode(manifest))
    target=ROOT/"bundles"/key
    if not target.exists():shutil.copytree(folder,target)
    must(files(target)==manifest,"Bundle changed")
    return key
def resolve(key):
    must(len(key)==64 and all(c in "0123456789abcdef" for c in key),"Bad ID")
    path=ROOT/"bundles"/key
    must(sha(encode(files(path)))==key,"Bundle drift")
    return path
def probe(key):
    start=time.perf_counter()
    data=json.loads(subprocess.check_output([sys.executable,"-B",str(HERE/"probe.py"),str(resolve(key))],timeout=20))
    must(len(data)==RULE["required"],"Missing telemetry")
    return dict(results=data,ms=round(1000*(time.perf_counter()-start),2))
def regression(key):
    with tempfile.TemporaryDirectory() as folder:
        tmp=Path(folder);shutil.copytree(resolve(key),tmp/"seed")
        (tmp/"tests").mkdir()
        shutil.copy2(BASE/"tests/test_wiki_core.py",tmp/"tests")
        shutil.copy2(BASE/"tests/test_wiki_template.py",tmp/"tests")
        p=subprocess.run([sys.executable,"-B","-m","unittest","discover","-s","tests"],cwd=tmp,timeout=45,capture_output=True)
        must(p.returncode==0 and ("Ran %d tests"%RULE["retained_regression_tests"]).encode() in p.stderr,p.stderr.decode(errors="replace")[-500:])
        return RULE["retained_regression_tests"]
def prepare():
    base=validate_base()
    must(base==bundle(BASE/"seed"),"Base copy mismatch")
    with tempfile.TemporaryDirectory() as folder:
        tmp=Path(folder)/"seed";shutil.copytree(BASE/"seed",tmp)
        variant.apply(tmp)
        changed={p for p,v in files(tmp).items() if files(BASE/"seed").get(p)!=v}
        must(changed=={"wiki_core.py"} and files(tmp).keys()==files(BASE/"seed").keys(),"Candidate scope")
        candidate=bundle(tmp)
    return dict(base=base,candidate=candidate,rules=RULE,
                tools={p.name:sha(p.read_bytes()) for p in [HERE/"probe.py",HERE/"channel.py",HERE/"variant.py",
                                                           BASE/"tests/test_wiki_core.py",BASE/"tests/test_wiki_template.py"]})
def evaluate():
    spec=prepare()
    append("registered",spec=spec)
    trials=[];start=time.monotonic()
    for i in range(RULE["minimum_pairs"]):
        if i:time.sleep(RULE["minimum_seconds"]/(RULE["minimum_pairs"]-1))
        row={side:probe(spec[side]) for side in (["base","candidate"] if i%2==0 else ["candidate","base"])}
        trials.append(row)
    duration=time.monotonic()-start
    must(duration>=RULE["minimum_seconds"],"Insufficient time window")
    for t in trials:
        must(t["base"]["results"]["positive"] and not t["base"]["results"]["remap"] and not t["base"]["results"]["quote"],"No baseline reproduction")
        must(all(t["candidate"]["results"].values()),"Canary regression")
    report=dict(spec=spec,observed=now(),trials=trials,elapsed=duration,regressions={k:regression(spec[k]) for k in ("base","candidate")})
    must(spec==prepare(),"Changed during evaluation")
    key=sha(encode(report));put(ROOT/(key+".json"),report)
    append("evaluated",receipt=key)
    return key
def current():
    base=validate_base()
    last=next((e for e in reversed(history()) if e["action"] in ("promoted","rolled_back")),None)
    expected=last["active"] if last else base
    path=ROOT/"active.json"
    if path.exists():must(read(path)["active"]==expected,"Interrupted change. Review journal.")
    else:must(not last,"Lost pointer")
    if expected!=base:resolve(expected)
    return expected
def select(receipt):
    must(len(receipt)==64 and all(x in "0123456789abcdef" for x in receipt),"Invalid receipt")
    report=read(ROOT/(receipt+".json"))
    must(sha(encode(report))==receipt and report["spec"]==prepare(),"Stale or altered candidate")
    must(any(e.get("receipt")==receipt and e["action"]=="evaluated" for e in history()),"No evaluation event")
    must(len(report["trials"])>=RULE["minimum_pairs"] and report["elapsed"]>=RULE["minimum_seconds"],"Insufficient observations")
    must(all(all(t["candidate"]["results"].values()) for t in report["trials"]),"Failed gate")
    old=current();chosen=report["spec"]["candidate"]
    if old==chosen:return old
    must(old==report["spec"]["base"],"Unexpected active version")
    resolve(old);resolve(chosen)
    append("switch_requested",source=old,target=chosen,receipt=receipt)
    put(ROOT/"active.json",{"active":chosen})
    try:
        must(all(probe(read(ROOT/"active.json")["active"])["results"].values()),"Failed live readback")
    except BaseException:
        put(ROOT/"active.json",{"active":old})
        append("rolled_back",active=old,reason="readback failed")
        raise
    append("promoted",active=chosen,receipt=receipt,scope=RULE["scope"])
    return current()
def rollback():
    base=validate_base();resolve(base)
    if (ROOT/"active.json").exists() and read(ROOT/"active.json")["active"]==base and current()==base:return base
    put(ROOT/"active.json",{"active":base})
    append("rolled_back",active=base,reason="operator rollback")
    return current()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("command",choices=["evaluate","promote","status","rollback","exercise"])
    p.add_argument("--receipt")
    a=p.parse_args()
    ROOT.mkdir(parents=True,exist_ok=True)
    lock=ROOT/"busy"
    with lock.open("x") as f:f.write(str(os.getpid()))
    try:
        if a.command=="evaluate":print(evaluate())
        if a.command=="promote":print(select(a.receipt or ""))
        if a.command=="rollback":print(rollback())
        if a.command=="status":print(json.dumps({"active":current(),"scope":RULE["scope"],"events":len(history())}))
        if a.command=="exercise":
            base=validate_base()
            must(current()==base,"Exercise must start on the base")
            receipt=evaluate();report=read(ROOT/(receipt+".json"))
            try:select("f"*64)
            except (ValueError,FileNotFoundError):pass
            else:raise ValueError("Unreviewed selection succeeded")
            must(current()==base,"Mutation on failure")
            try:
                active=select(receipt);must(active!=base,"No switch")
                replay=select(receipt);must(active==replay,"Replay mismatch")
                canary=probe(current())
            finally:restored=rollback()
            must(restored==base and not probe(current())["results"]["remap"],"Rollback readback")
            result=dict(receipt=receipt,report=report,canary=canary,restored=restored,
                        journal_head=history()[-1]["hash"],invalid_receipt="blocked",idempotent=True,project_adoption=False)
            put(ROOT/"exercise.json",result)
            print(json.dumps({k:v for k,v in result.items() if k not in ("report","canary")}))
    finally:lock.unlink()
if __name__=="__main__":main()
