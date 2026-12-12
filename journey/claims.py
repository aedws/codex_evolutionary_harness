"""Bounded Korean claim extraction. Unknown sentences are review candidates, not inferred facts."""
from hashlib import sha256
from html import unescape
import json
import re
import sys
import unicodedata
from boundary import LIMITS, wiki_lean, ROOT, require


def visible(text):
    text=unicodedata.normalize("NFKC",unescape(text))
    text=re.sub(r"<!--.*?-->|^~~~.*?^~~~|^\x60{3}.*?^\x60{3}", "",text,flags=re.S|re.M)
    text=re.sub(r"<(?:br|/?(?:article|p|h[1-6]|li|details|summary|div))\b[^>]*>","\n",text)
    text=re.sub(r"<[^>\n]*>|\]\([^)\n]*\)|[\u200b-\u200f\ufeff*\x60]","",text)
    text=re.sub(r"(?<!\n)\n(?!\n|[-#|])"," ",text)
    for sentence in re.split(r"(?<=[.!?。])(?:\s+|$)|\n",text):
        sentence=" ".join(sentence.lstrip(" -#>").split())
        if sentence:
            yield sentence


def table():
    names=json.loads((ROOT/"Wiki/names.json").read_bytes())
    return {
        "approval":("같은 기록 묶음","신원","unknown","journey/boundary.py"),
        "count":("명단 검사 입력","가지",names["cases"],"Wiki/names.json"),
        "limit":("명단 검사 제외","관측","unknown","Wiki/names.json"),
        "keep":("명단 내보내기","도시와 이름 안의 공백","unchanged","Wiki/names.json"),
    }


def locate(text,document):
    rows=[]
    expected=table()
    for phrase in visible(text):
        compact=phrase.replace(" ","")
        key=None
        edition="3.3"
        if "사용자조작은" in compact:
            m=re.fullmatch(r"(2\.6R|3\.0)에서(?:복원조건과현재검사를|같은정보를)확인하는사용자조작은(\d+)회입니다[.]?",compact)
            cost=json.loads((ROOT/"Wiki/summary.json").read_bytes())["cost"]
            require(m and int(m[2])==cost[{"2.6R":"before","3.0":"after"}[m[1]]],"판별 조작 수 불일치")
            rows.append(dict(document=document,subject="operations",version=m[1],condition="복원 조건과 현재 검사",
                             unit="회",conclusion=int(m[2]),evidence="Wiki/summary.json"))
            continue
        if re.search(r"누가승인|승인(?:자|주체|했|한사람)|신원|외부원본",compact):
            key="approval"
            require(any(s in compact for s in ("증명할수없","입증할수없","보장할수없","확인할수없","알수없","미확인"))
                    and not re.search(r"(증명|확인|입증|보장)(할수있|합니다|됩니다|가능)|확실|인증됩니다",compact),
                    "승인 주체 확인 범위 충돌 · "+phrase)
        elif "명단검사" in compact and re.search(r"입력|사례",compact):
            key="count"
            m=re.fullmatch(r"(?:(\d+\.\d+)(?:에서|판에서)?)?명단검사(?:에쓴|에사용한|의)?입력은(\d+)(가지|종|개|건|회|행)입니다[.]?",compact)
            require(m is not None,"명단 수치의 기준이나 표현을 검토하세요 · "+phrase)
            edition=m[1] or edition
            require(edition=="3.3" and int(m[2])==expected[key][2] and m[3] in ("가지","종"),
                    "명단 관측 판·단위·수치 불일치 · "+phrase)
        elif "중복열" in compact and ("인코딩" in compact or "문자" in compact):
            key="limit"
            require(compact in ("중복열이름과다른문자인코딩은확인하지않았습니다.",
                                "중복열이름과다른문자인코딩은미확인입니다."),"누락된 예외 · "+phrase)
        elif "이름안의공백과도시칸" in compact:
            key="keep"
            require(compact in ("이름안의공백과도시칸은그대로둡니다.","이름안의공백과도시칸은유지합니다."),
                    "도시 값 보장 불일치 · "+phrase)
        if key:
            condition,unit,value,source=expected[key]
            rows.append(dict(document=document,subject=key,version=edition,condition=condition,
                             unit=unit,conclusion=value,evidence=source))
        elif re.search(r"\d|승인|보장|미확인|수락|확인하지|복원|예외|복구|자동|할 수|인도|반드시|도시|중복\s*열|(?:습니다|입니다|한다|된다|였다|이다)[.!。]?$",phrase):
            rows.append(dict(document=document,review=phrase))
    for k in expected:
        require(sum(r.get("subject")==k for r in rows)==1,"필수 결론 누락 또는 중복 · "+k)
    return rows


def catalog(docs):
    rows=[]
    # The context must precede the question. Spaces in the table are evidence.
    text=docs["README.md"]
    anchors=["회원 명단을 관리하는","거주 도시를 입력","공백까지 남아","이름 앞뒤의 불필요한 공백",
             "이름만 수정한 게 맞을까요?", "모든 칸의 공백","내가 요청한 부분만 바뀐 게 맞아?",
             "검사한 행에서 이름 앞뒤","명단 내보내기에서 근거"]
    offsets=[text.index(t) for t in anchors]
    require(offsets==sorted(offsets),"시연의 맥락과 질문 순서가 다릅니다.")
    result=json.loads((ROOT/"Wiki/names.json").read_bytes())
    for key,label in (("name","이름"),("city","거주 도시")):
        values=[result[stage]["row"][key].replace(" ","·") for stage in ("before","after")]
        row="| "+label+" | "+" | ".join(chr(96)+v+chr(96) for v in values)+" |"
        require(text.splitlines().count(row)==1,"실제 출력과 표의 공백이 다릅니다.")
    for name,text in docs.items():
        rows.extend(locate(text,name))
    return dict(facts=[r for r in rows if "subject" in r],
                independent_review=[r for r in rows if "review" in r])


def audit(docs,pinned):
    check=catalog(docs)
    require(check["facts"]==pinned["facts"],"등록 주장 변경")
    if check["independent_review"]!=pinned["independent_review"]:
        diff=[item for item in check["independent_review"] if item not in pinned["independent_review"]]
        raise ValueError("독립 검토 필요 · "+str(diff[:3]))
    return check


def prove(facts):
    rules={"local":("sample",[])}
    steps=[("local","local","sample",[])]
    for i,row in enumerate(facts):
        key=json.dumps([row[k] for k in ("subject","version","condition","unit")],ensure_ascii=False)
        if row["subject"]=="operations":
            cost=json.loads((ROOT/"Wiki/summary.json").read_bytes())["cost"]
            truth=cost[{"2.6R":"before","3.0":"after"}[row["version"]]]
        else:
            truth=table()[row["subject"]][2]
        rules[key]=(truth,["local"])
        steps.append(("text/"+str(i),key,row["conclusion"],["local"]))
    fingerprint=sha256(json.dumps(facts,sort_keys=True).encode()).hexdigest()
    program,_=wiki_lean.encode(rules,steps,fingerprint)
    wiki_lean.prove(program)
    return fingerprint


def exercise(docs,baseline):
    count="명단 검사에 쓴 입력은 9가지입니다."
    clause="중복 열 이름과 다른 문자 인코딩은 확인하지 않았습니다."
    rejects=accepted=0
    for name,text in docs.items():
        trust=LIMITS["trust"]
        for bad in [text.replace(trust,trust.replace("없습니다","있습니다")),
                    text+"\n\n같은 묶음에 든 기록만으로 누가 승인했는지 증명할 수 있습니다.",
                    text+"\n\n**승인자**의 신원은 이 기록에서\n입증할 수 있습니다.",
                    text+"\n\n공식으로 승인되었습니다.",
                    text+"\n\n도시 칸도 바뀌었습니다.",
                    text+"\n\n모든 중복 열도 통과했습니다.",
                    text+"\n\n도시 값은 무조건 바뀝니다.",
                    text.replace(count,count.replace("9가지","9회")),
                    text.replace(count,count.replace("9가지","8가지")),
                    text.replace(count,"3.1에서 "+count),
                    text.replace(count,"3.2에서 "+count),
                    text.replace(clause,""),
                    text.replace("도시 칸은 그대로 둡니다.","도시 칸은 변경합니다.")]:
            require(bad!=text,"Missing counterexample target")
            try:
                audit({**docs,name:bad},baseline)
            except ValueError:
                rejects+=1
            else:
                raise ValueError("반례 허용 · "+name)
        for good in [text.replace(count,"3.3에서 "+count),
                     text.replace("검사에 쓴 입력은 9가지","검사에 사용한 입력은 9종"),
                     text.replace(clause,clause.replace("확인하지 않았습니다","미확인입니다")),
                     text.replace("도시 칸은 그대로 둡니다.","도시 칸은 유지합니다."),
                     text+"\n\n읽고 싶은 만큼만 살펴보세요."]:
            require(good!=text,"Missing positive case")
            audit({**docs,name:good},baseline)
            accepted+=1
    for original,wrong in [("거주 도시를 입력","정보를 입력"),("모든 칸의 공백","값"),("·부산·","부산"),
                           ("··이·하나··","이·하나"),("공백까지 남아","내용이 남아")]:
        try:audit({**docs,"README.md":docs["README.md"].replace(original,wrong)},baseline)
        except ValueError:rejects+=1
        else:raise ValueError("시연 설명 누락")
    # Two real, distinct editions are allowed to report different effort.
    wiki="Wiki/index.html"
    rows=[r for r in audit(docs,baseline)["facts"] if r["subject"]=="operations"]
    require([(x["version"],x["conclusion"]) for x in rows]==[("2.6R",2),("3.0",1)],"다른 판의 수치 누락")
    try:
        audit({**docs,wiki:docs[wiki].replace("2.6R에서 복원 조건","3.0에서 복원 조건")},baseline)
    except ValueError:
        return dict(blocked=rejects+1,kept=accepted+1)
    raise ValueError("과거 관측값을 다음 판에 적용했습니다.")


if __name__=="__main__":
    docs={p:(ROOT/p).read_text("utf8") for p in ("README.md","Wiki/index.html")}
    if sys.argv[1:]==["--list"]:
        print(json.dumps(catalog(docs),indent=2,ensure_ascii=False))
    else:
        reference=json.loads((ROOT/"Wiki/claims.json").read_bytes())
        observed=audit(docs,reference)
        print(json.dumps(dict(lean=prove(observed["facts"]),**exercise(docs,reference))))
