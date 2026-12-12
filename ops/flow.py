"""Rebuild project objects from a reviewed test contract and append-only execution facts."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import uuid
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from records import append, atomic, canonical, digest, exclusive, identity, key, read, require, safe, sha
import agent
import readiness
import views
import nodes
import wiki_lean

if (HERE/"audit.py").exists():
    import audit
else:
    sys.path.insert(0,str(HERE.parent/"standards"))
    import audit

TYPES=("Requirement","Task","Decision","Module","Test","Release")
VERSION="project-v6-joint"
MEDIA={"Wiki/objects.html","Wiki/ui.json"}


def wiki(root):
    if (root/"Wiki").is_dir():
        return safe(root,"Wiki")
    require(root.name=="Build" and (root/"seed-manifest.json").is_file(),"Missing wiki")
    return safe(root.parent,"Wiki")


def locate(root,name):
    if name=="Wiki":return wiki(root)
    if name.startswith("Wiki/"):return safe(wiki(root),name[5:])
    return safe(root,name)


def files(root,names):
    result={}
    def add(n):
        p=locate(root,n)
        if p.is_dir():
            for child in sorted(p.iterdir()):
                if n=="Build" and child.name.endswith("_BurstDebugInformation_DoNotShip"):continue
                add(n+"/"+child.name)
        elif n not in MEDIA:
            require(p.is_file(),"Missing input "+n)
            result[n]=sha(p)
    for n in names:add(n)
    return result


FIELDS=("inputs","outputs","conditions","effects","exceptions","recovery","unknown")


def condition_key(rows):
    """Compare explicit quantities. Keep target, connective, scope and open ends.
    A key is a declaration, never evidence of product behavior.
    """
    import re, unicodedata
    # Most feature descriptions are prose. Avoid constructing the unit grammar
    # if even one row has no potential quantity, including a spelled-out count.
    if any(not re.search(r"\d|하나도|(?<!\w)(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉|열)\s",
                         unicodedata.normalize("NFKC",row)) for row in rows):
        return None
    from fractions import Fraction
    operators={"≥":">=","이상":">=","이하":"<=","≤":"<=","초과":">","미만":"<",
               "적어도":">=","최소":">=","최대":"<=","at least":">=","at most":"<=",
               "넘으면":">","보다 크면":">","보다 작으면":"<"}
    units={}
    for dim,scale,aliases in [
        ("s",1,"초 s sec second seconds"),("s",1000,"ms 밀리초"),("s",1000000,"μs 마이크로초"),
        ("s",Fraction(1,60),"분 min"),("s",Fraction(1,3600),"시간 h hr"),
        ("m",1000000,"μm 마이크로미터"),("m",1,"m 미터"),("m",1000,"mm 밀리미터"),("m",100,"cm 센티미터"),("m",Fraction(1,1000),"km 킬로미터"),
        ("g",1,"g 그램"),("g",1000,"mg 밀리그램"),("g",Fraction(1,1000),"kg 킬로그램"),
        ("L",1,"L 리터"),("L",1000,"mL ml 밀리리터"),("ratio",100,"% 퍼센트")]:
        for u in aliases.split():units[u]=(dim,scale)
    for base in ("V","A","W","Hz","Pa","J","B","bit","F","K"):
        for prefix,power in zip(("μ","m","","k","M","G"),(-6,-3,0,3,6,9)):
            units[prefix+base]=(base,Fraction(10)**(-power))
    for i,prefix in enumerate(("Ki","Mi","Gi","Ti"),1):
        units[prefix+"B"]=("B",Fraction(1,1024**i))
    for alias in "개 건 명 회 번 장 대 원 점 배 도 °C 일 주 개월 년".split():
        units[alias]=(alias,1)
    op="|".join(sorted(operators,key=len,reverse=True))+r"|>=|<=|>|<|="
    unit="(?!(?:초과|이상|이하|미만))(?:"+"|".join(sorted(units,key=len,reverse=True))+r"|[A-Za-z가-힣]{1,12}?(?=\s*(?:이상|이하|초과|미만|에\s*한해)))"
    quantity=re.compile(rf"(?P<left>{op})?\s*(?P<n>[+-]?[0-9]+(?:\.[0-9]+)?)\s*(?P<u>{unit})?\s*(?P<right>{op})?")
    native={word:str(i) for i,word in enumerate("한 두 세 네 다섯 여섯 일곱 여덟 아홉 열".split(),1)}
    count=r"(?<!\w)("+"|".join(native)+r")\s+(?=(?:개|건|명|회|번|장|대|권)(?:\s|이면|이다|이상|이하|초과|미만|$))"
    number=r"[+-]?[0-9]+(?:\.[0-9]+)?"
    counters=r"쪽|행|열|장|회|절|번|단계|페이지"
    bound=rf"({number})\s*({unit}|{counters})?"
    output=[]
    for row in rows:
        value=unicodedata.normalize("NFKC",row).replace("−","-")
        value=re.sub(r"\((?:문서|참조|번호|버전|ID|v)\s*[\d.]+\)","",value,flags=re.I)
        value=re.sub(r"보다\s*(?:높|크|많)지\s*않으면","이하이면",value)
        value=re.sub(r"보다\s*(?:낮|작|적)지\s*않으면","이상이면",value)
        value=re.sub(r"보다\s*(?:높으|크|많으|깊으|넓으|길)면|초과하면","초과이면",value)
        value=re.sub(r"보다\s*(?:낮으|작으|적으|얕으|좁으|짧으)면","미만이면",value)
        value=re.sub(r"하나도\s*없으면","0개이면",value)
        value=value.replace("|x|","절댓값")
        value=re.sub(r"영하\s*(?=\d)","-",value)
        value=re.sub(count,lambda m:native[m[1]],value)
        # Fronted comparison: "5 cm보다 폭이 작으면" has the same subject
        # and strict endpoint as "폭이 5 cm 미만이면".
        value=re.sub(rf"^({number}\s*(?:{unit}|[A-Za-z]{{1,12}})?)\s*보다\s+([^0-9,]+?[이가])\s+(작|낮|적|크|높|많)(?:으)?면(?=\s|$)",
                     lambda m:m[2]+" "+m[1]+(" 미만이면" if m[3] in "작낮적" else " 초과이면"),value)
        value=re.sub(r"\|([^|]+)\|",r"\1의 절댓값",value)
        value=re.sub(r"(\S+)의 절댓값",r"절댓값\1",value)
        value=re.sub(r"(?:보다\s*(?:낮은|작은|적은))","미만인",value)
        value=re.sub(r"(?:보다\s*(?:높은|큰|많은))","초과인",value)
        value=re.sub(r"([0-9.]+)\s*(≤|<|>=|≥|>|<=)\s*([가-힣a-zA-Z]+)\s*(?=[<>≤≥])",
                     lambda m:m[3]+{"≤":">=","<":">",">=":"<=","≥":"<=",">":"<","<=":">="}[m[2]]+m[1]+" 그리고 "+m[3],value)
        value=re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))","",value)
        value=re.sub(r"(?i)(?:\b(?:v|rev|ver|version)|버전|일련번호|식별자|시리얼|#)\s*[:.-]?\s*\d+(?:\.\d+)*","",value)
        value=re.sub(r"abs\(x\)|\|x\||절대값","절댓값",value)
        value=re.sub(r"[을를]\s*(?=초과|넘으면)","",value)
        if not re.search(r"\d",value) or re.search(r"(?:상한|하한|기준|한계)\s*(?:초과|미만|이상|이하)|미정|불명|추후|미확인|적당|추가 요건|설정값|별표|대략|내외|약\s*\d|가량|쯤",value):
            return None
        if "부터" in value and "까지" in value:
            interval=re.fullmatch(rf"([^\d+-]*?){bound}\s*부터\s*{bound}\s*까지(?:이다|다|\s+([가-힣]+)한다)?\.?",value.strip())
            if not interval:
                return None
            subject,lo,u,hi,v,action=interval.groups()
            subject=subject.strip()
            numbered=re.fullmatch(rf"(?:([가-힣]+)할\s+)?({counters})\s*번호[는가]?",subject)
            if numbered:
                if action or u or v:
                    return None
                action=numbered[1]
                u=v=numbered[2]
                subject=""
            if bool(u)!=bool(v):
                return None
            dim,scale=units.get(u,(u or "",1))
            other,factor=units.get(v,(v or "",1))
            low,high=Fraction(lo)/scale,Fraction(hi)/factor
            if dim!=other or low>high or (u and re.fullmatch(counters,u) and
                     (low.denominator!=1 or high.denominator!=1)):
                return None
            subject=re.sub(r"[은는이가]$","",subject).replace(" ","")
            output.append((((subject,">=",low,dim),(subject,"<=",high,dim)),"and"+(action or "")))
            continue
        value=re.sub(r"(?:이면서|이고|그리고|및|&&)"," & ",value)
        value=re.sub(r"(?:이거나|또는|\|\|)"," | ",value)
        value=re.sub(r"(?<=\d)\s*(?:과|와)\s*같", " = ",value)
        value=value.replace("넘으면","초과이면")
        value=re.sub(r"(?<!이)하면 "," ",value)
        value=re.sub(r"이?면(?=\s)|일\s*때만?|을\s*때만?|이어야\s*한다|이다$"," ",value)
        value=re.sub(r"(?<=\S)고\s+(?=[^&|]*\d)", " & ", value) if not re.search(r"[&|]",value) else value
        value=re.sub(r"초과한다$", "초과", value)
        value=re.sub(r"(이상|이하|초과|미만)에서",r"\1 ",value)
        parts=[]
        end=0
        for m in quantity.finditer(value):
            left,n,u,right=m.groups()
            if not (left or right or u) or left and right:
                return None
            if re.search(r"(?:약|대략|한도 미정|예시|예를 들어|~의)\s*$",value[:m.start()]) or re.match(r"\s*(?:정도|내외|쯤|가량)",value[m.end():]):
                return None
            subject=re.sub(r"\s+","",value[end:m.start()])
            subject=re.sub(r"(?<=[가-힣])[이가은는]$","",subject)
            dim,scale=units.get(u,(u or "",1))
            sign=left or right or ""
            value_n=Fraction(n)/scale
            sign=operators.get(sign,sign)
            if dim in {"개","건","명","회","번","장","대"} and value_n.denominator==1:
                if sign=="<":sign,value_n="<=",value_n-1
                if sign==">":sign,value_n=">=",value_n+1
            if not subject and not sign and parts and dim=="s" and parts[-1][3]=="s" and not parts[-1][1]:
                last=parts.pop()
                subject=last[0]
                value_n+=last[2]
            parts.append((subject,sign,value_n,dim))
            end=m.end()
        tail=re.sub(r"[\s.,()]+","",value[end:])
        tail=re.sub(r"^(?:일때|이면|인경우|인때|일경우|일경우에만)$","",tail)
        if len(parts)>1 and not ("&" in value and "|" in value):
            join="or" if "|" in value else "and"
            normalized=[]
            subject=""
            for name,sign,num,dim in parts:
                name=name.strip("&|")
                if name:subject=name
                normalized.append((subject,sign,num,dim))
            # A purpose may precede a measured attribute or follow it as a verb.
            if tail.endswith("한다"):
                purpose=tail[:-2]
                tail=""
                normalized=[(purpose+name,sign,num,dim) for name,sign,num,dim in normalized]
            normalized=[(re.sub(r"온도[는가]?(?=섭씨|화씨)","",name),sign,num,dim)
                        for name,sign,num,dim in normalized]
            output.append((tuple(sorted(normalized)),join+tail))
        elif len(parts)==1 and "&" in value:
            subject,sign,num,dim=parts[0]
            fragment=value[:quantity.search(value).start()]+" "+value[end:]
            clauses,action=[],[]
            for part in fragment.split("&"):
                words=part.split()
                if words and words[-1].rstrip(".").endswith("한다"):
                    action.append(words.pop())
                if words:words[-1]=re.sub(r"하$","",words[-1])
                clauses.append(re.sub(r"(?<=[가-힣])[이가은는](?= |$)",""," ".join(words)).replace(" ",""))
            output.append(((("&".join(sorted(clauses)),sign,num,dim),),"and"+"".join(action)))
        else:
            output.append((tuple(parts),tail))
    return tuple(sorted(output,key=repr))


class PendingContract(ValueError):
    """The source remains a draft and cannot support a run or approval."""


def opposed_conditions(left,right):
    """Require matching context around an explicit contrast in a single clause."""
    import re
    if len(left)!=1 or len(right)!=1:
        return False
    for a,b in ((left[0],right[0]),(right[0],left[0])):
        for x,y in (("이고 ","이거나 "),(" 그리고 "," 또는 "),("된 ","되지 않은 "),
                    ("한 ","하지 않은 "),("있으면","없으면"),("평일","주말"),
                    ("오전","오후"),("이전","이후"),("이상","미만"),("초과","이하")):
            if a.count(x)==1 and a.replace(x,y)==b:
                return True
        # Exclusive subset vs. its complement, or all vs. at least one.
        only=re.fullmatch(r"(.+? (\S+))에만 (.+)",a)
        if only and re.fullmatch(re.escape(only[1])+r"[을를] 제외한 모든 "+re.escape(only[2]+"에 "+only[3]),b):
            return True
        every=re.fullmatch(r"(.+?)에서 (?:모두|전부) (.+)",a)
        if every and re.fullmatch(re.escape(every[1])+r" 중 (?:한 \S+이라도|하나라도) "+
                                  re.escape(every[2].replace("에만 ","에 ")),b):
            return True
    return False



def validate_features(plan):
    import re, unicodedata
    ids={o["id"]:o for o in plan["objects"]}
    features=plan.get("features")
    index=plan.get("feature_index")
    help_text=" · .ops/start.py --features 로 초안을 확인하고 누락을 보완한 뒤 새 검토를 받으세요."
    require(isinstance(features,dict) and set(features)==set(ids),"One feature contract per node required"+help_text)
    require(isinstance(index,dict) and set(index)==set(ids),"Missing feature binding"+help_text)
    def norm(text):
        require(isinstance(text,str) and text.isprintable(),"Invalid contract text")
        return "".join(c for c in unicodedata.normalize("NFKC",text).casefold() if c.isalnum())
    empty={"","todo","tbd","fixme","placeholder","na","미작성","작성예정","추후작성","입력하세요","예시","복사"}
    def measurements(key):
        return [(v[1],v[2],v[3]) for clause in key for v in clause[0]]
    def condition_rows(obj,values):
        # Only an explicit heading matching this node is metadata. Keep actual
        # targets and retain the unmodified card for feature_index verification.
        names=[unicodedata.normalize("NFKC",v).strip() for v in (obj["title"],obj["id"])]
        rows,parsed,groups=[],[],{}
        repeated="Repeated entry "+obj["id"]+" · conditions"
        for value in values:
            row=unicodedata.normalize("NFKC",value)
            if ":" in row:
                heading=r"^\s*(?:"+"|".join(map(re.escape,names))+r")\s*:\s*"
                row=re.sub(heading,"",row,flags=re.I)
            label=norm(row)
            require(label not in empty,"Empty feature "+obj["id"]+" · conditions")
            rows.append(row)
            key=condition_key([row])
            if key:parsed.append(key[0])
            # Keep the punctuation guard unless both rows have distinct bounds.
            group=groups.setdefault(label,set())
            bounds=tuple(measurements(key)) if key else None
            require(not group or (bounds and None not in group and bounds not in group),repeated)
            group.add(bounds)
        require(len(set(parsed))==len(parsed),repeated)
        # A prose row leaves the whole-card comparison undecided, but cannot
        # conceal equivalent numeric rows elsewhere on the same card.
        return rows,tuple(sorted(parsed,key=repr)) if len(parsed)==len(rows) else None
    seen=set()
    raw=set()
    parsed_shapes={}
    families={}
    labels=sorted({name.casefold() for n in ids.values() for name in [n["id"],n["title"]]},key=len,reverse=True)
    for k,obj in ids.items():
        card=features[k]
        require(isinstance(card,dict) and set(card)==set(FIELDS),"Incomplete contract "+k+help_text)
        text=[]
        for key_name in FIELDS:
            values=card[key_name]
            require(isinstance(values,list) and values and all(norm(t) not in empty for t in values),
                    "Empty feature "+k+" · "+key_name)
            if key_name=="conditions":
                conditions,threshold=condition_rows(obj,values)
                values=conditions
            else:
                require(len({norm(t) for t in values})==len(values),"Repeated entry "+k+" · "+key_name)
            text.append(" ".join(values))
        # Node labels, punctuation and serial numbers alone cannot justify distinct contracts.
        def shape(row):
            value=unicodedata.normalize("NFKC",row).casefold()
            for name in labels:
                value=re.sub(r"(?<![a-z0-9_])"+re.escape(name.casefold())+r"(?![a-z0-9_])","",value)
            return re.sub(r"[\W\d_]+","",value)
        family=tuple(shape(row) for field,row in zip(FIELDS,text) if field!="conditions")
        for previous,other in families.get(family,[]):
            if previous==conditions:continue
            def prose(lines):
                plain=" ".join(lines)
                plain=re.sub(r"((?:규칙|조항|항목|정책)\s+)\d+번(?=[은는이가]\s)",r"\1번",plain)
                plain=re.sub(r"""[‘“'"][^‘’“”'"]+[’”'"](?=이?라(?:고)?\s*이름\s*붙인)""","",plain)
                plain=re.sub(r"(?i)\bv\d+(?:\.\d+)*[은는]?","",plain)
                if "거나" in plain and "으면" in plain and "고 " not in plain:
                    clauses,action=plain.split("으면",1)
                    return sorted(c.strip() for c in clauses.split("거나")),action
                plain=re.sub(r"(번호|[Ii][Dd]|버전|일련번호)\s*[:.-]?\s*\d+(?:\.\d+)*(?!\d|\.\d|\s*부터)",r"\1",plain)
                plain=re.sub(r"(?:았|었)?고\s+"," & ",plain)
                if " & " in plain and "경우" in plain:
                    prefix,tail=plain.split("경우",1)
                    terms=re.split(r"\s+&\s+",prefix)
                    return sorted(re.sub(r"(?:한|하고|하|은|는)$","",t.strip()) for t in terms),tail
                return plain
            if prose(previous)==prose(conditions):
                raise ValueError("Copied contract "+k)
            if re.search(r"지정한|설정한|설정된|해당 지역|현지 |지난달|평균 |기본값|정해진|정한\s|미정|미확인|별도\s*기준|기준표|추후", " ".join(previous+conditions)):
                raise PendingContract("미결 · "+k+" · 참조하는 기준의 원본과 적용 범위를 확인하세요.")
            if bool(other)!=bool(threshold) or (not threshold and re.search(r"\d"," ".join(previous+conditions))):
                raise PendingContract("미결 · "+k+" · 수치와 참조 기준을 기존 계약·실행과 대조하세요.")
            if not threshold and not opposed_conditions(previous,conditions):
                raise PendingContract("미결 · "+k+" · 구별 가능한 적용 조건과 반례를 확인하세요.")
            if threshold:
                def dimensions(key):
                    return sorted(v[3] for clause in key for v in clause[0])
                if other!=threshold and measurements(other)==measurements(threshold) and len(measurements(other))==1:
                    # A shared threshold alone does not establish that the target changed.
                    if any(re.match(r"^\S+\s+\S+[은는]\s+",t) for t in previous+conditions):
                        raise PendingContract("미결 · "+k+" · 이름 외에 달라진 적용 대상을 확인하세요.")
                if set(dimensions(threshold))!=set(dimensions(other)):
                    raise PendingContract("미결 · "+k+" · 단위와 적용 범위를 확인하세요.")
        families.setdefault(family,[]).append((conditions,threshold))
        def signature(normalize):
            return tuple(threshold if field=="conditions" and threshold else normalize(row)
                         for field,row in zip(FIELDS,text))
        copies=signature(norm)
        require(copies not in raw, "Copied contract "+k)
        raw.add(copies)
        pattern=tuple(map(shape,text))
        semantic=signature(shape)
        require(len(set(pattern))>=4 and any(len(v)>2 for v in pattern),
                "Indistinguishable feature "+k)
        if pattern in parsed_shapes and (not threshold or not parsed_shapes[pattern]):
            raise PendingContract("미결 · "+k+" · 구상을 유지합니다. 기존 계약과 경계 실행을 대조하세요.")
        parsed_shapes[pattern]=bool(threshold)
        require(semantic not in seen,"Repeated feature "+k)
        seen.add(semantic)
        require(index[k]==dict(role=obj["type"],checks=sorted(obj["tests"]),card=identity(card)),
                "Feature binding differs "+k+" · 검토한 뒤 --reindex로 계약을 다시 연결하세요.")


def unique_fields(pairs):
    obj=dict(pairs)
    require(len(obj)==len(pairs),"Duplicate key in project contract")
    return obj


def load_plan(root,*,draft=False):
    plan=json.loads(safe(root,"Work/project.json").read_bytes(),object_pairs_hook=unique_fields)
    require(plan["version"]==1 and plan["kind"] in (*readiness.PRODUCT_KINDS,"harness"),"Unknown contract")
    key(plan["id"])
    if readiness.installed(root):readiness.validate(root,plan)
    if plan["kind"]=="harness":
        require("README.md" in plan["inputs"] and "README.md" in plan["policy_files"],
                "Harness README required in both input and policy inventory")
    required={"id","type","title","purpose","owner","source","criteria","next","limit","tests","aliases"}
    ids={}
    for obj in plan["objects"]:
        require(set(obj)==required and all(isinstance(obj[k],str) and obj[k].strip()
                for k in required-{"tests","aliases"}),"Incomplete or unauthorized object fields")
        k=key(obj["id"])
        require(k not in ids and obj["type"] in TYPES and isinstance(obj["aliases"],list),"Invalid object")
        ids[k]=obj
    require({o["type"] for o in ids.values()}==set(TYPES),"Six object families required")
    test_ids={k for k,v in ids.items() if v["type"]=="Test"}
    checks=plan["checks"]
    require(test_ids==set(checks) and all(x["tests"] and set(x["tests"])<=test_ids for x in ids.values()),
            "Unknown or empty test selection")
    for name,c in checks.items():
        require(c["file"].endswith(".py") and c["marker"].strip() and c["evidence"]
                and 1<=c["timeout"]<=300 and ids[name]["tests"]==[name],"Invalid test")
        safe(root,c["file"])
    for subject,anchor in plan.get("guides",{}).items():
        require(subject in ids and anchor.startswith("#") and key(anchor[1:]),"Unknown document anchor")
    for group in ("roles","topics"):
        require(plan.get(group) and all(x[-1] in ids for x in plan[group]), "Unresolved navigation")
    require(len(set(plan.get("required_jobs",[])))==len(plan.get("required_jobs",[])),"Duplicate required handoff")
    linked=set()
    for a,rel,b,basis in plan["relations"]:
        require(a in ids and b in ids and a!=b and rel and basis in
                {"confirmed_by_user","confirmed_by_code","confirmed_by_test","confirmed_by_runtime","inferred_by_static_analysis"},
                "Unknown relation or provenance")
        linked.update((a,b))
    require(linked==set(ids),"Orphan object")
    require(len(plan["topics"])>=9 and all(t[2] in ids and t[1] for t in plan["topics"]), "Navigation gaps")
    require(plan["inputs"] and "Wiki" in plan["inputs"] and
            (plan["kind"]=="harness" or "Build" in plan["inputs"]), "Incomplete input inventory")
    nodes.validate(plan)
    if not draft:validate_features(plan)
    return plan


def contract(root,plan):
    validate_features(plan)
    modules=[Path(x.__file__) for x in (agent,readiness,views,nodes,audit,wiki_lean,wiki_lean.manual,sys.modules["records"])]+[Path(__file__),wiki_lean.MODEL,nodes.STYLE,nodes.CONTROLS]
    rule={"rule":VERSION,"project":identity(plan),"prose":wiki_lean.outline(wiki(root)),"engine":{p.name:sha(p) for p in modules},
            "verifiers":files(root,[c["file"] for c in plan["checks"].values()]+plan["policy_files"])}

    if readiness.installed(root):
        rule.update(readiness.snapshot(root,plan,files))
    return rule


def configured(root):
    plan=load_plan(root)
    rule=contract(root,plan)
    require(json.loads(safe(root,"Work/policy.json").read_bytes())==rule,
            "Policy changed. Verification stale. Inspect the plan, test sources and generator before sealing.")
    return plan,rule


def target(root,plan,rule):
    names=plan["inputs"]+[p for c in plan["checks"].values() for p in c["evidence"]]
    facts=files(root,names)
    require(facts and all(k in facts for c in plan["checks"].values() for k in c["evidence"]),
            "Evidence outside the input inventory")
    if plan["kind"] in readiness.PRODUCT_KINDS:require(any(k.startswith("Build/") for k in facts),"No product")
    jobs,rev=agent.jobs(root)
    for name in plan.get("required_jobs",[]):
        job=jobs.get(name,{})
        require(job.get("state")=="reviewed","Missing independent review "+name)
        pins=job["returned"]["evidence"]
        require(pins,"Empty reviewed handoff "+name)
        for rel,pin in pins.items():
            path=locate(root,rel)
            require(path.is_file() and sha(path)==pin,"Reviewed handoff changed "+name+" · "+rel+
                    " · Preserve the previous review and request a new one before sealing.")
    if readiness.installed(root):readiness.reviewed(jobs,plan,rule)
    return dict(policy=identity(rule),inputs=facts,environment=dict(python=sys.version.split()[0],platform=sys.platform),
                reviewed={n:jobs[n]["revision"] for n in plan.get("required_jobs",[])})


def reduce_events(events, snapshot, tests):
    # No editable 'passed' field. Only the most recent, correctly paired attempt is eligible.
    if not events:return "unverified",{}
    active=None
    for e in events:
        record=e["data"]
        if e["kind"]=="started":
            if active:return "conflicted",{}
            active=record
        elif e["kind"]=="finished" and active and active["attempt"]==record["attempt"]:
            if record["target"]!=active["target"]:return "conflicted",{}
            active=None
        else:return "conflicted",{}
    if active:return "running",{}
    if record["target"]!=snapshot:return "stale",{}
    rows=record["results"]
    if record.get("cancelled") or record.get("logic_error"):return "failed",{}
    if not tests or set(rows)!=set(tests):return "unknown",{}
    verdict={}
    for id_,r in rows.items():
        good=(r["code"]==0 and r["marker"]==tests[id_]["marker"] and r["log"]
              and set(r["evidence"])==set(tests[id_]["evidence"]) and not record["drift"])
        verdict[id_]="verified" if good else "failed"
    return ("verified" if all(v=="verified" for v in verdict.values()) else "failed"),verdict


def claim_map(plan,status,results):
    claims={}
    for obj in plan["objects"]:
        checks=obj["tests"]
        state=status
        if results:state="verified" if all(results[k]=="verified" for k in checks) else "failed"
        claims[obj["id"]]=dict(state=state,tests=checks,acceptance="pending",
            delivery="local_only",reason=views.REASONS[state])
    return claims


def materialize(root, plan, rule, t, events, certified=None):
    snapshot=identity(t)
    status,results=reduce_events(events,snapshot,plan["checks"])
    last=events[-1] if events else {}
    if status in ("verified","failed") and results:
        first=events[-2]["data"]
        require(set(first["selection"])==set(plan["checks"]) and all(first[k]==t[k] for k in t),
                "Run selection or target record mismatch")
        for id_,item in last["data"]["results"].items():
            require(item["log"]==digest(item["output"].encode()) and
                    (not item["marker"] or matched(item["marker"],item["output"])),"Altered test output")
            require(item["evidence"]=={k:t["inputs"][k] for k in item["evidence"]},"Evidence conflict")
    claims=claim_map(plan,status,results)
    proof=None
    if status=="verified":
        proof=certified or wiki_lean.certify(plan,wiki(root),snapshot,last["data"]["results"],claims,t["inputs"],root)
        require(last["data"].get("logic")==identity(proof),"Wiki proof receipt differs")
    joint=dict(bootstrap=rule["bootstrap"],edition=rule["release"]["edition"],installation=rule["release"]["sha256"],
               review=rule["review"],human="pending") if "bootstrap" in rule else None
    return dict(joint=joint,status=status,claims=claims,logic=proof,snapshot=snapshot,rule=rule["rule"],policy=identity(rule),
                seq=last.get("seq",0),at=last.get("time",""),head=last.get("hash"),results=results,
                documents=nodes.documents(t["inputs"]),agents=t["reviewed"],provenance=last.get("data",{}).get("results",{}))


def binding(project,state,html):
    return dict(joint=state["joint"],project=project["id"],rule=state["rule"],policy=state["policy"],target=state["snapshot"],
                seq=state["seq"],head=state["head"],claims=state["claims"],output=digest(html),
                logic={k:v for k,v in (state["logic"] or {}).items() if k!="program"},
                nodes=nodes.checked(project,state["claims"],state["documents"],html),
                ownership={"author":"Work/project.json","generated":"Wiki/objects.html"},
                relations=identity(project["relations"]),evaluation_time=state["at"])


def validate_site(root,p):
    if p["kind"] in readiness.PRODUCT_KINDS:
        return audit.validate(root)
    with tempfile.TemporaryDirectory(prefix="wiki-review-") as temp:
        stage=Path(temp)
        (stage/"Build").mkdir()
        shutil.copyfile(root/"seed-manifest.json",stage/"Build/seed-manifest.json")
        shutil.copytree(wiki(root),stage/"Wiki")
        return audit.validate(stage)


def matched(marker,output):
    # A negative line such as "NOT_OK" must never satisfy an "OK" expectation.
    return any(line.strip()==marker or line.strip().startswith(marker+" ") for line in output.splitlines())


def repair(root,head):
    """Only deterministic derived files may be restored. Preserve every displaced byte."""
    with exclusive(root,"execution"):
        p,rule=configured(root)
        t=target(root,p,rule)
        events=read(root,"runs")
        state=materialize(root,p,rule,t,events)
        require(state["status"]=="verified" and state["head"]==head,"No matching verified head")
        html=views.render(p,state)
        outputs=[(safe(wiki(root),"objects.html"),html),
                 (safe(root,"Work/projection.json"),canonical(binding(p,state,html)))]
        changed={}
        for path,data in outputs:
            if path.exists():
                original=path.read_bytes()
                if original==data:continue
                pin=digest(original)
                backup=safe(root,"Work/recovery/"+pin+"-"+path.name)
                if backup.exists():
                    require(sha(backup)==pin,"Recovery copy conflicts")
                else:atomic(backup,original)
                require(sha(backup)==pin and sha(path)==pin,"Concurrent edit during repair")
                changed[path.name]=pin
            else:changed[path.name]="missing"
        if changed:
            require(target(root,p,rule)==t,"Changed inputs during repair")
            for path,data in outputs:
                if path.name in changed:
                    require((sha(path) if path.exists() else "missing")==changed[path.name],"Concurrent edit")
                    atomic(path,data)
        verify(root)
        if changed:
            append(root,"repairs","derived_restored",dict(head=head,prior=changed,restored=digest(html)),
                   len(read(root,"repairs")))
        return dict(head=head,preserved=changed,verified=True)


def close_interrupted(root,head):
    with exclusive(root,"execution"):
        events=read(root,"runs")
        require(events and events[-1]["kind"]=="started" and events[-1]["hash"]==head,
                "Specify the exact interrupted head")
        last=events[-1]["data"]
        return append(root,"runs","finished",dict(attempt=last["attempt"],target=last["target"],
                       drift=True,cancelled=True,results={},reason="interrupted execution closed"),len(events))


def verify(root,certified=None):
    p,rule=configured(root)
    t=target(root,p,rule)
    events=read(root,"runs")
    state=materialize(root,p,rule,t,events,certified)
    require(state["status"]=="verified","Verification "+state["status"])
    html=views.render(p,state)
    require((wiki(root)/"objects.html").read_bytes()==html,"Object projection differs")
    require(json.loads(safe(root,"Work/projection.json").read_bytes())==binding(p,state,html),
            "Projection receipt differs")
    audited=validate_site(root,p)
    for name,h in audited.items():
        if name.startswith("Wiki/") and name not in MEDIA:
            require(t["inputs"].get(name)==h,"Unbound wiki input")
    return state


def execute(root):
    with exclusive(root,"execution"):
        p,rule=configured(root)
        t=target(root,p,rule)
        snap=identity(t)
        events=read(root,"runs")
        status,_=reduce_events(events,snap,p["checks"])
        require(status not in ("running","conflicted"),"Resolve incomplete attempt")
        page=safe(wiki(root),"objects.html")
        receipt=safe(root,"Work/projection.json")
        if page.exists() or receipt.exists():
            require(page.exists() and receipt.exists() and sha(page)==json.loads(receipt.read_bytes())["output"],
                    "Generated page edited. Preserve the diff before restoring.")
        run=uuid.uuid4().hex
        history={}
        if "review" in rule:
            review=json.loads(safe(root,readiness.REVIEW).read_bytes())
            require(identity(review)==rule["review"],"Review changed at start")
            history=dict(review=review,rule=rule)
        append(root,"runs","started",dict(**history,attempt=run,target=snap,selection=list(p["checks"]),
               policy=t["policy"],inputs=t["inputs"],environment=t["environment"],reviewed=t["reviewed"]),len(events))
        results={}
        for name,c in p["checks"].items():
            try:
                proc=subprocess.run([sys.executable,"-X","utf8","-B",c["file"]],cwd=root,stdout=subprocess.PIPE,
                     stderr=subprocess.STDOUT,timeout=c["timeout"],env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1",**({"HARNESS_LEAN":str(wiki_lean.executable())} if p["kind"]=="harness" else {})))
                code=proc.returncode
                output=proc.stdout.decode("utf8",errors="replace")[-4096:]
            except (OSError,ValueError,subprocess.TimeoutExpired) as exc:
                code,output=124,str(exc) if isinstance(exc,ValueError) else type(exc).__name__
            results[name]=dict(code=code,marker=c["marker"] if matched(c["marker"],output) else "",
                 output=output,log=digest(output.encode()),evidence={k:t["inputs"][k] for k in c["evidence"]})
        try:
            p2,rule2=configured(root)
            changed=target(root,p2,rule2)!=t
        except (ValueError,OSError,KeyError):
            changed=True
        proof=None
        problem=""
        if not changed and all(r["code"]==0 and r["marker"] for r in results.values()):
            try:
                passed={k:"verified" for k in results}
                proof=wiki_lean.certify(p,wiki(root),snap,results,claim_map(p,"verified",passed),t["inputs"],root)
                p2,rule2=configured(root)
                changed=target(root,p2,rule2)!=t
            except (ValueError,TypeError,KeyError,IndexError,OSError,RuntimeError) as exc:
                problem=str(exc) or type(exc).__name__
        append(root,"runs","finished",dict(attempt=run,target=snap,results=results,drift=changed,
               logic=identity(proof) if proof else None,logic_error=problem),len(events)+1)
        require(not problem,"Wiki logic failed · "+problem)
        require(not changed,"Inputs changed during execution")
        state=materialize(root,p,rule,t,read(root,"runs"),proof)
        html=views.render(p,state)
        atomic(page,html)
        atomic(receipt,canonical(binding(p,state,html)))
        if state["status"]!="verified":
            raise ValueError("Check failed "+str({k:r["output"][-380:] for k,r in results.items()}))
        return verify(root,proof)


def ready(root):
    """Recompute gates in order. Do not expose a successful leaf as overall readiness."""
    report=dict(installation="pending",bootstrap="pending",review="pending",
                verification="pending",delivery="blocked",human="pending")
    gate="installation"
    try:
        require(readiness.installed(root),"Use this command in an installed project")
        report[gate]=readiness.release(root)["sha256"]
        gate="bootstrap"
        require(safe(root,"Work/project.json").is_file(),
                "프로젝트 설정 전입니다. py -3.12 -B .delivery/delivery.py prepare 후 py -3.12 -B .ops/start.py --help 로 입력을 확인하세요.")
        p=load_plan(root,draft=True)
        report[gate]=readiness.original(root,p)["state"]
        gate="review"
        target(root,p,contract(root,p))
        report[gate]="reviewed"
        gate="verification"
        state=verify(root)
        report[gate]=state["status"]
        report.update(delivery="eligible_local",scope=state["joint"]["bootstrap"]["scope"],
                      snapshot=state["snapshot"])
    except (OSError,ValueError,TypeError,KeyError,IndexError,RuntimeError) as exc:
        report[gate]="blocked"
        report["reason"]=str(exc)
    return report


def cli():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root",type=Path,default=Path.cwd())
    cli.add_argument("cmd",choices=["ready","bootstrap","inventory","plan","seal","run","check","ask","status","view","recover","repair","head","proof","outline","draft"])
    cli.add_argument("args",nargs="*")
    a=cli.parse_args()
    root=a.root.resolve()
    if a.cmd=="ready":
        report=ready(root)
        print(json.dumps(report,ensure_ascii=False))
        if report["delivery"]=="blocked":sys.exit("BLOCKED · "+report["reason"])
        return
    if a.cmd=="inventory":
        print(json.dumps(readiness.release(root),ensure_ascii=False,indent=2))
        return
    if a.cmd=="bootstrap":
        require(a.args in ([],["--exercise"],["exercise"]),"Use bootstrap [exercise]")
        print(json.dumps(readiness.bootstrap(root,load_plan(root,draft=True),files,bool(a.args)),ensure_ascii=False,indent=2))
        return
    if a.cmd=="draft":
        p=load_plan(root,draft=True)
        print(json.dumps(wiki_lean.draft(p,wiki(root),files(root,["Wiki"]+(["README.md"] if p["kind"]=="harness" else [])),root),ensure_ascii=False,indent=2))
        return
    if a.cmd=="outline":
        prose=wiki_lean.outline(wiki(root))
        if load_plan(root,draft=True)["kind"]=="harness":prose["README.md"]=sha(safe(root,"README.md"))
        print(json.dumps({"prose":prose,"inline":wiki_lean.displayed(wiki(root)),
               "logic":load_plan(root,draft=True).get("logic")},ensure_ascii=False,indent=2))
        return
    if a.cmd=="proof":
        proof=verify(root)["logic"]
        if a.args==["source"]:sys.stdout.buffer.write(proof["program"].encode())
        else:print(json.dumps({k:v for k,v in proof.items() if k!="program"},ensure_ascii=False,indent=2))
        return
    if a.cmd in ("plan","seal"):
        p=load_plan(root)
        rule=contract(root,p)
        if a.cmd=="seal":
            if readiness.installed(root):target(root,p,rule)
            require(a.args==[identity(rule)],"Review the current contract digest first")
            atomic(safe(root,"Work/policy.json"),canonical(rule))
        print(json.dumps({"digest":identity(rule),"policy":rule},ensure_ascii=False))
        return
    if a.cmd=="head":
        events=read(root,"runs")
        print(json.dumps({k:events[-1][k] for k in ("kind","seq","hash","time")} if events else {}))
        return
    if a.cmd in ("recover","repair"):
        require(len(a.args)==1,"Supply the hash from head")
        print(json.dumps((close_interrupted if a.cmd=="recover" else repair)(root,a.args[0])))
        return
    if a.cmd in ("run","check"):
        state=(execute if a.cmd=="run" else verify)(root)
    else:
        p,rule=configured(root)
        t=target(root,p,rule)
        state=materialize(root,p,rule,t,read(root,"runs"))
        if state["status"]=="verified":verify(root)
        if a.cmd in ("view","ask"):
            print(views.answer(p,state," ".join(a.args),a.cmd=="view"))
            return
    print(json.dumps({k:state[k] for k in ("status","seq","snapshot","results","agents","joint")},ensure_ascii=False))


if __name__=="__main__":
    try:cli()
    except (ValueError,OSError,KeyError,IndexError,TypeError,RuntimeError) as exc:
        sys.exit("BLOCKED · "+str(exc))
