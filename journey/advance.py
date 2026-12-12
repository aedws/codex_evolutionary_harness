"""Only an explicit, sealed second evaluation can unlock the integration phase."""
import json
from copy import deepcopy
import sys
from gate import approved,decide
from cli import ROOT,HERE,VERSION,require
from risk import verdict,canonical
from retest import browser,defend,frozen,burden
from regression import coverage,protected
from probe import sha,flow,invoke


def permit(record,base):
    require(record["version"]==VERSION=="2.6r" and record["previous"]=="2.6","Separate round required")
    require(base["version"]==VERSION and base["tree"]==protected() and coverage(base["suite"]),"Full coverage missing")
    risks=record["risks"]
    required=verdict(risks["facts"])
    require(required==risks["passed"]==risks["defense"]["passed"] and
            risks["upgrade"]=="requires_sealed_wiki_and_release_check","Incomplete criteria")
    require(risks["browser"]==browser() and risks["defense"]==defend(),"Different independent defense")
    prev=frozen("evidence/2.6/verified.json")
    field=json.loads((HERE/"field/26rb.json").read_bytes())
    require(record.get("old")==len(field["old_steps"]) and record.get("new")==len(field["new_steps"]) and
            canonical(record.get("guide"))==canonical(burden(field,(ROOT.parent/"research/Seed20-Example/.ops/README.md").read_text("utf8"))),
            "Guide measurement missing or wrong")
    require(set(risks)==set(prev["risks"])|{"defense","browser"} and all(
            canonical(risks.get(key))==canonical(prev["risks"][key]) for key in ("multi","prior")),"Required history missing")
    require(record.get("implementation")=={p.name:sha(p) for p in [*HERE.glob("*.py"),HERE/"panel.html"]},
            "Unbound implementation")
    require(record["independent"]!=prev["independent"] and record["worker"]!=prev["worker"],"Reused work order")
    for key in ("scenario","transitions","impact","counterexamples","discovery"):
        require(canonical(record[key])==canonical(prev[key]),"Parity lost "+key)
    scenario=record["scenario"]
    decide(scenario["accepted"],scenario["refused"],scenario["recovered"],record["old"],record["new"],True)
    require(record["human"]=="unmeasured" and record["adopted"] is False,"Unauthorized claim")


def sealed(capsule):
    folder=HERE/"evidence"/VERSION
    record=json.loads((folder/"verified.json").read_bytes())
    base=json.loads((folder/"base.json").read_bytes())
    permit(record,base)
    for name in record["risks"]["passed"]:
        mutation=deepcopy(record)
        del mutation["risks"]["facts"][name]
        try:permit(mutation,base)
        except ValueError:continue
        raise ValueError("Criterion disabled "+name)
    require(record["base_run"]==sha(folder/"base.json") and record["pre"]==base["pre"]==sha(HERE/"reports/26r-pre.html")
            and record["field"]==sha(HERE/"field/26rb.json"),"Replaced evidence")
    for order,field in [("FIELD-26RB","worker"),("CROSS-26R","independent"),("UI-26R","ui"),("RISK-26","exploration")]:
        require(approved(order)["revision"]==record[field],"Order changed")
    for name,h in record["implementation"].items():
        require(h==sha(HERE/name)==sha(capsule/"Build/journey"/name),"Modified code")
    delivery=json.loads((folder/"delivery.json").read_bytes())
    require(delivery["ready"]==flow(capsule,"ready") and delivery["ready"]["delivery"]=="eligible_local"
            and delivery["proof"]==flow(capsule,"proof")["sha256"] and
            delivery["handoffs"]==sha(capsule/"Work/agents.jsonl"),"Missing receipt")
    require(delivery["bundle"]==json.loads(invoke(capsule,[".delivery/delivery.py","check","Capsule-26r.zip"])),
            "Different package")
    require(sha(folder/"verified.json")==sha(capsule/"Wiki/verified.json"),"Different wiki")
    return dict(stage="integration_allowed",version=VERSION,evidence=sha(folder/"verified.json"),
                delivery=sha(folder/"delivery.json"),individual_removals_blocked=4,adoption=False)


if __name__=="__main__":
    try:print(json.dumps(sealed(ROOT.parent/"research/Capsule26r"),indent=2))
    except (KeyError,ValueError,OSError,TypeError) as exc:sys.exit("BLOCKED "+str(exc))
