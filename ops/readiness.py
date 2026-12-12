"""Join a pinned 0.7.0 bootstrap run to a single local project revision."""
import importlib.util
import json
from pathlib import Path
import sys
import uuid

sys.dont_write_bytecode=True
from records import atomic, canonical, exclusive, identity, require, safe, sha

POLICY="Work/bootstrap-policy.json"
BINDING=".local/bootstrap-binding.json"
REVIEW="Work/review.json"
ACCESS="Work/access.json"
TASK="BOOTSTRAP"
LAB="exercise:isolated-offline"
PRODUCT_KINDS=("game","cli","app","library","service","project")
PROFILE="offline-project-v2"


def installed(root):
    return Path(__file__).parent.name==".ops" or any((root/name).exists() for name in
           (".ops",".harness-seed.json",".harness-release.json"))


def validate(root,p):
    require(p["kind"] in PRODUCT_KINDS and p.get("profile")==PROFILE,"Installed project profile required")
    names=p.get("required_jobs")
    require(isinstance(names,list) and names and all(isinstance(j,str) for j in names)
            and len({j.casefold() for j in names})==len(names),
            "Independent review required before delivery")
    require(".delivery" in p["inputs"],"Missing delivery inputs")


def load(root,name):
    return json.loads(safe(root,name).read_bytes())


def seed_module(root,name):
    spec=importlib.util.spec_from_file_location("pinned_"+name,safe(root,name+".py"))
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def scope(root):
    require(safe(root,ACCESS).is_file(),"Missing Work/access.json. Record the offline owner decision or use bootstrap exercise for an isolated trial.")
    access=load(root,ACCESS)
    require(set(access)=={"role","mode","source"} and access["role"]=="local" and
            access["mode"]=="loopback_read_only","Only the offline single-role profile is supported")
    src=access["source"]
    if src==LAB:return "exercise"
    require(src=="owner:Work/owner.json",
            "Record the owner's offline scope decision in Work/access.json")
    decision=load(root,src[6:])
    require(isinstance(decision,dict) and decision.get("mode")==access["mode"] and decision.get("role")==access["role"] and
            decision.get("project")==load(root,"Work/project.json")["id"] and
            isinstance(decision.get("reference"),str) and decision["reference"].strip(),
            "Owner decision does not match project and offline scope")
    return "owner_recorded"


def exercise(root):
    path=safe(root,ACCESS)
    if path.exists():
        require(scope(root)=="exercise","Existing owner decision must be preserved")
    else:
        with path.open("xb") as out:
            out.write(canonical(dict(mode="loopback_read_only",role="local",source=LAB)))


def release(root):
    from identity import inventory
    return inventory(root)


def dispatch(root):
    """Only this process is allowed by the local core policy, with no shell."""
    return dict(schema_version=1,project_id=load(root,"Work/project.json")["id"],
                authority_ref=ACCESS,max_output_bytes=16384,
                commands={"atlas":dict(argv=[sys.executable,"-B","-X","utf8",".ops/readiness.py","inspect"],
                                       timeout_seconds=90)})


def task(binding):
    targets={BINDING,ACCESS,"Work/project.json",binding["wiki_contract"],".harness-release.json",
             ".ops/atlas.py",".ops/readiness.py","AGENTS.md","BOOTSTRAP_PROMPT.md"}
    return dict(schema_version=1,id=TASK,title="Verify offline wiki",purpose="Check the same objects and access decision",
                acceptance_class="mixed",criteria=["Tree, role, paths and scope match"],target_paths=sorted(targets),
                required_tests=["atlas"])


def inspect(root,p):
    import atlas
    scope(root)
    binding=atlas.build(root,p,False)
    require(load(root,BINDING)==binding,"Stored bootstrap binding differs")
    atlas.check_access(root,p,binding)
    return binding


def original(root,p,prepare=False):
    """Never infer bootstrap_ready from the existence of pages or a previous receipt."""
    import atlas
    selected=scope(root)
    policy=safe(root,POLICY)
    core_api=seed_module(root,"harness")
    try:
        core=core_api.Core(root)
        if prepare:
            if not policy.exists():
                with policy.open("xb") as f:f.write(canonical(dispatch(root)))
            require(load(root,POLICY)==dispatch(root),"Pinned bootstrap command changed")
            core.initialize(policy)
            binding=atlas.build(root,p,True)
            spec=task(binding)
            core.define_task(spec,"register-offline-2")
            if core.status(TASK)["verification"]!="passed":
                core.run(TASK,"atlas-"+uuid.uuid4().hex)
        require(load(root,POLICY)==dispatch(root),"Unexpected bootstrap policy")
        binding=inspect(root,p)
        require(core.task(core.read(),TASK)["spec"]==task(binding),"Unexpected bootstrap task")
        result=seed_module(root,"bootstrap").evaluate(root,binding)
    except core_api.HarnessError as exc:
        raise ValueError("Original core rejected bootstrap: "+str(exc)) from exc
    require(result["state"]=="bootstrap_ready" and result["human_acceptance"]=="human_pending",
            "Bootstrap incomplete")
    require(result["objects"]==len(p["objects"]),"Legacy object count mismatch")
    return dict(state=result["state"],scope=selected,head=result["event_head"],
                binding=result["binding_digest"],objects=result["objects"],documents=result["documents"])


def snapshot(root,p,files,prepare=False):
    validate(root,p)
    manifest=release(root)
    original_run=original(root,p,prepare)
    resources=p["inputs"]+[x["file"] for x in p["checks"].values()]+p["policy_files"]
    resources+=[name for x in p["checks"].values() for name in x["evidence"]]
    if original_run["scope"]=="owner_recorded":resources.append(load(root,ACCESS)["source"][6:])
    sources=files(root,resources+["Work/project.json",ACCESS])
    record=dict(profile=PROFILE,installation=manifest["sha256"],bootstrap=original_run,sources=sources)
    path=safe(root,REVIEW)
    if prepare:atomic(path,canonical(record))
    require(path.read_bytes()==canonical(record),"Review snapshot stale. Repeat bootstrap and independent review")
    return dict(bootstrap=original_run,release=manifest,review=sha(path))


def reviewed(jobs,p,rule):
    from agent import independent
    names=p["required_jobs"]
    require(isinstance(names,list) and all(k in jobs for k in names), "Missing independent review")
    writers=[k for k in names if jobs[k]["order"]["mode"]=="change"]
    readers=[k for k in names if jobs[k]["order"]["mode"]=="query"]
    independent(jobs,writers,readers)
    require(any(jobs[k]["returned"]["evidence"].get(REVIEW)==rule["review"] and
                "Wiki/index.html" in jobs[k]["returned"]["evidence"] for k in readers),
            "A separate reader must return Work/review.json and Wiki/index.html")


def bootstrap(root,p,files,lab=False):
    with exclusive(root,"execution"):
        validate(root,p)
        release(root)
        if lab:exercise(root)
        return snapshot(root,p,files,True)


if __name__=="__main__":
    require(sys.argv[1:]==["inspect"],"Use flow.py bootstrap")
    directory=Path.cwd()
    release(directory)
    inspect(directory,load(directory,"Work/project.json"))
    print("ATLAS_OK")
