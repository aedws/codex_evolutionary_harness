"""Observable terminal cost for a fixed goal. This is not a user study."""
import json
import unicodedata
from actions import previous,consistency
from cli import PREVIOUS,HERE,require,ROOT
from probe import invoke,sha
from regression import git

CONTROL="da247f0067c5b663d084045afc02b6f50428a309"
TASK=" MOD --project ../research/Seed20-Example"
EVIDENCE="journey/evidence/2.5/verified.json"


def height(line):
    col=rows=0
    for ch in line:
        require(ch.isprintable() or ch in (" ","\u3000"),"Unmeasured control character")
        n=0 if unicodedata.combining(ch) else 2 if unicodedata.east_asian_width(ch) in "WF" else 1
        if col+n>100:rows+=1;col=0
        col+=n
    return rows+1


def measure(surfaces,**extras):
    result=dict(actions=len(surfaces),read=0,page_moves=0,output=0,tail_moves=0,
                preparation=0,retries=0,questions=0,knowledge=0,documents=0,decisions=0)
    for raw,tokens in surfaces:
        lines=raw.splitlines()
        require(tokens and all(t in raw for t in tokens),"Answer missing")
        last=max(next(i for i,x in enumerate(lines) if t in x) for t in tokens)
        read=sum(map(height,lines[:last+1]))
        total=sum(map(height,lines))
        result["read"]+=read
        result["output"]+=total
        result["page_moves"]+=(read-1)//30
        result["tail_moves"]+=(total-1)//30
    require(set(extras)<=set(result)-{"actions","read","output","tail_moves","page_moves"},"Unknown work")
    return {**result,**extras}


def improved(old,new):
    require(set(old)==set(new) and all(type(x)==int and x>=0 for x in [*old.values(),*new.values()]),"Bad cost")
    require(0<new["actions"]<old["actions"] and 0<new["read"]<=new["output"]<=30 and new["documents"]==0 and
            all(new[k]<=old[k] for k in old),"Shifted or missing work")


def verify_answer(raw,head):
    expected=["MOD · 로컬 인도 eligible_local · 사람 수락 pending","제품 실행 "+head,
              "2.5 위키 검사 과제 · 사용자 조작 3회 → 2회 · 체감 미측정",
              "상세 근거는 diagnose와 journey/evidence/2.5/verified.json에서 확인합니다."]
    require(raw=="\n".join(expected)+"\n","Conflicting answer or unexpected output")


FLAWS=("prefix","suffix","missing","wrong hash","documents","preparation","questions","knowledge","retries","decisions","zero","wrong count","contradiction")


def costs(field):
    base=field["baseline"]
    head=base["head"]["hash"]
    answer=["eligible_local","pending"]
    proof=(ROOT/EVIDENCE).read_text("utf8")
    doc=(proof,['"old": 3','"new": 2'])
    needed=["로컬 인도 eligible_local","사람 수락 pending","제품 실행 "+head,"2.5 위키 검사 과제","3회 → 2회","체감 미측정"]
    first=measure([(json.dumps(base["ready"],ensure_ascii=False),answer),(json.dumps(base["head"]),[head]),doc],documents=1)
    prev=measure([(json.dumps(field["previous"],ensure_ascii=False,indent=2),answer+[head]),doc],documents=1)
    raw=field["candidate"]["result"]
    verify_answer(raw,head)
    now=measure([(raw,needed)])
    for before in [first,prev]:improved(before,now)
    rejected=[]
    for flaw in FLAWS:
        text=raw
        if flaw=="prefix":text="긴"*3000+"\n"+raw
        if flaw=="suffix":text=raw+"more\n"*60
        if flaw=="missing":text=raw.replace("체감 미측정","")
        if flaw=="wrong hash":text=raw.replace(head,base["ready"]["snapshot"])
        if flaw=="wrong count":text=raw.replace("3회","13회")
        if flaw=="contradiction":text=raw+"사람 수락 approved\n"
        try:
            row=measure([(text,needed)],**({flaw:1} if flaw in now else {}))
            if flaw=="zero":improved(dict(prev,actions=0),dict(row,actions=0))
            else:improved(prev,row)
            verify_answer(text,head)
        except ValueError:rejected.append(flaw)
        else:raise ValueError("Accepted "+flaw)
    return dict(baseline=first,previous=prev,candidate=now,rejected=rejected,
                columns=100,lines=30,human="unmeasured",scope="same installed project, required answer through end of line")


def compare(field,root):
    current,_,head,info=consistency(root)
    base={k:current[k] for k in ("installation","bootstrap","review","verification","delivery","human","scope","snapshot")}
    require(field["baseline"]==dict(ready=base,head=head) and field["snapshot"]==current["snapshot"]
            and field["project"]==current["project"],"Control changed")
    prior=previous(root,CONTROL,"diagnose","MOD")
    require(field["previous"]==prior and prior["run_head"]==head and field["report"]==PREVIOUS==sha(ROOT/EVIDENCE),
            "Wrong prior record")
    require(field["old_steps"]==["py -3.12 -B journey/cli.py diagnose"+TASK,EVIDENCE] and
            field["new_steps"]==["py -3.12 -B journey/cli.py brief"+TASK],"Different measurement")
    actual=invoke(ROOT,["journey/cli.py","brief","MOD","--project",str(root)])
    require(actual==field["candidate"]["result"],"Output changed")
    return costs(field)


def history():
    rows=[]
    for i in range(1,6):
        v="2."+str(i)
        path="journey/evidence/"+v+"/verified.json"
        raw=git("show",CONTROL+":"+path)
        require(raw==(ROOT/path).read_bytes(),"Stale history")
        item=json.loads(raw)
        require(item["version"]==v and item["human"]=="unmeasured" and not item["adopted"] and
                item["old"]>item["new"]>0 and item["scenario"]["recovered"],"Incomplete prior run")
        rows.append(dict(version=v,old=item["old"],new=item["new"],mutants=item["counterexamples"],
                         commands=len(set(item["scenario"]["accepted"])),denials=len(item["scenario"]["refused"]),
                         reading=None))
    return rows
