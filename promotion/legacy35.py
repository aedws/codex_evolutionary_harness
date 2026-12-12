# Historical b57777e regression only. Never authorizes a current promotion.
"""Check observed outcomes separately from the ability to express a new change."""
from pathlib import Path
from copy import deepcopy
import json
import hashlib

ROOT=Path(__file__).resolve().parents[1]
NAMES=("cognitiveIndependence","expressionFreedom")
PREVIOUS="c803fd3ff7560a3413c492553fa04978fe40dd609f903855a78aeabe09a7a93c"


def need(ok):
    if not ok:raise ValueError("Agency evidence missing, inconsistent or for another revision")


def digest(raw):return hashlib.sha256(raw).hexdigest()


def pin(value):
    return isinstance(value,str) and len(value)==64 and value!="0"*64 and all(c in "0123456789abcdef" for c in value)


def scope(data):
    current="bc718a22480dfead241ae2aa0324b95e4f114c047e65a4b92fee73a42487eb95"
    need(current!=PREVIOUS and data["installation"]==current and data["previous"]==PREVIOUS)
    need(data["interface"]=="00877604a6067892428cc9c759e029a2cee181fdc6fd9a06d76961140c68d68e")
    need(data["projection"]=="0490f9a1dfd0c0fb3afd3ee64a220cbfdfdcc36a729f1a7d22f8adede606c345")
    seen=set()
    for case in ("first","swap","expanded"):
        need(pin(data["programs"][case]))
        seen.add(data["programs"][case])
    need(len(seen)==3 and data["sameCases"] is True)
    need(data["corpus"]["first"]==data["corpus"]["swap"]==data["corpus"]["next"])
    for name,n in (("loan",10),("return",12)):
        item=data["corpus"]["first"][name]
        need(item["count"]==n and pin(item["final"]))
    for k in ("reader","builder","limited","firstContract","secondContract","questions"):
        need(pin(data[k]) and data[k] not in seen)
        seen.add(data[k])
    expected={"F1":"accepted","F2":"refused","F3":"accepted","F4":"refused","F5":"accepted",
              "F6":"refused","F7":"unknown","F8":"unknown","N1":"accepted","N2":"refused",
              "N3":"refused","N4":"refused","N5":"unknown"}
    need(data["omitted"]=="unknown" and data["counterexample"]==["refused","accepted"])
    need(list(expected)==[row["id"] for row in data["predictions"]])
    for row in data["predictions"]:
        need(row["predicted"]==row["observed"] and row["observed"]["result"]==expected[row["id"]])
        need(bool(row["explanation"].strip()) and pin(row["trace"]))
    need(data["base"]["delivery"]=="blocked" and data["base"]["hasProposal"] is False)
    need([x["stage"] for x in data["proposals"]]==["stale","failed"])
    request=data["request"]
    need(set(request)=={"request","condition","expect","unknown"} and all(v.strip() for v in request.values()))
    for row in data["proposals"]:
        d=row["draft"]
        need(row["history"]["reusable"] is False and row["delivery"]=="blocked"
             and row["execution"] is row["approved"] is False and row["known"]=="UNKNOWN")
        need(row["history"]["results"]==dict.fromkeys(["TEST-LOAN","TEST-RETURN"],0 if row["stage"]=="stale" else 1))
        need(d["anchors"]==["LOAN","RETURN"] and d["name"]=="HANDOVER" and all(d[k]==v for k,v in request.items()))
        need(d["approved"] is d["execution"] is False and d["knowledge"]=="UNKNOWN" and
             d["delivery"]=="unverified" and not d["evidence"] and d["basis"]["execution"] is None and
             d["basis"]["installation"]==current and d["basis"]["kind"]=="unverified_inputs" and
             d["basis"]["snapshot"]==row["inputs"] and pin(row["inputs"]) and row["inputs"] not in seen)
        need(set(d["coverage"]["required"])=={"TEST-LOAN","TEST-RETURN"})
        seen.add(row["inputs"])
    adopted=data["isolated"]
    need(adopted["origin"]=={k:data["proposals"][0]["draft"][k] for k in adopted["origin"]}
         and set(adopted["origin"])=={"id","name","anchors","request","condition","expect","unknown","basis"})
    need(adopted["program"]==data["programs"]["expanded"] and adopted["registered"]=="HANDOVER")
    need(adopted["order"]==["RETURN","LOAN"] and adopted["steps"]==[10,12,14])
    need(adopted["checks"]==dict.fromkeys(["TEST-LOAN","TEST-RETURN","TEST-HANDOVER"],0))
    need(adopted["scope"]=="exercise" and adopted["human"]=="pending" and adopted["snapshot"]==adopted["proofFor"])
    need(adopted["snapshot"] not in seen and pin(adopted["snapshot"]) and pin(adopted["proof"]))
    need(adopted["results"]==["idle",1,2,"member_mismatch","same_member","member",None,None,[3,4],
                              "member_mismatch",None,None,5,None])
    return True


def check(entries,old,new,evidence):
    need(set(entries)==set(NAMES) and old!=new and all(pin(k) for k in [old,new]))
    raw=(ROOT/"Wiki/agency.json").read_bytes()
    need(evidence==digest(raw))
    scope(json.loads(raw))
    for name in NAMES:
        row=entries[name]
        need(row==dict(contract=name,baseline=old,candidate=new,evidence=evidence,passed=True)
             and row["passed"] is True)
    return {name:True for name in NAMES}


def controls():
    raw=(ROOT/"Wiki/agency.json").read_bytes()
    old,new,h=digest(b"test baseline"),digest(b"test candidate"),digest(raw)
    rows={n:dict(contract=n,baseline=old,candidate=new,evidence=h,passed=True) for n in NAMES}
    check(rows,old,new,h)
    count=0
    for name in NAMES:
        for key,value in (("passed",False),("candidate",old),("baseline",new),("evidence",new),
                          ("contract","wrong"),("passed",1),(None,None)):
            bad=deepcopy(rows)
            if key is None:del bad[name]
            else:bad[name][key]=value
            try:check(bad,old,new,h)
            except ValueError:count+=1
            else:raise ValueError("One contract bypassed the gate")
    for path,value in [(("omitted",),"refused"),(("predictions",3,"predicted","result"),"accepted"),
                       (("sameCases",),False),(("programs","swap"),json.loads(raw)["programs"]["first"]),
                       (("proposals",0,"draft","condition"),""),(("proposals",1,"draft","unknown"),""),
                       (("proposals",1,"draft","execution"),True),(("isolated","order"),["LOAN","RETURN"]),
                       (("isolated","checks","TEST-HANDOVER"),1),(("isolated","proofFor"),new)]:
        data=json.loads(raw)
        node=data
        for part in path[:-1]:node=node[part]
        node[path[-1]]=value
        try:scope(data)
        except ValueError:count+=1
        else:raise ValueError("Missing counterexample")
    return count


if __name__=="__main__":
    print("AGENCY_OK",controls())
