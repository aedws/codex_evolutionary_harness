"""Executable limits on what the local, finite replay is allowed to claim."""
import hashlib
import json
import re
import unicodedata
from copy import deepcopy
from cli import ROOT, PIN, FLOW, guarded_influence, proposal, require
from transitions import amend, trace
import wiki_lean

LIMITS = {
    "inference": "관측하지 않은 의존성이나 숨은 이력은 화면만 보고 모두 알아낼 수 없습니다.",
    "meaning": "명시한 전제를 증명해도, 사람이 뜻한 조건이 빠짐없이 담겼는지는 그 증명만으로 알 수 없습니다.",
    "cost": "명령 수와 읽는 분량으로 개인의 이해도나 만족도를 확정할 수 없습니다.",
    "trust": "같은 묶음에 든 기록만으로는 누가 승인했는지, 외부 원본과 같은지 독립적으로 증명할 수 없습니다."
}


def scope(text):
    rows=re.findall(r'^<!-- scope:([a-z]+) -->\n- ([^\n]+)$',text,re.M)
    require(len(rows)==text.count('scope:')==len(LIMITS)
            and [key for key,_ in rows]==list(LIMITS),"Scope premise omitted or duplicated")
    rules={"local":("finite",[])}
    steps=[("local","local","finite",[])]
    for key,phrase in rows:
        rules[key]=("unknown",["local"])
        steps.append((key,key,"unknown" if phrase==LIMITS[key] else "unbound",["local"]))
    # Also inventory sensitive statements outside marked paragraphs. Unknown
    # assertions need review. This is not a general Korean entailment checker.
    body=unicodedata.normalize("NFKC",text).replace("**","").replace("\u200b","")
    for phrase in LIMITS.values():
        body=body.replace(unicodedata.normalize("NFKC",phrase),"")
    for sentence in re.split(r"[.!?。\n]",body):
        if (re.search(r"신원|승인자|승인했|누가\s*승인|실제\s*승인|작성자|외부\s*원본|만족도|이해도",sentence)
                and re.search(r"인증|보장|입증|증명|확정|확인할\s*수\s*있|검증할\s*수\s*있",sentence)
                and not re.search(r"없|미측정|미확인|않|못합|필요",sentence)):
            raise ValueError("Unreviewed claim outside scope")
    program,_=wiki_lean.encode(rules,steps,hashlib.sha256(text.encode()).hexdigest())
    wiki_lean.prove(program)
    return hashlib.sha256(program.encode()).hexdigest()


def fingerprint(samples):
    return hashlib.sha256(json.dumps(samples,sort_keys=True,allow_nan=False).encode()).hexdigest()


def evidence(current,proof,expected=None):
    version=current['snapshot']
    require(current['status']=="verified" and re.fullmatch("[0-9a-f]{64}",version)
            and proof['snapshot']==version and (expected is None or expected==version),
            "Snapshot mismatch")
    return version


def measure(steps):
    """One entered command and its complete output per step. Width model, not user research."""
    def rows(line):
        total=0
        for char in line:
            require(char.isprintable(),"Unmeasurable control character")
            if not unicodedata.combining(char):
                total+=2 if unicodedata.east_asian_width(char) in "WF" else 1
        return max(1,(total+99)//100)
    sizes=[sum(rows(x) for x in text.rstrip("\n").split("\n")) for cmd,text in steps]
    return dict(actions=len(steps),lines=sum(sizes),input=sum(len(cmd) for cmd,text in steps),
                scroll=sum((n-1)//30 for n in sizes))


def evaluate(old,new,answer,expected,*,preparation=0,retries=0):
    require(type(preparation) is int and type(retries) is int and preparation==retries==0,
            "Hidden work")
    require(len(new)==len(set(new)) and answer==expected and new and new[-1][1]==answer,"Incomplete or altered answer")
    a,b=measure(old),measure(new)
    require(0<b["actions"] and all(0<=b[k]<=v for k,v in a.items()) and
            any(b[k]<v for k,v in a.items()),"No real reduction")
    return {"baseline":a,"candidate":b,"understanding":"unmeasured"}


def reference(diag,impact,plan):
    require(diag["delivery"]==impact["delivery"]=="eligible_local"
            and diag["snapshot"]==impact["snapshot"] and diag["next"]["command"]==FLOW+"check",
            "Incompatible answers")
    node=diag["node"]
    view=impact["impact"]
    checks=sorted(plan["checks"])
    require(checks==view["full"],"Partial check inventory")
    limits={o["id"]:o["limit"] for o in plan["objects"]}
    return "\n".join([
        f'{node["id"]} · {node["name"]} · 인도 {diag["delivery"]} · 사람 수락 {diag["human"]} · {diag["scope"]}',
        "판 지문 "+diag["snapshot"],"제품 실행 "+diag["run_head"]["hash"],
        "다음 명령 "+FLOW+"check","보장 "+node["guarantee"],"예외 "+limits[node["id"]],
        "추정 검사 "+", ".join(view.get("estimated",view["checks"])),
        "인도 필수 "+", ".join(checks)+" · 선별만으로 인도 불가",
        "불확실성 "+(", ".join(view["fallback"]) or "그래프 밖의 의존성은 미확인"),
        *[f"{key} 예외 {limits[key]}" for key in checks]])+"\n"


def challenge():
    data=json.loads((ROOT/"Demo/Wiki/trace.json").read_bytes())["samples"]
    require(amend(data,fingerprint(data),data)["knowledge"]=="observed","Valid replay lost")
    malformed=deepcopy(data)
    malformed["DZ"][1]["port"]=True
    require(amend(data,fingerprint(data),malformed)["knowledge"]=="UNKNOWN","Loose JSON equality")
    fake=deepcopy(data["DADAZ"])
    fake[1]["fuel"]=200
    invalid=[("Z",[data["DZ"][1]]*2),("",data["Z"][:1]),("DADAZ",fake),("WZ",data["DZ"]),
             ("DZ",data["DZ"][:-1]),("DADAZZ",data["DWSAZZ"]),("X",data["Z"])]
    for keys,rows in invalid:
        try:trace(keys,rows)
        except ValueError:continue
        raise ValueError("Bad history accepted")
    plan=json.loads((ROOT/"Work/project.json").read_bytes())
    for reads in ([],{k:[[]] for k in plan["checks"]},{k:["UNKNOWN"] for k in plan["checks"]}):
        v=guarded_influence(plan,"MOD",reads)
        require("incomplete observations" in v["fallback"] and set(v["checks"])==set(plan["checks"]),
                "Invalid coverage narrowed a selection")
    def draft(run,snap):
        return proposal(plan,["MOD"],"추가 조건",context=dict(execution=run,snapshot=snap,installation=PIN))
    plans=[draft("a"*64,"b"*64),draft("c"*64,"b"*64),draft("a"*64,"d"*64)]
    require(len({p["id"] for p in plans})==3 and all(not p["approved"] and not p["execution"] for p in plans),
            "Proposal lost its version")
    text=(ROOT/"README.md").read_text("utf8")
    proof=scope(text)
    for changed in (text.replace("<!-- scope:cost -->",""),text.replace(LIMITS["trust"],"신원을 보장합니다.")):
        try:scope(changed)
        except ValueError:continue
        raise ValueError("Unreviewed scope accepted")
    ref={"status":"verified","snapshot":"a"*64}
    evidence(ref,ref,ref["snapshot"])
    for p,expected in [(ref,"b"*64),({"snapshot":"b"*64},None),(ref,"")]:
        try:evidence(ref,p,expected)
        except ValueError:continue
        raise ValueError("Stale edition")
    return dict(replay=len(data),history_refusals=len(invalid)+1,scope_proof=proof,
                invalid_observations=3,unbound_versions=3,changed_limit_claims=2)


def compare_commands(baseline,answer,plan):
    expected=reference(json.loads(baseline[0][1]),json.loads(baseline[1][1]),plan)
    cmd="py -3.12 -B journey/cli.py summary MOD --project ../trial"
    new=[(cmd,answer)]
    result=evaluate(baseline,new,answer,expected)
    bad=[(new,1,0),(new,0,1),(new+new,0,0),([(cmd,answer+"추가\n"*400)],0,0),
         ([(cmd,answer[:-15])],0,0),([(cmd+"x"*500,answer)],0,0),
         ([(cmd,answer.replace("pending","approved"))],0,0)]
    for variant,prep,retry in bad:
        try:evaluate(baseline,variant,variant[0][1],expected,preparation=prep,retries=retry)
        except ValueError:continue
        raise ValueError("Cost was hidden")
    result["negative_controls"]=len(bad)
    return result


if __name__=="__main__":print(json.dumps(challenge(),indent=2))
