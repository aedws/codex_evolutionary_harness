"""Bounded Korean claim extraction. Unknown sentences are review candidates, not inferred facts."""
from hashlib import sha256
import json
import re
import sys
import unicodedata
from boundary import LIMITS, wiki_lean, ROOT, require
from visibility import check_css, prose_lines, read_text


EDITION = "3.5"
WIKI = "Wiki/index.html"
MOTTO = "View to OOP, Set up to DOP."
# Lines 34–50 of the frozen goals document below, joined by LF without a final LF.
GOALS_SHA = "a1501d2ea4270f313475765cf18f864c0fb523ea137712060a752f88daa0f132"
ORIGINAL = "https://github.com/aedws/codex_evolutionary_harness/blob/6b978ebd7d0be205634b5609e18f0b95f86f9dde/"
SOURCES = (
    ("설계 문서 5절", "docs/rfcs/RFC-0002-hierarchical-evolutionary-architecture.md#5-검증-가능한-블랙박스"),
    ("원본 계약 7절", "seed/docs/harness/contract.md#7-verifiable-black-boxes"),
    ("최초 목표 원문", "docs/requirements/HARNESS-GOALS.md#L30-L50"),
)
GATES = (
    "- 전에 찾아내던 결함을 계속 찾아냅니다.",
    "- 정상 작업과 선택 가능한 조합, 복구 경로를 유지합니다.",
    "- 같은 목표를 이루는 데 필요한 사용자의 수고를 줄입니다.",
    "- 직전 확정판보다 하네스의 용도와 다음 행동을 이해하기 쉬워졌는지 사용자가 직접 확인합니다.",
    "- **인지 독립성**을 확인합니다. 구현을 읽지 않은 독자가 기능 설명만으로 예측한 결과와 실제 동작을 대조합니다.",
    "- **표현의 자유도**를 확인합니다. 기존 목록에 없던 요구를 여러 노드와 연결하고, 조건과 모르는 부분을 보존한 채 독립 사본에서 시험합니다.",
)
HUMAN = "사람의 수락 여부는 별도로 확인합니다."
COURTESY = "읽고 싶은 만큼만 살펴보세요."
KEEP = "이름 안의 공백과 도시 칸은 그대로 둡니다."
RESTATEMENTS = {
    "이름 중간의 공백은 남아요.",
    "이름 가운데 공백은 유지합니다.",
    "이름 중간의 공백은 지우지 않습니다.",
}


def principles(text, wiki):
    prose = prose_lines(text)
    lines = [s for s, _ in prose]
    initial = [s for s, shown in prose if shown]
    wiki_lines = read_text(wiki, True).splitlines()
    motto = "**" + MOTTO + "**"
    require(lines.count(motto) == 1 and motto in initial and
            motto in text.split("<details", 1)[0].splitlines(), "접기 전의 두 개발 원칙을 확인하세요.")
    require("<h2>" + MOTTO + "</h2>" in wiki and wiki_lines.count(MOTTO) == 1, "위키 개발 원칙 누락")
    for term in ("View to OOP", "Set up to DOP"):
        explanations = [s.split("**", 2)[2].strip() for s in lines if s.startswith("**" + term + "**")]
        require(len(explanations) == 1 and explanations[0] and explanations[0] in wiki_lines,
                "위키와 첫 화면의 원칙 설명 불일치 · " + term)
    for label, path in SOURCES:
        link = "[" + label + "](" + ORIGINAL + path + ")"
        require(sum(s.count(link) for s in lines if "\x60" not in s and "!" + link not in s) == 1,
                "설계 근거 링크 불일치 · " + label)
    rows = [line for line in lines if re.match(r"\|\s*G\d+", line)]
    require(len(rows) == 17 and sha256("\n".join(rows).encode()).hexdigest() == GOALS_SHA,
            "원본 대원칙의 순서 또는 본문 불일치")
    table_header = "| ID | 사용자 원칙 | 최소 계약에 요구되는 결과 |\n|---|---|---|\n"
    require(table_header + "\n".join(rows) in text, "원칙 표의 머리글 또는 본문 누락")
    goals = [" · ".join(line[2:].split(" | ")[:2]) for line in rows]
    require([line for line in wiki_lines if re.match(r"G\d+\s*·", line)] == goals, "위키 대원칙 불일치")
    require("아래 표는 설계 목표입니다." in "\n".join(lines) and "이 목록은 목표입니다." in "\n".join(wiki_lines),
            "원칙과 구현 확인 범위를 구분하세요.")
    require(all(lines.count(line) == 1 and line in initial for line in GATES)
            and "\n".join(GATES) in text, "필수 승격 조건 여섯 가지의 순서·내용·표시 불일치")
    for clause in ("사용자가 이해하는 데 든 노력이 줄었다고 답해야 이 조건이 충족됩니다.",
                   "답이 없거나 판단하기 어려우면 후보의 승격만 보류합니다."):
        require(sum(s.count(clause) for s in lines) == 1, "사용자의 직접 확인 조건 누락")
    require("사용자가 느끼는 이해 비용은 따로 확인합니다." in "\n".join(wiki_lines), "위키의 이해 비용 확인 조건 누락")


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
        require(not re.search(re.escape(EDITION)+r"(?:판|버전|후보|이|은|을|의|가|는|를)*(?:최종판|확정|승격완료|승격됐|승격되었|승인완료)",compact),
                "기술 검사로 판 선택을 확정할 수 없습니다.")
        require(not re.search(r"(?:이해비용|이해도|인지비용|이해하는데든노력).*(?:자동(?:으로)?(?:확인|판정|인정|확정|통과)|"
                              r"감소(?:를확인했|했습니다|확정|로판정)|줄었습니다|줄었다고답했습니다|이미확인)",
                              compact), "개인의 이해 비용은 해당 판을 비교한 사용자의 직접 응답이 필요합니다.")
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
    principles(text,docs[WIKI])
    require(re.findall(r"이 문서는 로컬 CLI ([^\s]+) 기준입니다\.",text)==[EDITION]
            and re.findall(r"<header>Codex Evolutionary Harness\s*/\s*([^\s]+)</header>",docs[WIKI])==[EDITION],
            "현재판 안내 불일치")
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


def principle_controls(docs):
    """A regenerated review list must not excuse these structural omissions."""
    readme, wiki = docs["README.md"], docs[WIKI]
    cases = []
    for line in GATES:
        cases.append(("README.md", readme.replace(line, "")))
    motto = "**" + MOTTO + "**"
    for hidden in (motto, "\n".join(GATES)):
        for pattern in ("<details>\n<summary>참고</summary>\n{}\n</details>",
                        "<!--\n{}\n-->", "~~~\n{}\n~~~"):
            cases.append(("README.md", readme.replace(hidden, pattern.format(hidden))))
    for _, path in SOURCES:
        cases.append(("README.md", readme.replace(ORIGINAL + path, ORIGINAL + "other")))
    rows = [line for line in readme.splitlines() if line.startswith("| G")]
    for row in rows:
        cases.append(("README.md", readme.replace(row, row.replace(" | ", " | 수정 ", 1))))
    cases.extend([
        ("README.md", readme.replace("\n".join(rows), "\n".join(reversed(rows)))),
        ("README.md", readme.replace("답이 없거나 판단하기 어려우면 후보의 승격만 보류합니다.", "")),
        ("README.md", readme.replace("사용자가 이해하는 데 든 노력이 줄었다고 답해야 이 조건이 충족됩니다.", "")),
        ("README.md", readme.replace("아래 표는 설계 목표입니다.", "아래 표는 구현 완료 목록입니다.")),
        (WIKI, wiki.replace("G17 ·", "G16 ·")),
        (WIKI, wiki.replace("사용자가 느끼는 이해 비용은 따로 확인합니다.", "")),
    ])
    for name in docs:
        for sentence in (EDITION + " 최종판입니다.", "이해 비용은 자동으로 통과합니다.",
                         "사용자가 이해하는 데 든 노력이 줄었다고 답했습니다."):
            cases.append((name, docs[name] + "\n\n" + sentence))
    for name, altered in cases:
        require(altered != docs[name], "원칙 대조에 사용할 원문 누락")
        try:
            catalog({**docs, name:altered})
        except ValueError:
            continue
        raise ValueError("원칙 또는 직접 응답 조건의 반례 허용 · " + name)
    return len(cases)


def exercise(docs,baseline):
    count="명단 검사에 쓴 입력은 9가지입니다."
    clause="중복 열 이름과 다른 문자 인코딩은 확인하지 않았습니다."
    rejects=principle_controls(docs)
    accepted=0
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
