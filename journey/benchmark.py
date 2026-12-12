"""Measure a complete changed-file query on one fixture. No claim about human effort."""
import argparse
import json
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

from trial_data import ROOT, SOURCE, exercise, need, digest, write
from now import changed, current
from boundary import measure


def capture(root, baseline, folder, previous=None):
    samples = []
    screens = {}
    direct = folder / "manual"
    direct.mkdir()
    def observe(phase, step):
        if phase not in ("initial","changed","reviewed"):
            return
        for rel in (SOURCE,"Wiki/results.json","Tools/check.py"):
            dest = direct / rel
            dest.parent.mkdir(exist_ok=True)
            shutil.copyfile(root / rel,dest)
            need(digest(dest)==digest(root / rel),"Different comparison files")
        def launch(cwd,args):
            start=time.perf_counter_ns()
            p=subprocess.run([sys.executable,"-B",*args],cwd=cwd,timeout=150,
                             capture_output=True,encoding="utf8")
            return p, time.perf_counter_ns()-start
        if phase=="changed":
            prior=json.loads((direct/"previous.json").read_bytes())
            need(prior["file"]!=digest(direct/SOURCE),"Manual comparison missed the change")
        count=10 if phase=="changed" else 1
        for turn in range(count):
            sample={}
            for key in (("old","new") if turn%2==0 else ("new","old")):
                action="diagnose" if key=="old" else "now"
                tool=baseline if key=="old" else ROOT
                args=["journey/cli.py",action,"MOD","--project",str(root)]
                p,ns=launch(tool,args)
                need(p.returncode==int(phase=="changed"),p.stderr[-200:])
                if key=="old":
                    result=json.loads(p.stdout)
                    need(result["delivery"]==step["ready"]["delivery"],"Wrong status")
                    if phase=="changed":
                        need(result["stage"]=="review" and result["next"]["action"]=="review"
                             and "Review snapshot stale" in result["reason"],"Missing old reason")
                else:
                    expected=changed(SOURCE,prior["file"],step["source"]) if phase=="changed" else current()
                    need(p.stdout.strip()==expected,"Wrong reason, file or next action: "+p.stdout[:170])
                sample[key]=ns
                screens[phase+key]=p.stdout.strip()
            if phase=="changed":
                samples.append(sample)
        if previous is not None and phase=="changed":
            p,_=launch(previous,["journey/cli.py","now","MOD","--project",str(root)])
            need(p.returncode==1 and prior["file"][:12] in p.stdout and step["source"][:12] in p.stdout
                 and all(x in p.stdout for x in ["인도 보류","다음","독립 검토","다시 검사"]),"Previous answer")
            screens["changedprevious"]=p.stdout.strip()
        test,_=launch(direct,["Tools/check.py"])
        need(test.returncode==0 and test.stdout.strip()==step["test"]=="EXPORT_OK","Unequal test")
        if phase=="initial":write(direct/"previous.json",dict(file=digest(direct/SOURCE),test=step["test"]))
    result=exercise(ROOT,root,observe)
    first,stale,last=result["phases"][:3]
    fixture=dict(samples=6,versions=2,reviews=2,file=SOURCE,before=first["source"],after=stale["source"],checker=first["checker"],
        cases=first["cases"],test=first["test"],exit=[0,0],human=last["ready"]["human"],
        status=[r["ready"]["delivery"] for r in (first,stale,last)],
        review=stale["ready"]["review"],screen=screens["changednew"],last=screens["reviewednew"],
        previous=result["initial"],rechecked=result["final"],scope="offline synthetic review only")
    cost={}
    for key,action in [("old","diagnose"),("new","now")]:
        cmd="py -3.12 -B journey/cli.py "+action+" MOD --project ../Project"
        cost[key]=dict(**measure([(cmd,screens["changed"+key])]),setup=0,retries=0)
        times=sorted(t[key] for t in samples)
        print(key,cost[key],"median, p90 (ns)",statistics.median(times),times[8])
    if previous is not None:
        cost["previous"]=dict(**measure([(cmd,screens["changedprevious"])]),setup=0,retries=0)
    write(folder/"screens.json",screens)
    write(folder/"change.json",fixture)
    write(folder/"timing.json",dict(cost=cost,ns=samples,task="last-check-validity",rounds=10))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--previous",type=Path)
    args=parser.parse_args()
    output=args.output.resolve()
    previous=args.baseline.resolve(strict=True)
    need(previous!=ROOT and not output.is_relative_to(ROOT) and not output.is_relative_to(previous),
         "Use a separate baseline and a fresh folder")
    output.mkdir()
    capture(output/"Project",previous,output,args.previous)
