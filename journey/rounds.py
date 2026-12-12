"""Compare both installations and real stop/recover trials. Never import a project."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
from cli import ROOT
# Archived comparison; fresh installations are checked by promotion/receipts.py.
PIN="c803fd3ff7560a3413c492553fa04978fe40dd609f903855a78aeabe09a7a93c"

REPORTS={
    "data/report.json":"2db835f0fb6d4b126a2aef09dc6b8eb13765aa8d13c47bca55a51ca490a131cc",
    "data2/report.json":"cf9128c2aeade68e6f2a76ec9d93cf59db455e24fd3d0798db5c82f924485c06",
    "editor/report.json":"6e0cad71bdad9f4d3db04e4c3a4b246f32346175c0eb128cf04399209d8162f0",
    "editor2/report.json":"070aef9c3258e60842b383ffc9b6593e0694bb9afebe41df899844910b629002",
}


def need(test):
    if not test:
        raise ValueError("Repeated installation, recovery, review or source differs")


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def valid(pin):
    return type(pin) is str and re.fullmatch("[a-f0-9]{64}",pin) and pin!="0"*64


def validate(item):
    from trial_data import CODE,EDIT
    from trial_edit import EDITOR,CHANGED
    need(item["trials"]==REPORTS and type(item["count"]) is int and item["count"]==8)
    ids=set()
    proofs=set()
    for label,before,after in [("data",CODE,EDIT),("editor",EDITOR,CHANGED)]:
        rows=item[label]
        need(len(rows)==4 and [(x["round"],x["side"]) for x in rows]==
             [(1,"old"),(1,"new"),(2,"old"),(2,"new")])
        for x in rows:
            need(type(x["round"]) is int and x["human"]=="pending" and x["installation"]==PIN
                 and all(x[k] is True for k in ("interrupted","recovered","restored")))
            if label=="editor":
                original,changed=x["original"]["head"],x["changed"]["head"]
                started,closed=x["interrupted_head"],x["cancelled_head"]
                edited=x["changed_source"]
                proof=x["final"]
                need(type(x["interrupted_exit"]) is int and x["interrupted_exit"]!=0 and x["stale_recovery_rejected"] is True
                     and valid(x["wiki"]["original"]) and x["wiki"]["original"]==x["wiki"]["restored"]
                     and x["head"]==proof["head"] and x["checked_cases"]==6)
            else:
                original,changed=x["initial"],x["prior"]
                started,closed=x["started"],x["cancelled"]
                edited=x["edited"]
                proof=x
                need(x["test"]=="EXPORT_OK")
            need(x["source"]==digest(before.encode()) and edited==digest(after.encode()))
            need(all(valid(row[k]) for k in ("snapshot","proof") for row in (proof,x["retry"])))
            for row in (proof,x["retry"]):
                for field in ("proof","snapshot"):
                    need(row[field] not in proofs)
                    proofs.add(row[field])
            for h in (original,changed,started,closed,x["retry"]["head"],x["head"]):
                need(valid(h) and h not in ids)
                ids.add(h)
    return len(ids)


def verify_external(folder):
    for file,pin in REPORTS.items():
        data=(folder/file).read_bytes()
        need(digest(data)==pin)
        report=json.loads(data)
        for key in ("old","new"):
            section=report[key]
            if file.startswith("data"):
                need(section["installation"]==PIN and section["recovery"]["wrong_head"]=="blocked"
                     and [p["ready"]["delivery"] for p in section["phases"]]==
                     ["eligible_local","blocked","eligible_local","blocked","eligible_local"])
            else:
                need(section["install"]==PIN and section["recovery"]["missing"]=="blocked"
                     and section["recovery"]["original"]==section["recovery"]["restored"])
    item=json.loads((ROOT/"Wiki/rounds.json").read_bytes())
    for label in ("data","editor"):
        raw=(folder/("roundtrip-"+label+".json")).read_bytes()
        need(digest(raw)==item["files"][label] and json.loads(raw)["rows"]==item[label])
    need(validate(item)==48)
    return item["files"]


if __name__=="__main__":
    record=json.loads((ROOT/"Wiki/rounds.json").read_bytes())
    need(validate(record)==48)
    for name in ("data","editor"):
        for field,value in (("restored",False),("recovered",None),("interrupted",1),("human","accepted"),
                            ("installation","0"*64),("source","f"*64),("round",True),
                            ("head",record[name][3]["head"])):
            bad=deepcopy(record)
            bad[name][0][field]=value
            try:validate(bad)
            except ValueError:continue
            raise ValueError("Incomplete or repeated evidence")
    print("ROUNDTRIPS_OK")
