"""Check documented entry points and refusal boundaries in a fresh, offline installation."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from start import ROOT, PIN, STANDARD, LOCAL, inspect, explain


def need(value):
    if not value:
        raise ValueError("Installed command or adoption boundary changed")


def run(root,*args,code=0):
    p=subprocess.run([sys.executable,"-B","-X","utf8",*args],cwd=root,capture_output=True,
                     encoding="utf8",timeout=40)
    need(p.returncode==code)
    return p.stdout


def main():
    with tempfile.TemporaryDirectory() as d:
        base=Path(d)
        root=base/"Project"
        run(ROOT,"scripts/seed.py","init","--target",str(root))
        a=inspect(root)
        need(a["installation"]==PIN and a["bundled"]=="absent" and len(a["commands"])==1
             and "ready" in a["project"] and "now" not in a["project"] and not a["adopted"])
        need(",".join(a["project"]) in run(root,".ops/flow.py","--help").replace("\n","").replace(" ",""))
        need(",".join(STANDARD) in run(ROOT,"journey/cli.py","--help").replace("\n","").replace(" ",""))
        for bad in ["now","summary"]:
            run(root,".ops/flow.py",bad,code=2)
        plan=root/"Work/project.json"
        plan.parent.mkdir(exist_ok=True)
        plan.write_text('{"objects":[{"id":"MOD"}]}',"utf8")
        bundle=root/"Tools/portcli/cli.py"
        bundle.parent.mkdir(parents=True)
        trap=base/"executed"
        header="from pathlib import Path\nPath("+repr(str(trap))+").touch()\n"
        declaration='p.add_argument("action", choices='+repr(list(STANDARD[:-2]))+')'
        bundle.write_text(header+declaration,"utf8")
        before={p:p.read_bytes() for p in root.rglob("*") if p.is_file()}
        b=inspect(root)
        need(b["declared"]==list(STANDARD[:-2]) and b["bundled"]=="declaration_only"
             and not trap.exists() and len(b["commands"])==2 and "portcli" not in explain(b)
             and b["verification"]=="not_run" and b["adopted"] is b["accepted"] is False)
        need(before=={p:p.read_bytes() for p in root.rglob("*") if p.is_file()})
        for bad in ['p.add_argument("action", choices=run())',declaration+"\n"+declaration,
                    'p.add_argument("action", choices=["now","now"])','broken(']:
            bundle.write_text(header+bad,"utf8")
            view=inspect(root)
            need(view["bundled"]=="unknown" and not view["declared"] and not trap.exists())
        need(inspect(root,bundle="../outside")["bundled"]=="unknown")
        separate=base/"tool"
        for name in LOCAL:
            (separate/name).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/name,separate/name)
        need(inspect(root,separate)["harness"]==list(STANDARD))
        for name in LOCAL:
            path=separate/name
            saved=path.read_bytes()
            path.write_bytes(saved+b"\n")
            denied=inspect(root,separate)
            need(not denied["harness"] and len(denied["commands"])==1 and "journey/" not in explain(denied))
            path.write_bytes(saved)
        f=root/".ops/flow.py"
        f.write_bytes(f.read_bytes()+b"\n")
        lost=inspect(root)
        need(not lost["commands"] and lost["installation"] is None)
        need(not inspect(base/"missing")["commands"])
    print("CAPABILITIES_OK")


if __name__=="__main__":
    main()
