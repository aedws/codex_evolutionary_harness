"""Reopen the sealed release and replay its public acceptance contract offline.

The separately held original history is necessary for a new version comparison.
This command has no installation, approval or branch-writing capability.
"""
import argparse
from copy import deepcopy
from boundary import evidence
import json
from pathlib import Path
import subprocess
import sys
from cli import HERE, ROOT, require
from probe import exercise,sha
from multi import inspect


def run(*args):
    proc=subprocess.run([sys.executable,"-B","-X","utf8",*args],cwd=ROOT,encoding="utf8",
                        capture_output=True,timeout=700)
    require(proc.returncode==0,(proc.stderr+proc.stdout)[-380:])
    return proc.stdout


def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)


def assess(actual,controls):
    require(set(actual)=={"scope","core","guide","evidence"},"Missing independent evidence")
    for key in actual:
        require(canonical(actual[key])==canonical(controls[key]),"Changed behavior: "+key)


def certify(expected=None):
    state=json.loads(run("ops/flow.py","check"))
    proof=json.loads(run("ops/flow.py","proof"))
    evidence(state,proof,expected)
    # A stored pass cannot substitute for a new replay.
    core=run("Work/suite.py")
    require(core.strip().endswith("HARNESS_SUITE_OK 236"),"Full regression missing")
    require(run("Work/field.py").strip()=="EXAMPLE_OK","Field mismatch")
    summary=json.loads((ROOT/"Wiki/summary.json").read_bytes())
    prior=json.loads((HERE/"reference.json").read_bytes())
    contract=prior["contract"]
    require(summary["requirements"]==["cost","dependencies","interactions","metrics"] and
            summary["earlier_stage"]["individual_removals_blocked"]==4,"Missing prerequisite")
    current=dict(scope=inspect(),core=exercise(),guide=summary["field"],evidence=sha(ROOT/"Wiki/summary.json"))
    assess(current,contract)
    require(current["scope"]["required"]==["EXTRA","TEST"] and not current["scope"]["automatic_discovery"],"Dependency coverage lost")
    negatives=[]
    for key in current:
        copy=deepcopy(current)
        del copy[key]
        negatives.append(copy)
    for index in range(len(current["core"]["accepted"])):
        copy=deepcopy(current)
        copy["core"]["accepted"].pop(index)
        negatives.append(copy)
    for name in current["core"]["refused"]:
        copy=deepcopy(current)
        del copy["core"]["refused"][name]
        negatives.append(copy)
    for key,value in [("recovered",False),("accepted",[]),("refused",{})]:
        copy=deepcopy(current)
        copy["core"][key]=value
        negatives.append(copy)
    for bad in negatives:
        try:assess(bad,contract)
        except ValueError:continue
        raise ValueError("False promotion")
    require(json.loads(run("ops/flow.py","check"))==state,"Evidence changed")
    return dict(status="local_replay_verified",scope_test="all_required",
                history_checks="verified",cost_checks="verified",snapshot=state["snapshot"],cases=236,
                allowed=len(set(current["core"]["accepted"])),denied=len(current["core"]["refused"]),
                negative_controls=len(negatives),expected_snapshot_checked=expected is not None,
                origin_authenticated=False,human="pending",project_adoption=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expect-snapshot",help="Independent, already trusted snapshot digest")
    args=parser.parse_args()
    try:print(json.dumps(certify(args.expect_snapshot),indent=2))
    except (OSError,KeyError,TypeError,ValueError,subprocess.SubprocessError) as exc:sys.exit("BLOCKED "+str(exc))
