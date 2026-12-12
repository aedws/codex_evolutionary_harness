"""Bounded Korean claim extraction. Unknown sentences are review candidates, not inferred facts."""
from hashlib import sha256
import json
import re
import sys
import unicodedata
from boundary import LIMITS, wiki_lean, ROOT, require
from visibility import check_css, read_text


EDITION = "3.4"
WIKI = "Wiki/index.html"
HUMAN = "사람의 수락 여부는 별도로 확인합니다."
COURTESY = "읽고 싶은 만큼만 살펴보세요."
KEEP = "이름 안의 공백과 도시 칸은 그대로 둡니다."
RESTATEMENTS = {
    "이름 중간의 공백은 남아요.",
    "이름 가운데 공백은 유지합니다.",
    "이름 중간의 공백은 지우지 않습니다.",
}


def visible(text,document=None):
    # Parse real tags before normalizing their contents. Escaped text, code
    # blocks and unknown sentence endings must not disappear from the review.
    text=unicodedata.normalize("NFKC",read_text(text,document==WIKI))
    text=re.sub(r"[\u200b-\u200f\ufeff*\x60]","",text)
    for sentence in re.split(r"(?<=[.!?。])(?:\s+|$)|\n",text):
        sentence=" ".join(re.sub(r"^\s*(?:-|#{1,6}|>)\s+","",sentence).split())
        if sentence:
            yield sentence


def table():
    names=json.loads((ROOT/"Wiki/names.json").read_bytes())
    require(names["answer"]==KEEP and names["human"]=="pending","명단의 보존·수락 근거 불일치")
    before,after=(names[stage]["row"] for stage in ("before","after"))
    require(before["city"]==after["city"] and before["name"].strip(" ")==after["name"]
            and " " in after["name"],"명단의 공백 보존 표본 불일치")
    return {
        "approval":("같은 기록 묶음","신원","unknown","journey/boundary.py"),
        "count":("명단 검사 입력","가지",names["cases"],"Wiki/names.json"),
        "limit":("명단 검사 제외","관측","unknown","Wiki/names.json"),
        "keep":("명단 내보내기","도시와 이름 안의 공백","unchanged","Wiki/names.json"),
    }


def locate(text,document):
    rows=[]
    expected=table()
    human=0
    for phrase in visible(text,document):
        compact=phrase.replace(" ","")
        key=None
        edition=EDITION
        # These exact restatements add no condition. The corresponding
        # complete, evidence-backed keep fact is still required exactly once.
        if phrase in RESTATEMENTS or phrase==COURTESY:
            continue
        if compact==HUMAN.replace(" ",""):
            human+=1
        require(not re.fullmatch(r"(?:(이름|성명)(의)?(안|중간|가운데|내부)|(거주)?도시(칸)?)"
                                 r"(의)?공백(도|을|이|은)?(지워집니다|지웠습니다|지웁니다|없앱니다|"
                                 r"없어집니다|삭제합니다|제거합니다|사라집니다|제거됩니다)[.!]?",compact),
                "명단의 공백 보존 조건 충돌 · "+phrase)
        require(not re.search(r"(사람|사용자).*수락.*(자동|완료|accepted|불필요|필요없)",compact,re.I),
                "사람의 수락 범위 충돌 · "+phrase)
        if "사용자조작은" in compact:
            m=re.fullmatch(r"(2\.6R|3\.0)에서(?:복원조건과현재검사를|같은정보를)확인하는사용자조작은(\d+)회입니다[.]?",compact)
            cost=json.loads((ROOT/"Wiki/summary.json").read_bytes())["cost"]
            require(m and int(m[2])==cost[{"2.6R":"before","3.0":"after"}[m[1]]],"판별 조작 수 불일치")
            rows.append(dict(document=document,subject="operations",version=m[1],condition="복원 조건과 현재 검사",
                             unit="회",conclusion=int(m[2]),evidence="Wiki/summary.json"))
            continue
        if re.search(r"누가승인|승인(?:자|주체|했|한사람)|신원|외부원본",compact):
            key="approval"
            trust=LIMITS["trust"].replace(" ","")
            require(compact in {trust,trust.replace("증명","입증")},
                    "승인 주체 확인 범위 충돌 · "+phrase)
        elif "명단검사" in compact and re.search(r"입력|사례",compact):
            key="count"
            m=re.fullmatch(r"(?:(\d+\.\d+)(?:에서|판에서)?)?명단검사(?:에쓴|에사용한|의)?입력은(\d+)(가지|종|개|건|회|행)입니다[.]?",compact)
            require(m is not None,"명단 수치의 기준이나 표현을 검토하세요 · "+phrase)
            edition=m[1] or edition
            require(edition==EDITION and int(m[2])==expected[key][2] and m[3] in ("가지","종"),
                    "명단 관측 판·단위·수치 불일치 · "+phrase)
        elif "중복열" in compact and ("인코딩" in compact or "문자" in compact):
            key="limit"
            require(compact in ("중복열이름과다른문자인코딩은확인하지않았습니다.",
                                "중복열이름과다른문자인코딩은미확인입니다."),"누락된 예외 · "+phrase)
        elif re.search(r"이름(안|중간|가운데)의?공백과(거주)?도시(칸|값)",compact):
            key="keep"
            require(re.fullmatch(r"이름(안|중간|가운데)의?공백과(거주)?도시(칸|값)은(그대로둡니다|유지합니다)\.",compact),
                    "도시 값 보장 불일치 · "+phrase)
        if key:
            condition,unit,value,source=expected[key]
            rows.append(dict(document=document,subject=key,version=edition,condition=condition,
                             unit=unit,conclusion=value,evidence=source))
        else:
            # No keyword or sentence-ending test: fragments, headings and
            # standalone code examples all default to independent review.
            rows.append(dict(document=document,review=phrase))
    require(human==1,"사람의 수락 조건 누락 또는 중복")
    for k in expected:
        require(sum(r.get("subject")==k for r in rows)==1,"필수 결론 누락 또는 중복 · "+k)
    return rows


def catalog(docs):
    rows=[]
    require(set(docs)=={"README.md",WIKI},"검토 문서 누락")
    check_css((ROOT/"Wiki/common.css").read_bytes())
    # The context must precede the question. Spaces in the table are evidence.
    text=docs["README.md"]
    require("이 문서는 로컬 CLI "+EDITION+" 기준입니다." in text,"현재판 안내 불일치")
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
    for name in ("README.md",WIKI):
        rows.extend(locate(docs[name],name))
    return dict(facts=[r for r in rows if "subject" in r],
                independent_review=[r for r in rows if "review" in r])


def audit(docs,pinned):
    check=catalog(docs)
    require(check["facts"]==pinned["facts"],"등록 주장 변경")
    if check["independent_review"]!=pinned["independent_review"]:
        diff=[item for item in check["independent_review"] if item not in pinned["independent_review"]]
        if not diff:
            diff=[item for item in pinned["independent_review"] if item not in check["independent_review"]]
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
                    text.replace(count,"3.3에서 "+count),
                    text.replace(count,"-"+EDITION+"에서 "+count),
                    text.replace(HUMAN,""),
                    text.replace(HUMAN,"사용자 수락이 완료되었습니다."),
                    text.replace(trust,trust[:-1]+" 단, 사용자는 이미 수락했습니다."),
                    text.replace(clause,""),
                    text.replace("도시 칸은 그대로 둡니다.","도시 칸은 변경합니다.")]:
            require(bad!=text,"Missing counterexample target")
            try:
                audit({**docs,name:bad},baseline)
            except ValueError:
                rejects+=1
            else:
                raise ValueError("반례 허용 · "+name)
        for sentence in ("이름 중간의 공백도 지워집니다.", "성명 가운데 공백을 삭제합니다.",
                         "거주 도시의 공백을 지웠습니다.", "사용자의 수락 상태는 accepted입니다.",
                         "가운데 빈칸 역시 사라져요", "보이는 전부", "~~~\n빈칸 제거됨\n~~~",
                         "&lt;검토 밖 문구&gt;", "입력마다 달라질지도."):
            altered={**docs,name:text+"\n\n"+sentence}
            try:
                audit(altered,baseline)
            except ValueError:
                rejects+=1
            else:
                raise ValueError("새 설명을 놓쳤습니다 · "+name+" · "+sentence)
        for good in [text.replace(count,EDITION+"에서 "+count),
                     text.replace("검사에 쓴 입력은 9가지","검사에 사용한 입력은 9종"),
                     text.replace(clause,clause.replace("확인하지 않았습니다","미확인입니다")),
                     text.replace("도시 칸은 그대로 둡니다.","도시 칸은 유지합니다."),
                     text.replace(KEEP,"이름 가운데 공백과 거주 도시 값은 유지합니다."),
                     text.replace(trust,trust.replace("증명","입증")),
                     *[text+"\n\n"+s for s in sorted(RESTATEMENTS)],
                     text+"\n\n읽고 싶은 만큼만 살펴보세요."]:
            require(good!=text,"Missing positive case")
            audit({**docs,name:good},baseline)
            accepted+=1
    paragraph='<p data-claim="human">'+HUMAN+'</p>'
    wiki=docs[WIKI]
    require(wiki.count(paragraph)==1,"수락 문단을 확인하세요.")
    for replacement in [
        '<div hidden>'+paragraph+'</div>', '<section aria-hidden="true">'+paragraph+'</section>',
        '<div style="display: none !important">'+paragraph+'</div>',
        '<div class="hidden">'+paragraph+'</div>', '<details><summary>열기</summary>'+paragraph+'</details>',
        '<style>#flow{display:none}</style>'+paragraph, '<template>'+paragraph+'</template>',
        '<div inert>'+paragraph+'</div>', paragraph.replace("<p ","<p HiDdEn='false' "),
        paragraph.replace(HUMAN,'<span style="visibility:hidden">'+HUMAN+'</span>'),
        paragraph.replace(HUMAN,'<span style="opacity:0">'+HUMAN+'</span>'),
        paragraph.replace(HUMAN,'<title>'+HUMAN+'</title>'),
        '<div style="font-weight:bold; opacity:0">'+paragraph+'</div>',
        paragraph.replace('data-claim','class="invisible" data-claim'),
        paragraph.replace("사람의",'<span hidden>사람의</span>'),
        "<!--"+paragraph+"-->",
    ]:
        try:
            audit({**docs,WIKI:wiki.replace(paragraph,replacement)},baseline)
        except ValueError:
            rejects+=1
        else:
            raise ValueError("보이지 않는 전제 허용 · "+replacement)
    for inline in ("strong","em","span",'span style="font-weight:bold;"'):
        replacement=paragraph.replace(HUMAN,"<"+inline+">"+HUMAN+"</"+inline.split()[0]+">")
        audit({**docs,WIKI:wiki.replace(paragraph,replacement)},baseline)
        accepted+=1
    css=(ROOT/"Wiki/common.css").read_bytes()
    try:
        check_css(css+b'\n[data-claim="human"]{display:none}')
    except ValueError:
        rejects+=1
    else:
        raise ValueError("외부 스타일시트의 전제 숨김 허용")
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
