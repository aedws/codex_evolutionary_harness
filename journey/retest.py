"""Separate improvement run. Bind reviews and four distinct criteria to their own artifacts."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
from cli import HERE,ROOT,FLOW,require
from metrics import measure,improved,TASK,compare
from probe import invoke,sha
from regression import git,coverage
from risk import verdict,qualify,canonical,CONTROL26


def frozen(path):
    data=git("show",CONTROL26+":journey/"+path)
    require((HERE/path).read_bytes()==data,"Changed 2.6 reference "+path)
    return json.loads(data)


def burden(field,guide):
    item=field["previous"]
    doc=(ROOT/"journey/evidence/2.5/verified.json").read_text("utf8")
    base=field["baseline"]
    h=base["head"]["hash"]
    text=["eligible_local","pending",h,"3회 → 2회"]
    next_cmd=FLOW+"check"
    require(item["diagnose"]["next"]["command"]==next_cmd,"Wrong comparison")
    expected=item["brief"].splitlines()
    expected[3:3]=["다음 명령 · 프로젝트 루트에서 현재 근거 대조 · 실행은 선택 사항",next_cmd]
    answer=field["candidate"]["result"]
    require(answer=="\n".join(expected)+"\n","Omission, contradiction or excess work")
    d=json.dumps(item["diagnose"],ensure_ascii=False,indent=2)
    before=measure([(item["brief"],text),(d,['"command": "'+next_cmd+'"'])])
    first=measure([(json.dumps(base["ready"],ensure_ascii=False),text[:2]),(json.dumps(base["head"]),[h]),
                   (doc,['"new": 2','"old": 3']),(guide,[".ops/flow.py run","실행하고 `check`로 원본"])],documents=2)
    after=measure([(answer,[*text,next_cmd])])
    old=field["old_steps"]
    new=field["new_steps"]
    require(old==["py -3.12 -B journey/cli.py "+a+TASK for a in ("brief","diagnose")] and
            new==["py -3.12 -B journey/cli.py guide"+TASK],"Different commands")
    for row,steps in [(before,old),(after,new)]:row["input"]=sum(map(len,steps))
    prefix="py -3.12 -B .ops/flow.py "
    first["input"]=sum(map(len,[prefix+"ready",prefix+"head","journey/evidence/2.5/verified.json",".ops/README.md"]))
    improved(before,after)
    improved(first,after)
    return dict(baseline=first,previous=before,candidate=after,unit="100x30, input characters excluding enter")


def compare_again(field,root):
    prior=frozen("field/26c.json")
    first=frozen("evidence/2.6/verified.json")
    require(first["field"]==sha(HERE/"field/26c.json"),"Stale operator")
    for k in ("baseline","snapshot","before","after","project","report"):
        require(canonical(field[k])==canonical(prior[k]),"Different control "+k)
    old=compare(prior,root)
    require(canonical(old)==canonical(first["risks"]["facts"]["metrics"]),"Cost changed")
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("journey/cli.py","ops/identity.py","ops/records.py","journey/evidence/2.5/verified.json"):
            path=Path(tmp)/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(git("show",CONTROL26+":"+name))
        for action in ("brief","diagnose"):
            raw=invoke(Path(tmp),["journey/cli.py",action,"MOD","--project",str(root)])
            require(canonical(raw if action=="brief" else json.loads(raw))==canonical(field["previous"][action]),"Stale prior")
    require(invoke(ROOT,["journey/cli.py","guide","MOD","--project",str(root)])==field["candidate"]["result"],
            "Guide changed")
    return old,burden(field,(root/".ops/README.md").read_text("utf8"))


def defend():
    original=frozen("evidence/2.6/verified.json")["risks"]["facts"]
    passed=verdict(original)
    probes=[("metrics.candidate.read",1),("metrics.previous.output",901),("metrics.baseline",None),
            ("metrics.columns",1000),("metrics.lines",900),("metrics.candidate.output",0),
            ("metrics.rejected",["fake"]*13),("interactions.knowledge","UNKNOWN"),
            ("interactions.digest","0"*64),("interactions.rules",{"MUST":"approve"}),
            ("interactions.execution",0),("dependencies.cases",{}),("dependencies.full.U",True),
            ("cost.covered",236.0),("cost.percent",99)]
    for path,mutation in probes:
        change=deepcopy(original)
        row=change
        *keys,last=path.split(".")
        for k in keys:row=row[k]
        row[last]=mutation
        try:verdict(change)
        except ValueError:continue
        raise ValueError("Distorted "+path)
    suite=frozen("evidence/2.6/base.json")["suite"]
    for k,v in [("skips",False),("workers",True),("count",236.0),("seconds",float("inf")),("retries",False)]:
        require(not coverage({**suite,k:v}),"Invalid suite metric")
    return dict(passed=passed,rejected=[p for p,_ in probes],bad_suite_fields=5)


def browser():
    raw=json.loads((HERE/"field/26r-browser.json").read_bytes())
    require(raw["widths"]==[390,1440] and raw["estimated"]==["TEST"] and raw["required"]==["EXTRA","TEST"]
            and raw["checks"]=={"TEST":"verified","EXTRA":"verified"},"Browser mismatch")
    require(all(raw["files"][f]==sha(HERE/f) for f in ("cli.py","panel.html","multi.py","desk.py")),"Browser evidence stale")
    for k in ("previous","candidate"):
        item=raw[k]
        require([row["width"] for row in item["rows"]]==raw["widths"] and item["explore_additional_limit"] is True
                and item["proposal_additional_limit"] is True and item["proposal_approved"] is False and
                item["proposal_executed"] is False,"Inspection or proposal unsafe")
        for row in item["rows"]:
            require(row["requests"]==["GET","POST"] and not row["errors"] and row["checks"]==raw["checks"]
                    and row["status"]=="verified" and row["head_stable"] is row["snapshot_stable"] is True,
                    "Wrong action, errors or changed evidence")
            for phase in ("before","after"):
                view=row[phase]
                require(view["scrollWidth"]==row["width"] and view["module"]=="MOD" and
                        view["estimated"]==raw["estimated"] and view["required"]==view["preview"]==raw["required"]
                        and view["extra_limit"] is (k=="candidate") and view["module_limit"] is True and
                        view["command_matches"] is True,"Scope or limit not displayed")
    return sha(HERE/"field/26r-browser.json")


def requalify(cost):
    data=qualify(cost)
    prev=frozen("evidence/2.6/verified.json")
    require(canonical(data)==canonical(prev["risks"]),"Independent replay differs")
    data["defense"]=defend()
    data["browser"]=browser()
    data["upgrade"]="requires_sealed_wiki_and_release_check"
    return data
