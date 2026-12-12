"""Run a fault drill on a disposable exact copy of a verified Tidewire workspace."""
from pathlib import Path
import subprocess, sys, json, tempfile, shutil, time, hashlib

base=Path(__file__).resolve().parents[1]
source=base/"research/output/round4/Tidewire-04"
out=base/"codex_evolutionary_harness/docs/harness/evidence/EXE-20261212-FINISH-001"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def invoke(*args,reject=None):
    p=subprocess.run([sys.executable,"-X","utf8","-B",".ops/flow.py",*args],cwd=work,
                     capture_output=True,encoding="utf8",timeout=110)
    if reject:
        if not p.returncode or reject not in p.stderr:raise ValueError((args,p.stderr,p.stdout))
        blocked.append(dict(command=args[0],reason=p.stderr.strip()))
        return
    if p.returncode:raise ValueError((args,p.stderr[-500:]))
    return json.loads(p.stdout)

blocked=[]
with tempfile.TemporaryDirectory(prefix="TW-Recovery-") as tmp:
    work=Path(tmp)/"Test"
    shutil.copytree(source,work)
    start=invoke("check")
    head=invoke("head")["hash"]
    assert start["snapshot"]==json.loads((source/"cycle.json").read_bytes())["flow"]["snapshot"]
    page=work/"Wiki/objects.html"
    binding=work/"Work/projection.json"
    original=[sha(page),sha(binding)]
    page.write_bytes(b"manual edit 04")
    binding.write_bytes(b"incomplete")
    invoke("check",reject="projection differs")
    invoke("repair","a"*64,reject="No matching")
    changed=[sha(page),sha(binding)]
    fixed=invoke("repair",head)
    assert set(fixed["preserved"].values())==set(changed)
    assert [sha(page),sha(binding)]==original
    assert {sha(x) for x in (work/"Work/recovery").iterdir()}==set(changed)
    assert invoke("repair",head)["preserved"]=={}
    src=work/"Assets/Resources/Sunset.png"
    binary=src.read_bytes()
    src.write_bytes(binary+b"changed")
    invoke("repair",head,reject="Reviewed handoff changed")
    invoke("check",reject="Reviewed handoff changed")
    src.write_bytes(binary)
    extra=work/"Assets/Resources/NewAsset.txt"
    with extra.open("xb") as fp:fp.write(b"unreviewed new dependency")
    invoke("repair",head,reject="No matching")
    invoke("check",reject="stale")
    extra.unlink()
    assert invoke("check")==start
    before=(work/"Work/runs.jsonl").read_bytes()
    # Pause the real flow runner at first test dispatch. No other process is killed.
    runner="""import time,pathlib,sys
sys.path.insert(0,'.ops')
import flow
def pause(*args,**kwargs):
    pathlib.Path('ready').write_text('started')
    time.sleep(90)
flow.subprocess.run=pause
flow.execute(pathlib.Path.cwd())
"""
    proc=subprocess.Popen([sys.executable,"-X","utf8","-B","-c",runner],cwd=work)
    try:
        for i in range(300):
            if (work/"ready").is_file():break
            time.sleep(.05)
        assert (work/"ready").exists() and proc.poll() is None
        active=invoke("head")
        assert active["kind"]=="started"
        invoke("recover",active["hash"],reject="Operation in progress")
    finally:
        if proc.poll() is None:proc.kill()
        proc.wait(timeout=15)
    invoke("check",reject="running")
    invoke("recover",head,reject="exact interrupted")
    aborted=invoke("recover",active["hash"])
    invoke("check",reject="failed")
    invoke("recover",active["hash"],reject="exact interrupted")
    retry=invoke("run")
    assert retry==invoke("check") and retry["seq"]==start["seq"]+4
    assert (work/"Work/runs.jsonl").read_bytes().startswith(before) and retry["snapshot"]==start["snapshot"]
    result=dict(project="TIDEWIRE-04",script=sha(Path(__file__)),blocked=blocked,original=original,
        damaged=changed,restored=fixed["preserved"],restored_bytes_match=True,history_prefix_retained=True,
        start=start,interrupted=active,closed=aborted["hash"],retry=retry,retry_head=invoke("head")["hash"])
    (out/"recovery.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),"utf8")
    print("RECOVERY_OK",len(blocked),start["seq"],retry["seq"])
