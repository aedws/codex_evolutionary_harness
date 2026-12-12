"""A scoped transition contract. No observation or proposal grants project authority."""
import json
import hashlib
from pathlib import Path
import subprocess
import sys


def canonical(value):
    return json.dumps(value, sort_keys=True, allow_nan=False)


def replay(keys):
    # A suffix alone is not an origin. Replay the whole input against the bound sample.
    game=Path(__file__).resolve().parents[1]/"Demo/Build/game.py"
    proc=subprocess.run([sys.executable,"-B","-X","utf8",str(game),"--json"],
                        input=keys+"\n",capture_output=True,encoding="utf8",timeout=15,check=True)
    return [json.loads(line) for line in proc.stdout.splitlines()]


def state(row):
    return {k:row[k] for k in ("state","pos","buoys","fuel","port")}


def predict(row,history):
    if history is None or row["state"] not in ("sail","empty","safe"):
        return {"knowledge":"UNKNOWN","execution":False}
    if row["state"]=="safe" or not history:
        return dict(knowledge="observed",rule="MUST NOT",after=state(row))
    return dict(knowledge="observed",rule="MUST",after=history[-1])


def trace(keys,events):
    """Only a replay from origin supplies the hidden stack. Check every undo."""
    if not isinstance(keys,str) or not keys or not isinstance(events,list):
        raise ValueError("Expected a nonempty input from the origin")
    if len(keys)+1!=len(events):raise ValueError("Missing observation")
    if any(k not in "WASD?NRZ" for k in keys):raise ValueError("Unknown input")
    if canonical(events)!=canonical(replay(keys)):
        raise ValueError("Observation does not match the full ordered execution")
    stack=[]
    results=[]
    for k,a,b in zip(keys,events,events[1:]):
        if k=="Z":
            contract=predict(a,stack)
            if contract.get("after")!=state(b):raise ValueError("Undo differs from history")
            if contract["rule"]=="MUST":stack.pop()
            results.append(contract["rule"])
        elif k=="R" or (k=="N" and a["state"]=="safe" and b["port"]!=a["port"]):
            stack.clear()
        elif k in "WASD" and a["state"]=="sail" and a["pos"]!=b["pos"]:
            stack.append(state(a))
        elif state(a)!=state(b):
            raise ValueError("Unmodeled change")
    return results


def amend(samples,reviewed_fingerprint,observed):
    """The review binds all ordered inputs and observations. Scope stays finite."""
    unknown=dict(knowledge="UNKNOWN",delivery="blocked",execution=False)
    try:
        if type(samples) is not dict or not samples or any(type(k) is not str for k in samples):return unknown
        encoded=canonical(samples)
        fingerprint=hashlib.sha256(encoded.encode()).hexdigest()
        if fingerprint!=reviewed_fingerprint or encoded!=canonical(observed):return unknown
        counts=[x for k,v in samples.items() for x in trace(k,v)]
    except (ValueError,KeyError,IndexError,TypeError,OSError,subprocess.SubprocessError):return unknown
    if not {"MUST","MUST NOT"}<=set(counts):return unknown
    return dict(knowledge="observed",delivery="replay_only",execution=False,digest=fingerprint,
                cases=len(samples),undo=counts.count("MUST"),held=counts.count("MUST NOT"),
                rules={"MUST":"restore the last successful move","MAY":"inspect a new trace",
                       "MUST NOT":"undo after completion or with no prior move"},
                UNKNOWN=["unobserved histories","other builds","subjective acceptance"])
