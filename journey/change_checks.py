"""Repeat changed-file probes on a fresh, disposable example."""
from pathlib import Path
import json,sys,subprocess,hashlib,tempfile
from names import create,ROOT
from trial_data import need


def exercise(tmp):
    create(tmp)
    p=tmp/"Names"
    a=p/'Build/export.py'
    b=p/'Tools/check.py'
    c=p/'Build/alternate.py'
    d=p/'Work/project.json'
    ledger=p/'Work/runs.jsonl'
    prior={k:k.read_bytes() for k in (a,b,d,ledger)}
    need(not c.exists(),"Unexpected file")
    def test(label,code,*targets,detail=False):
        cmd=['journey/cli.py','now','MOD','--project',str(p)]
        if detail:cmd.append('--details')
        r=subprocess.run([sys.executable,'-B',*cmd],cwd=ROOT,text=True,encoding='utf8',capture_output=True,timeout=40)

        need(r.returncode==code and all(t in r.stdout for t in targets) and not r.stderr,label)
        need(prior[ledger]==ledger.read_bytes(),"Changed ledger")
        results[label]=r.stdout.strip()
    results={}
    try:
        test('base',0,'로컬 인도 가능')
        a.write_bytes(prior[a]+b'\n')
        test('product',1,'Build/export.py','1건')
        b.write_bytes(prior[b]+b'\n')
        test('both',1,'Build/export.py','Tools/check.py','2건')
        test('details',1,*[hashlib.sha256(prior[k]).hexdigest() for k in (a,b)],detail=True)
        a.write_bytes(prior[a])
        test('checker',1,'Tools/check.py','1건')
        b.write_bytes(prior[b])
        c.write_bytes(prior[a])
        test('added',1,'추가','Build/alternate.py')
        a.unlink()
        test('rename',1,'삭제','추가','2건','Build/export.py','Build/alternate.py')
        c.unlink()
        test('delete',1,'삭제','Build/export.py')
        a.write_bytes(prior[a])
        d.write_bytes(prior[d]+b'\n')
        test('contract',1,'Work/project.json')
    finally:
        for k in (a,b,d):k.write_bytes(prior[k])
        if c.exists():c.unlink()
    test('restored',0,'로컬 인도 가능')

    need(results["base"]==results["restored"] and results["both"]!=results["product"],"Lost distinction")
    sample=json.loads((ROOT/"Wiki/scope.json").read_bytes())
    need(sample==dict(files=["Build/export.py","Tools/check.py"],status="blocked",
                     phases=list(results),human="pending",answer=results["both"]),"Different example")
    return len(results)


if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="scope-") as d:
        print("CHANGES_OK",exercise(Path(d)/"example"))
