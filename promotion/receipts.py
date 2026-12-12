"""Validate the two independent exercises against events and proof material.
Historical examples stay in Wiki. No run IDs or report pins are compiled here.
"""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"journey"),str(ROOT/"ops")]
from records import identity, read as events, safe
from cli import PIN
from identity import inventory
from roundtrip_edit import PAUSE
OLD="056a070ca429629c71ba9929eba404cef2c709745c34d117ef6e13e2a2c346ac"
PINS=dict(old=OLD,new=PIN)
from trial_data import CODE, EDIT, CHECKER, SOURCE
from trial_edit import EDITOR, CHANGED, CHECK, SRC
from measure import changed_view, need

FIXTURES={"table":(SOURCE,CODE,EDIT,CHECKER),"text":(SRC,EDITOR,CHANGED,CHECK)}
HEX=set("0123456789abcdef")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def valid(s):
    return type(s) is str and len(s)==64 and set(s)<=HEX and s!="0"*64


def collect(kind,folder):
    report=json.loads((folder/"report.json").read_bytes())
    rows=report["rows"]
    need([(r["side"],r["round"]) for r in rows]==[(s,i) for s in ("old","new") for i in (1,2)],"Unequal trials")
    proofs=[]
    for r in rows:
        i,s=r["round"],r["side"]
        copy=safe(folder,str(i)+"/"+s if kind=="table" else f"{s}-{i}")
        need(inventory(copy)["sha256"]==PINS[s] and OLD!=PIN,"Mixed installation")
        before=events(copy,"runs")
        program=subprocess.check_output([sys.executable,"-B","-X","utf8",".ops/flow.py","proof","source"],
                                        cwd=copy,timeout=90).decode("utf8")
        proof=json.loads(safe(copy,"Work/projection.json").read_bytes())
        need(proof["head"]==before[-1]["hash"] and before==events(copy,"runs"),"Changed copy")
        proofs.append(dict(log=before,logic=proof["logic"],program=program,
                           policy=json.loads(safe(copy,"Work/policy.json").read_bytes())))
    return dict(rows=rows,witnesses=proofs)


def verify_views(row,kind):
    # These round trips deliberately exercise the long CLI on *both* releases.
    # Only the separate review-window task measures the compact input.
    query={"table":"python -B -X utf8 journey/cli.py now MOD --project <copy>",
           "text":"py -3.12 -B journey/cli.py now MOD --project <project>"}[kind]
    expected=[(query,1),(query+" --details",1)]
    if kind=="table":
        expected.append((query,0))
        need(row["restored_now"]=="로컬 인도 가능 · 현재 파일의 검사와 검토가 일치합니다.\n"
             "이유 · 등록된 전체 검사와 위키 증명이 같은 판을 가리킵니다.\n"
             "다음 · 결과와 예외를 확인하고 사람이 수락할지 결정하세요.","Wrong restored status")
    views=[s for s in row["steps"] if "journey/cli.py now " in s["cmd"] or "journey/now.py" in s["cmd"]]
    need([(s["cmd"],s["code"]) for s in views]==expected and
         all(s["kind"]=="lookup" for s in views),"Missing or unexpected long query")
    changes={}
    for name,x,y in ((FIXTURES[kind][0],"source","edited"),("Tools/check.py","checker","changed_checker")):
        changes[name]=(row[x],row[y]) if kind=="table" else (row[y],row[x])
    action="변경을 확인하고 새 검토 ID로 초기 설정과 독립 검토 후 다시 검사하세요."
    for i,key in enumerate(("now","now_details")):
        need(row[key]==changed_view(changes,action,details=bool(i)),"Incomplete change view")
        if kind=="text":
            need(views[i]["phase"]=="both-changed" and views[i]["errors"]==sha(b"")
                 and views[i]["output"]==sha((row[key]+"\n").encode()),"Unbound editor output")


def verify_step(row,kind):
    code=row["interrupted_exit"]
    steps=row["steps"]
    need(type(code) is int and code!=0 and all(type(x["code"]) is int and
         type(x["ns"]) is int and x["ns"]>0 and x["cmd"] for x in steps),"Invalid exit or timing")
    need({x["kind"] for x in steps}=={"setup","lookup","retry","interrupt","other"} and
         [x["code"] for x in steps if x["kind"]=="interrupt"]==[code] and
         [x["code"] for x in steps if x["kind"]=="retry"]==[0] and
         [x["code"] for x in steps if ".ops/flow.py recover " in x["cmd"]]==[1,0],
         "Incomplete step trace")
    need([x["code"] for x in steps if "--propose" in x["cmd"]]==[0],"No proposal")
    need([x["code"] for x in steps if x["cmd"].endswith(".ops/flow.py run")]==[0,0,code,0,0]
         and [x["code"] for x in steps if ".ops/flow.py bootstrap exercise" in x["cmd"]]
             == [0]*(3 if kind=="table" else 4),"Missing preparation")
    verify_views(row,kind)
    recovery=[x["kind"] if x["kind"] in ("interrupt","retry") else x["code"] for x in steps
              if x["kind"] in ("interrupt","retry") or ".ops/flow.py recover " in x["cmd"]]
    need(recovery==["interrupt",1,0,"retry"],"Recovery order changed")
    return dict(counts={k:sum(x["kind"]==k for x in steps) for k in
                ("setup","lookup","retry","interrupt","other")},max_ns=max(x["ns"] for x in steps),
                wall_ns=row["elapsed_ns" if kind=="table" else "wall_ns"])


def validate(records):
    seen=set()
    summaries=[]
    need(set(records)==set(FIXTURES),"Missing independent project")
    for kind,pack in records.items():
        src,original,edited,checker=FIXTURES[kind]
        rows=pack["rows"]
        need(len(rows)==len(pack["witnesses"])==4 and
             [(r["side"],r["round"]) for r in rows]==[(s,i) for s in ("old","new") for i in (1,2)],"Incomplete pair")
        for r,w in zip(rows,pack["witnesses"],strict=True):
            need(r["version"]=={"old":"3.5","new":"4.0"}[r["side"]],"Wrong CLI edition")
            need(type(r["round"]) is int and all(r[k] is True for k in
                 ("restored","recovered","wrong_rejected","proposed","blocked")) and
                 r["human"]=="pending" and r["installation"]==PINS[r["side"]]==w["policy"]["release"]["sha256"],"Missing recovery, proposal or isolation")
            need([r[k] for k in ("source","edited","checker")]==[sha(x.encode()) for x in
                 (original,edited,checker)],"Different task")
            changed=CHECK+PAUSE if kind=="text" else CHECKER.replace("if len(cases) != 6:","if not len(cases) == 6:")
            need(r["changed_checker"]==sha(changed.encode()) and r["both_listed"] is True,"Wrong checker")
            summary=verify_step(r,kind)
            need(type(summary["wall_ns"]) is int and summary["wall_ns"]>=sum(s["ns"] for s in r["steps"]),"Invalid elapsed time")
            summaries.append(dict(project=kind,side=r["side"],round=r["round"],**summary))
            log=w["log"]
            need(len(log)==10,"Wrong execution count")
            for i,e in enumerate(log):
                fields={k:v for k,v in e.items() if k!="hash"}
                need(e["stream"]=="runs" and e["seq"]==i+1 and e["previous"]==(log[i-1]["hash"] if i else None)
                     and identity(fields)==e["hash"] and e["kind"]==("finished" if i%2 else "started"),
                     "Journal chain")
            for i in range(0,10,2):
                a,b=log[i]["data"],log[i+1]["data"]
                need(a["attempt"]==b["attempt"] and a["target"]==b["target"]
                     and a["inputs"][src]==r["source" if i in (0,8) else "edited"],"Changed execution")
                need(identity(a["rule"])==a["policy"] and a["rule"]["release"]["sha256"]==PINS[r["side"]] and
                     identity(a["review"])==a["rule"]["review"] and
                     all(a["review"]["sources"][k]==v for k,v in a["rule"]["verifiers"].items()),
                     "Crossed historical review")
                if i==4:
                    need(b["cancelled"] is True and not b["results"],"Missing interrupted trial")
                else:
                    need(not b["drift"] and not b["logic_error"] and b["results"] and
                         all(x["code"]==0 for x in b["results"].values()),"Failed fixture")
            need(identity(w["policy"])==log[8]["data"]["policy"] and
                 w["policy"]["verifiers"]["Tools/check.py"]==r["checker"],"Wrong verifier")
            heads=[r["initial"],r["edited_head"],r["started"],r["closed"],r["retry"]["head"],r["head"]]
            need(heads==[log[k]["hash"] for k in (1,3,4,5,7,9)],"Crossed events")
            # Both attempts use the same formal inputs and theorem text except
            # for the target. Reconstruct each receipt against its own log.
            program=w["program"]
            need(w["logic"]["sha256"]==r["proof"] and w["logic"]["snapshot"]==r["snapshot"]
                 and program.count(r["snapshot"])==1,"Missing proof source")
            for run,k in ((r,9),(r["retry"],7)):
                proof=program.replace(r["snapshot"],run["snapshot"])
                bound=dict(w["logic"],program=proof,snapshot=run["snapshot"],sha256=run["proof"])
                need(run["snapshot"]==log[k]["data"]["target"] and sha(proof.encode())==run["proof"] and
                     identity(bound)==log[k]["data"]["logic"],"Unbound proof")
                heads.extend([run["proof"],run["snapshot"]])
            for pin in heads:
                need(valid(pin) and pin not in seen,"Missing or reused execution evidence")
                seen.add(pin)
    need(len(seen)==80,"Missing event or proof")
    return summaries,sorted(seen)


def controls(records):
    import copy
    validate(records)
    count=0
    for label in records:
        for field in ("head","proof","snapshot","interrupted_exit","new proof","swap","wrong_rejected","step"):
            bad=copy.deepcopy(records)
            a,b=bad[label]["rows"][:2]
            if field in ("head","proof","snapshot"):b["retry"][field]=a["retry"][field]
            elif field=="new proof":b["retry"]["proof"]=sha(b"unknown")
            elif field=="swap":a["retry"],b["retry"]=b["retry"],a["retry"]
            elif field=="step":b["steps"]=[x for x in b["steps"] if x["kind"]!="retry"]
            else:b[field]=None
            try:validate(bad)
            except ValueError:count+=1
            else:raise ValueError("Accepted "+field)
    return count


if __name__=="__main__":
    first,second,dest=(Path(x).resolve() for x in sys.argv[1:])
    need(not dest.is_relative_to(ROOT),"Write outside the product")
    result={"table":collect("table",first),"text":collect("text",second)}
    validate(result)
    need(controls(result)==16,"Missing controls")
    with dest.open("x",encoding="utf8") as stream:json.dump(result,stream,ensure_ascii=False,indent=2)
    print(sha(dest.read_bytes()))
