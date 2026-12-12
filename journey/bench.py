"""Matched regression experiment. Every arm runs every named test once in a new process."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile

CORE="a02af3ff85ba82229ebaf333750560f96cc9ba51"
def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()


def suite(names):
    sys.path[:0]=[str(Path.cwd()/"tests"),str(Path.cwd()/"scripts")]
    from check_contracts import check
    from kit import TESTS
    check()
    if names==["*"]:names=list(TESTS)
    if not set(names)<=set(TESTS):raise ValueError("Unknown suite")
    cases=unittest.defaultTestLoader.loadTestsFromNames(["test_"+s for s in names])
    class Result(unittest.TextTestResult):
        def startTest(self,test):
            super().startTest(test)
            self.seen.append(test.id())
    def create(*args,**kw):
        result=Result(*args,**kw)
        result.seen=[]
        return result
    log=io.StringIO()
    out=unittest.TextTestRunner(stream=log,resultclass=create).run(cases)
    if not out.wasSuccessful() or out.skipped or len(out.seen)!=out.testsRun:
        raise ValueError(log.getvalue()[-1750:])
    print(json.dumps(sorted(out.seen)))


def trial(folder,workers):
    names=json.loads(subprocess.check_output([sys.executable,"-B","-c",
        "import sys,json;sys.path.insert(0,'scripts');import kit;print(json.dumps(kit.TESTS))"],cwd=folder))
    buckets=[["*"]] if workers==1 else [[n for n in names if (n in {"joint","bootstrap","seed","runtime","runtime_cli","wiki_core","manual","delivery"})==flag] for flag in [True,False]]
    def run(parts):
        p=subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).resolve()),"--part",*parts],
                        capture_output=True,text=True,encoding="utf8",cwd=folder,timeout=900)
        if p.returncode:raise ValueError(p.stderr[-900:])
        return json.loads(p.stdout)
    t=time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        ids=sorted(test for result in pool.map(run,buckets) for test in result)
    duration=time.perf_counter()-t
    if len(set(ids))!=236 or len(ids)!=236:raise ValueError("Changed coverage")
    return dict(workers=workers,seconds=round(duration,3),ids=fingerprint(ids),count=len(ids),skips=0,retries=0)


def bench(output):
    archive=subprocess.check_output(["git","archive","--format=zip",CORE])
    samples=[]
    log=output.with_suffix(".events")
    with log.open("x",encoding="utf8",newline="\n") as progress:
        for idx,n in enumerate([1,2,2,1]):
            with tempfile.TemporaryDirectory(prefix="RegressionAB-") as dest:
                with zipfile.ZipFile(io.BytesIO(archive)) as z:
                    z.extractall(dest)
                result=trial(Path(dest),n)
                samples.append(result)
                progress.write(json.dumps(result)+"\n")
                progress.flush()
                print(idx+1,n,result["seconds"],flush=True)
    if len({x["ids"] for x in samples})!=1:raise ValueError("Different ID lists")
    before,after=[median(x["seconds"] for x in samples if x["workers"]==n) for n in (1,2)]
    data=dict(core=CORE,python=sys.version.split()[0],os=sys.platform,cpu=os.cpu_count(),order="ABBA",samples=samples,
              serial_median=before,parallel_median=after,delta_seconds=round(before-after,3),
              reduction_pct=round(100*(before-after)/before,2),suite_only=True,
              script=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    with output.open("x",encoding="utf8",newline="\n") as f:
        json.dump(data,f,indent=2)
        f.write("\n")

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--part",nargs="+")
    cli.add_argument("--out",type=Path)
    args=cli.parse_args()
    if args.part:suite(args.part)
    else:bench(args.out)
