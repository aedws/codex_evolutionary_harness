"""HTML and CLI are sibling read models. Neither is a source of verification."""
import html
import re
import nodes

REASONS={
    "unverified":"아직 실행 기록이 없습니다.","stale":"입력이나 규칙이 바뀌어 이전 통과 기록을 제외했습니다.",
    "failed":"필수 검사 중 실패가 있습니다.","running":"새 실행이 끝나지 않았습니다.",
    "conflicted":"사건 순서 또는 대상이 서로 일치하지 않습니다.","unknown":"필수 검사의 범위를 알 수 없습니다.",
    "verified":"해당 버전의 필수 검사가 모두 통과했습니다."}
LABELS={"Requirement":"요구사항","Task":"작업","Decision":"결정","Module":"모듈","Test":"검사","Release":"배포"}
STATUS={"verified":"검사 통과","unverified":"미검사","stale":"재검사 필요","failed":"검사 실패",
        "running":"실행 중","conflicted":"기록 충돌","unknown":"근거 부족"}


def related(plan,subject):
    for a,r,b,basis in plan["relations"]:
        if a==subject:yield "→",r,b,basis
        if b==subject:yield "←",r,a,basis


def answer(p,s,query,exact=False):
    query=query.strip().casefold()
    terms=re.findall(r"[a-z0-9_-]+|[가-힣]+",query)
    def score(o):
        if o["id"].casefold()==query:return 10000
        if exact:return 0
        words=" ".join([o["title"],LABELS[o["type"]]]+o["aliases"]).casefold()
        text=" ".join(o[k] for k in ("purpose","criteria","next")).casefold()
        return sum(8*(t in words)+3*(t in text)+6*any(a.casefold() in t for a in o["aliases"] if len(a)>1)
                   for t in terms)
    items=sorted(p["objects"],key=lambda v:(-score(v),v["id"]))
    if not query or not score(items[0]):raise ValueError("일치하는 객체가 없습니다. Wiki/objects.html에서 전체 목록을 확인하세요.")
    o=items[0]
    claim=s["claims"][o["id"]]
    lines=[LABELS[o["type"]]+" · "+o["title"]+"  "+o["id"],o["purpose"],
           "현재  "+STATUS[claim["state"]]+" · "+claim["reason"],"판정 기준  "+o["criteria"],
           "담당  "+o["owner"],"출처  "+o["source"],"남은 확인  "+o["limit"],"다음 행동  "+o["next"]]
    labels={i["id"]:i["title"] for i in items}
    for direction,r,n,basis in related(p,o["id"]):
        lines.append(f"  {direction} {r} · {labels[n]} ({n}, {basis})")
    for n in o["tests"]:
        lines.append("검사  "+n+" · "+", ".join(p["checks"][n]["evidence"]))
    lines.extend(["실행 순번 "+str(s["seq"])+" · "+s["snapshot"][:12]+" · 사람 수락 미결",
                  "Wiki/objects.html#node-"+o["id"],"Wiki/objects.html#"+o["id"]])
    return "\n".join(lines)


CSS="""
header div,main{max-width:1150px;margin:auto;padding:0 20px}
header div{display:flex;gap:14px;align-items:center;height:55px}header a{margin-left:auto}
main{display:grid;grid-template-columns:210px minmax(0,1fr);gap:35px;padding-bottom:80px}
aside{position:sticky;top:82px;align-self:start;max-height:calc(100vh - 98px);overflow:auto}
aside a{display:block;padding:9px 10px;color:var(--foreground);border-radius:10px}
aside a:hover,.row:hover{background:var(--surface-elevated);text-decoration:none}
aside small{display:block;margin:15px 10px 4px}
.mobile{display:none}h1,h2,h3,p,dl,dd{margin:0}h1{font-size:28px;line-height:1.38;letter-spacing:-.8px}
h2{font-size:19px;margin-bottom:10px}h3{font-size:15px}
.content{min-width:0}article{margin:14px 0}.hero{padding:28px 0 18px}
.hero p,dd,.sub{color:#bec7d1;line-height:1.78}.hero p{margin:9px 0 16px;font-size:16px}
.blue,summary,.status{color:var(--accent-text);font-weight:650}
.cards,.columns{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
.columns{grid-template-columns:repeat(2,minmax(0,1fr));gap:15px}
.cards a{background:var(--surface-elevated);padding:15px 17px;border-radius:14px;color:var(--foreground)}
.cards b{display:block;font-size:17px;margin-top:4px}.cards small{color:#abb7c3}
.row{display:flex;gap:14px;align-items:center;justify-content:space-between;padding:13px 4px;border-top:1px solid var(--border);color:var(--foreground)}
.row small,.badge{white-space:nowrap;color:var(--accent-text);font-size:13px}
dt{margin:15px 0 4px;font-weight:650}code{font:13px/1.7 Consolas,monospace;color:#b6caea;word-break:break-all}
.crumb{margin:24px 0 15px;color:var(--muted)}.crumb a{padding:8px 0}
.pane{scroll-margin-top:68px}
@supports selector(:has(*)) {
body:has(.pane:target,.pane :target) .home{display:none}
.pane:not(:target):not(:has(:target)){display:none}
}
#roles,#home{scroll-margin-top:70px}
.linkline{display:flex;gap:14px;flex-wrap:wrap}.pill{border-radius:10px;padding:10px 13px;background:var(--surface-elevated)}
summary{padding:4px 0}.result{border-radius:12px;padding:14px;background:var(--surface-elevated);margin-top:12px}
footer{margin-top:22px;color:var(--muted);font-size:13px}
@media(max-width:767px){main{display:block;padding:0 14px 42px}header div{padding:0 14px}header small,aside{display:none}
.mobile{display:flex}.mobile a{padding:12px 4px;font-size:13px}h1{font-size:23px}
.cards{gap:7px;grid-template-columns:1fr 1fr}.cards a{padding:13px}.cards b{font-size:15px}
.columns{grid-template-columns:1fr}.row{gap:7px}.row small{font-size:12px}}
"""


def logic_view(p,s):
    proof=s.get("logic")
    if not proof:return '<article id="logic"><h2>위키 논리 검증</h2><p>현재 입력의 증명이 없습니다.</p></article>'
    esc=lambda a:html.escape(str(a),quote=True)
    lines=[]
    for row in proof["statements"]:
        citations=", ".join(row["after"])
        lines.append(f'<li>{esc(row["text"])}<br><small>{esc(row["source"])} · 전제 {esc(citations)}</small></li>')
    names=" · ".join(str(i)+"="+str(k) for i,k in proof["symbols"])
    manual=proof.get("manual")
    guide=""
    if manual:
        sentences="".join("<li>"+esc(text)+"</li>" for text in manual["sentences"].values())
        guide=f"""<details><summary>README와 함께 검증한 내용</summary><ul>{sentences}</ul>
<p>명령 순서 <code>{esc(' → '.join(manual["workflow"]))}</code></p>
<p>README SHA-256 <code>{esc(manual['sha256'])}</code></p></details>"""
    return f"""<article id="logic"><h2>위키 논리 검증</h2>
<p>Lean {esc(proof["version"])}에서 네 정리를 확인했습니다. 객체 {proof["object_count"]}개와 검사 {proof["test_count"]}개의 관계, 아래 {len(lines)}개 문장을 다룹니다.</p>
<p>같은 조건의 결론이 서로 맞고, 등록한 값과 일치합니다. 필요한 전제가 먼저 나오며 필수 항목이 모두 있습니다. 노드맵에서 유형, 객체, 관계 방향, 근거 링크와 문서 경로를 대조한 항목은 {proof["map"]["rows"]}개입니다.</p>
<details><summary>위키의 어떤 문장을 검사했나요?</summary><ol>{"".join(lines)}</ol></details>{guide}
<details><summary>증명 코드와 실행 결과</summary>
<p>대상 <code>{esc(s["snapshot"])}</code></p><p>증명 SHA-256 <code>{esc(proof["sha256"])}</code></p>
<p>관측 수치는 원래 값에 1,000,000을 더해 기호 번호와 구분합니다.</p><p>기호표 <code>{esc(names)}</code></p>
<pre style="white-space:pre-wrap;overflow-wrap:anywhere">{esc(proof["transcript"])}</pre>
<pre style="white-space:pre-wrap;overflow-wrap:anywhere">{esc(proof["program"])}</pre></details>
<p>자유롭게 쓴 설명의 의미와 문장 흐름은 독자가 별도로 검토합니다. <code>{esc(p["command"])} proof</code>로 다시 검사할 수 있습니다.</p></article>"""


def feature(p,i,pair):
    card=p.get("features",{}).get(i)
    if not card:return ""
    labels=dict(inputs="입력",conditions="조건과 조합",outputs="결과",effects="변화와 부작용",
                exceptions="예외",recovery="복구 범위",unknown="미확인")
    return '<article><h2>기능 사용 계약</h2><dl>'+''.join(
        pair(title," · ".join(card[k])) for k,title in labels.items())+'</dl></article>'


def render(p,s):
    esc=lambda v:html.escape(str(v),quote=True)
    objs={o["id"]:o for o in p["objects"]}
    def href(i,caption=None):
        return f'<a href="#{esc(i)}">{esc(caption or objs[i]["title"])}</a>'
    def status(i):
        return STATUS[s["claims"][i]["state"]]
    def row(i,title,tail):
        return f'<a class="row" href="#{esc(i)}"><b>{esc(title)}</b><small>{esc(tail)}  ›</small></a>'
    def pair(k,v):return f'<dt>{esc(k)}</dt><dd>{esc(v)}</dd>'
    nav="";cards="";families=""
    for family,label in LABELS.items():
        members=[o for o in objs.values() if o["type"]==family]
        tag="kind-"+family
        nav+=href(tag,label+"   "+str(len(members)))
        cards+=f'<a href="#{tag}"><small>{len(members)}개 항목</small><b>{label}  ›</b></a>'
        families+=f'<article id="{tag}"><h2>{label}</h2>'+''.join(row(o["id"],o["title"],status(o["id"])) for o in members)+'</article>'
    topics="".join(row(i,t,caption) for t,caption,i in p["topics"])
    actions="".join(f'<a class="pill" href="#{esc(i)}">{esc(label)}  ›</a>' for label,i in p["roles"])
    joint=s.get("joint")
    readiness=""
    if joint:
        boot=joint["bootstrap"]
        scope="격리 시험" if boot["scope"]=="exercise" else "기록된 오너 결정"
        readiness=(f'<p>초기 설정 {esc(boot["state"])} · 로컬 읽기 전용 · {scope} · 독립 검토 {len(s["agents"])}건</p>'
                   f'<details><summary>설치와 검토 지문</summary>설치 <code>{esc(joint["installation"])}</code><br>'
                   f'초기 설정 <code>{esc(boot["binding"])}</code><br>검토 대상 <code>{esc(joint["review"])}</code></details>')
    total=sum(v=="verified" for v in s["results"].values())
    out=[f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(p["title"])} · 프로젝트 탐색</title>
<link rel="stylesheet" href="common.css"><style>{CSS}{nodes.STYLE.read_text("utf8")}</style></head><body>
<header><div><b>{esc(p["title"])}</b><small>프로젝트 탐색</small><a href="index.html">사용 안내로  ↗</a></div></header>
<main><aside><a href="#home">전체 보기</a><a href="#node-map">노드맵</a><a href="#topics">주제별 안내</a><small>객체별 보기</small>{nav}
<small>운영</small><a href="#logic">논리 검증</a><a href="#trace">실행 기록</a><a href="#roles">역할별 시작점</a></aside>
<div class="content"><div class="home" id="home"><div class="hero">
<span class="blue">필수 검사 {total} / {len(p["checks"])}  ·  사람 수락 미결</span>
<h1>{esc(p["headline"])}</h1><p>{esc(p["purpose"])}</p>
{readiness}<div class="linkline" id="roles">{actions}</div></div>
{nodes.render(p,s["claims"],s["documents"])}
<div class="cards">{cards}</div><article id="topics"><h2>무엇을 찾고 있나요?</h2>{topics}</article>
{families}{logic_view(p,s)}<article id="trace"><h2>실행 기록</h2><p>사건 {s["seq"]} · {esc(s["at"])}</p>
<dl>{pair("이번 범위",p["boundary"])}{pair("남은 확인",p["limit"])}</dl>
<details><summary>근거와 검색 범위</summary><p>객체 {len(objs)}개 · 주제 {len(p["topics"])}개 · 관계 {len(p["relations"])}개.
CLI는 이 프로젝트의 이름, 별칭, 목적과 판정 기준을 검색합니다. 파일 본문과 다른 프로젝트는 제외합니다.</p>
<p>사용자 설명은 Work/project.json에서, 검사 결과는 Work/runs.jsonl에서 읽습니다. 표시는 이 실행 시점에 한정됩니다.</p>
<code>{esc(s["snapshot"])}</code></details></article></div>"""]
    for i,o in objs.items():
        claim=s["claims"][i]
        label=LABELS[o["type"]]
        out.append(f"""<div class="pane" id="{i}">
<div class="crumb">{href("home","전체")}　/　{href("kind-"+o["type"],label)}　/　{esc(i)}</div>
<div class="hero"><div class="status">{status(i)}  ·  사람 수락 미결</div>
<h1>{esc(o["title"])}</h1><p>{esc(o["purpose"])}</p>
<div class="linkline">{href("node-"+i,"노드맵")}{href(i+"-proof","검사 근거")} {href("logic","논리 검증")} {href(i+"-links","연결된 항목")} <a href="index.html{esc(p.get("guides",{}).get(i,p.get("guide","")))}">사용 안내</a></div></div>
<article><h2>다음 행동</h2><p>{esc(o["next"])}</p>
<dl>{pair("담당",o["owner"])}{pair("판정 기준",o["criteria"])}{pair("확인할 수 없는 부분",o["limit"])}</dl>
<details><summary>설명의 출처와 명령</summary><p>{esc(o["source"])}</p><code>{esc(p["command"])} view {i}</code></details></article>
{feature(p,i,pair)}<article id="{i}-proof"><h2>검사 근거</h2><p>{esc(claim["reason"])}</p>""")
        for test in o["tests"]:
            item=s["provenance"].get(test,{})
            links=""
            for filename,h in item.get("evidence",{}).items():
                source=f'<a href="{esc(filename[5:])}">{esc(filename)}</a>' if filename.startswith("Wiki/") else esc(filename)
                links+=f'<p>{source}　<code>{esc(h[:16])}</code></p>'
            out.append(f"""<div class="result">{href(test)} · {esc(STATUS.get(s["results"].get(test),status(i)))}
<details><summary>입력 파일과 판정 기록</summary>{links}<p>반환 코드 {esc(item.get("code","미확인"))} · {esc(item.get("marker","관측 없음"))}</p>
<code>{esc(item.get("log",""))}</code></details></div>""")
        out.append(f"""<details><summary>검사 시점과 규칙</summary><p>사건 {s["seq"]} · {esc(s["at"])} · {s["rule"]}</p>
대상 <code>{s["snapshot"]}</code><br>정책 <code>{s["policy"]}</code><br>사건 <code>{s["head"]}</code>
<p>모든 자료는 로컬 범위입니다. 제품 공개와 사람 수락은 별도로 확인합니다.</p></details></article>
<article id="{i}-links"><h2>연결된 항목</h2>""")
        for direction,r,n,basis in related(p,i):
            out.append(row(n,direction+"  "+objs[n]["title"],r)+f'<small>{esc(basis)}</small>')
        out.append(f'</article><div class="linkline">{href("topics","주제 목록으로")}{href("kind-"+o["type"],label+" 목록으로")}</div></div>')
    out.append(f"""<footer>실행 당시의 기록입니다. 최신 상태는 CLI의 check로 확인하세요.</footer></div></main>
<nav class="mobile"><a href="#home">전체</a><a href="#node-map">노드맵</a><a href="#topics">주제</a><a href="#kind-Module">모듈</a><a href="#kind-Test">검사</a><a href="#trace">기록</a></nav><script id="node-controls">{nodes.CONTROLS.read_text("utf8").strip()}</script></body></html>""")
    return "".join(out).encode()
