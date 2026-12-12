"""A scoped transition contract. No observation or proposal grants project authority."""
import json
import hashlib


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
    if len(keys)+1!=len(events):raise ValueError("Missing observation")
    if any(k not in "WASD?NRZ" for k in keys):raise ValueError("Unknown input")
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
    fingerprint=hashlib.sha256(json.dumps(samples,sort_keys=True).encode()).hexdigest()
    unknown=dict(knowledge="UNKNOWN",delivery="blocked",execution=False)
    if not samples or fingerprint!=reviewed_fingerprint or samples!=observed:return unknown
    try:
        counts=[x for k,v in samples.items() for x in trace(k,v)]
    except (ValueError,KeyError,IndexError,TypeError):return unknown
    if not {"MUST","MUST NOT"}<=set(counts):return unknown
    return dict(knowledge="observed",delivery="replay_only",execution=False,digest=fingerprint,
                cases=len(samples),undo=counts.count("MUST"),held=counts.count("MUST NOT"),
                rules={"MUST":"restore the last successful move","MAY":"inspect a new trace",
                       "MUST NOT":"undo after completion or with no prior move"},
                UNKNOWN=["unobserved histories","other builds","subjective acceptance"])
