"""Portable verification of sealed observations, without claiming a new Unity/Chrome run."""
from pathlib import Path
import hashlib,json

root=Path.cwd()
wiki=root/"Wiki" if (root/"Wiki").is_dir() else root.parent/"Wiki"
report=json.loads((wiki/"validation.json").read_bytes())
projects=report["projects"]
def need(ok):
    if not ok:raise ValueError("Project evidence differs")
need(set(projects)=={"Tidewire","LanternGrid"})
for k,p in projects.items():
    need(p["seed"]==hashlib.sha256((root/"seed-manifest.json").read_bytes()).hexdigest())
    need(p["verification"]=="passed" and p["acceptance"]=="human_pending")
    need(len(p["blocked"])==(14 if k=="Tidewire" else 8))
    need(p["flow"]["status"]=="verified" and len(p["flow"]["results"])==2)
    need(all(x=="verified" for x in p["flow"]["results"].values()))
    for job,h in p["flow"]["agents"].items():
        log=[e for e in p["handoffs"] if e["job"]==job]
        need([e["kind"] for e in log]==["assigned","received","returned","reviewed"] and log[-1]["hash"]==h)
    need([v["width"] for v in p["wiki_views"]]==[320,390,768,1440])
    need(all(v["guides"]>=4 and v["objects"]>=6 and v["roles"]==3 and not v["errors"] for v in p["wiki_views"]))
    for filename,pin in p["media"].items():
        need(filename in ("wire.gif","poses.gif","lantern.gif","skyline.gif","storm.gif"))
        need(hashlib.sha256((wiki/filename).read_bytes()).hexdigest()==pin)
a,b=projects["Tidewire"]["observed"],projects["LanternGrid"]["observed"]
need(a["tests"]==108 and a["result"]=="Won" and len(a["signals"])==9)
need(b["stages"]==5 and b["recoveries"]==3 and b["frames"]==80 and len(b["controls"])==8)
cycles=report["cycles"]
need([r["version"] for r in cycles]==["03","04","05"])
for field in ("target","page","archive","build_artifacts"):
    need(len({r[field] for r in cycles})==3)
need(len({r["files"]["Wiki/index.html"] for r in cycles})==3)
base,mid,last=cycles
need(base["files"]["Wiki/run.gif"]!=mid["files"]["Wiki/run.gif"])
need(mid["files"]["Wiki/angler.gif"]!=last["files"]["Wiki/angler.gif"])
need(mid["run"]!=last["run"] and mid["seq"]<last["seq"] and last["archive"]==projects["Tidewire"]["archive"]["sha256"])
for row in (mid,last):
    need(row["case_count"]==108 and row["title"]["motion"]==15)
    need(row["title"]["different"]==0 and row["title"]["samples"]==12480 and row["result"]=="Won")
    need(len(row["metrics"]["checks"])==5 and all(x["mismatch"]==0 for x in row["metrics"]["checks"]))
storm=last["metrics"]["storm"]
need([x["sector"] for x in storm]==[3,4])
need(all(x["samples"]==5760 and 0.93*x["samples"]<=x["same"]<=x["samples"] and x["rainFrames"]==20 for x in storm))
need(last["metrics"]["warning"]=={"jump":45,"surge":18,"clippedRejected":2})
need([s["level"] for s in report["swaps"]]==[3,4,5])
rec=json.loads((wiki/"recovery.json").read_bytes())
need(mid["target"]==rec["start"]["snapshot"]==rec["retry"]["snapshot"] and rec["history_prefix_retained"])
need(rec["retry"]["status"]=="verified" and rec["restored_bytes_match"] and len(rec["blocked"])==11)
need(set(rec["original"])==set(rec["damaged"])=={"objects.html","projection.json"})
need(rec["restored"]==rec["original"] and rec["preserved_damaged"]==rec["damaged"])
for name,original in rec["original"].items():
    need(original!=rec["damaged"][name] and len(original)==64)
need(rec["original"]["objects.html"]==mid["page"])
need(rec["interrupted"]["kind"]=="started" and rec["retry"]["seq"]==rec["start"]["seq"]+4)
soak=report["accelerated"]
need(len({r["snapshot"] for r in soak["samples"]})==30 and soak["stale"]==29 and soak["history_preserved"])
need(sum(bool(r.get("archive")) for r in soak["samples"])==7 and sum(r["forced_failure"] for r in soak["samples"])==6)
trials=json.loads((wiki/"trials.json").read_bytes())
a,b,c=trials["games"]
repeat=trials["repeat"]
need([x["label"] for x in (a,b,c,repeat)]==["BW-01","BW-02","TW-06","BW-replay"])
for field in ("target","proof","page","zip","head"):
    need(len({x[field] for x in (a,b,c,repeat)})==4 and all(len(x[field])==64 for x in (a,b,c,repeat)))
need(a["observations"]["ports"]==3 and b["observations"]["ports"]==4)
need(a["seq"]<b["seq"]<repeat["seq"] and repeat["observations"]==b["observations"])
need(len(trials["blocked"])==5 and all(x["exit"] for x in trials["blocked"]) and trials["restored"])
need(b["observations"]["layouts"]==16 and b["observations"]["hint"]==b["observations"]["undo"]==2)
need(c["observations"]["base"]+c["observations"]["history"]==c["observations"]["total"]==119 and c["observations"]["won"])
# Preserve the exact 1.2 measurements, including the engine that produced them.
need(hashlib.sha256((wiki/"trials.json").read_bytes()).hexdigest()==
     "0e789c91f782146dbbd71ad201891da9283995589e52dc2825921ec0204d54a4")
# Compare independent releases on identical game inputs. Never infer a new playthrough
# from a retained observation or copy an earlier approval into a different edition.
comparison=json.loads((wiki/"comparison.json").read_bytes())
install=json.loads((root/"installation.json").read_bytes())
harbor=root/"examples/Harbor"
baseline=json.loads((harbor/"baseline.json").read_bytes())
need(baseline["distribution"]=="1.3")
for name in ("charts.json","harbor.py","rescue.py","check.py"):
    need(hashlib.sha256((harbor/name).read_bytes()).hexdigest()==baseline["example"][name])
versions=comparison["versions"]
need([(v["edition"],v["modules"],v["passed"],v["install"],v["packed"]) for v in versions]==
     [("0.7.0",7,80,40,40),("1.3",16,213,61,63),("2.0",18,236,65,67)])
need(all(v["seed"]==baseline["seed"]==install["seed"]["manifest_sha256"]==
         hashlib.sha256((root/"seed-manifest.json").read_bytes()).hexdigest() for v in versions))
need(comparison["seedfiles"]==install["seed"]["files"]==39)
need([comparison[k] for k in ("base","previous","current")]==[v["passed"] for v in versions])
need(comparison["extra"]==comparison["current"]-comparison["previous"])
need(comparison["installed"]==versions[-1]["install"]==sum(install[k]["files"] for k in ("seed","ops","delivery"))+2)
need(comparison["packed"]==versions[-1]["packed"]==comparison["installed"]+2)
prior=comparison["previous_example"]
need(prior["bootstrap_after"]==6 and prior["state"]["status"]=="verified" and prior["core_only"]["package"]==0)
one,two=comparison["rounds"]
for n,row in enumerate((one,two),1):
    b=baseline["editions"][n-1]
    seen=row["observed"]
    need(row["revision"]==seen["edition"]==n and seen==b["results"])
    need(row["claims"]==b["claims"] and row["seq"]==n*2)
    need(comparison["ports"+str(n)]==len(seen["arrivals"])==n*2+1)
    joint=row["joint"]
    boot=joint["bootstrap"]
    status=row["ready"]
    need(boot["state"]==status["bootstrap"]=="bootstrap_ready" and boot["scope"]==status["scope"]=="exercise")
    need(boot["objects"]==row["node"]["objects"]==6 and boot["documents"]==11 and row["node"]["relations"]==5)
    need(joint["installation"]==status["installation"]==install["sha256"])
    need(status["review"]=="reviewed" and status["verification"]==b["verification"]=="verified")
    need(status["delivery"]=="eligible_local" and status["human"]==row["archive"]["human"]=="pending")
    need(row["archive"]["sha256"]==row["zip"] and row["archive"]["wiki"]=="Wiki/index.html")
    need(row["reviews"][-1]["state"]=="reviewed" and row["reviews"][-1]["job"]==("READ-1B" if n==1 else "READ-2"))
need(one["reviews"][1]["state"]=="rejected" and two["reviews"][:3]==one["reviews"])
need(one["ready"]["snapshot"]!=two["ready"]["snapshot"])
need(all(one[k]!=two[k] and len(two[k])==64 for k in ("head","proof","zip")))
transition=comparison["transition"]["notes"]
need(all(s in transition for s in (one["zip"],"status=1","check=1","proof=1","Harbor-1.zip=1","Missing independent review READ-2")))
restore=comparison["recovery"]
need(restore["original_zip"]==one["zip"] and restore["final_zip"]==two["zip"])
need(restore["head"]==two["head"] and restore["same_ready"] and restore["missing"]["exit"]!=0)
need(set(restore["restored"])=={"Wiki/objects.html","Work/projection.json"})
need(comparison["faults"]==len(restore["tests"])==5)
for attempts in restore["tests"].values():
    need(set(attempts)=={"check","ready","archive"} and all(x["exit"]!=0 for x in attempts.values()))
print("SAMPLES_OK retained cases and game iterations")
