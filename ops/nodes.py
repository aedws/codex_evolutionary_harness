"""Mandatory, offline object map for the local delivery profile."""
from collections import Counter
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote
from records import digest, require, identity
import json

HERE=Path(__file__).resolve().parent
STYLE=HERE/"node-map.css"
CONTROLS=HERE/"node-map.js"
CONTRACT="object-map-v1"
LABELS={"Requirement":"요구사항","Task":"작업","Decision":"결정","Module":"모듈","Test":"검사","Release":"배포"}
STATUS={"verified":"검사 통과","unverified":"미검사","stale":"재검사 필요","failed":"검사 실패",
        "running":"새 실행 중","conflicted":"기록 충돌","unknown":"근거 부족"}
BASIS={"confirmed_by_user":"사용자 확인","confirmed_by_code":"코드 확인","confirmed_by_test":"검사 확인",
       "confirmed_by_runtime":"실행 확인","inferred_by_static_analysis":"정적 분석 추론"}
START='<article id="node-map"'
END='<!-- end-object-map -->'


def validate(p):
    require(p.get("node_view")==CONTRACT,"Required node_view is "+CONTRACT)
    neighbors={o["id"]:set() for o in p["objects"]}
    for obj in p["objects"]:
        require(all(isinstance(alias,str) and alias.strip() for alias in obj["aliases"]),"Invalid search alias")
    pairs=set()
    for edge in p.get("connections",[]):
        a,b,kind,why,impact=edge
        require(a in neighbors and b in neighbors and a!=b and (a,b) not in pairs
                and kind in ("convert","blocked","possible")
                and all(isinstance(x,str) and x.strip() for x in (why,impact)),
                "Invalid connection guidance")
        pairs.add((a,b))
    taken={"trace","home","roles","logic","topics","node-map","node-title","node-search","node-results","node-controls","node-route"}
    taken.update("kind-"+name for name in LABELS)
    for k in neighbors:
        require(not k.lower().startswith("node-"),"Reserved node ID "+k)
        for anchor in (k,k+"-links",k+"-proof", "node-"+k):
            require(anchor not in taken,"Reserved or colliding anchor "+anchor)
            taken.add(anchor)
    seen=set()
    for a,r,b,_ in p["relations"]:
        sig=(a,r.strip(),b)
        require(r.strip() and sig not in seen,"Duplicate or blank relation")
        seen.add(sig)
        neighbors[a].add(b)
        neighbors[b].add(a)
    found=set()
    todo=[next(iter(neighbors))]
    while todo:
        k=todo.pop()
        if k not in found:
            found.add(k)
            todo.extend(neighbors[k]-found)
    require(found==set(neighbors),"Disconnected object map: "+", ".join(sorted(set(neighbors)-found)))


def documents(inputs):
    return sorted(n[5:] for n in inputs if n.startswith("Wiki/") and n!="Wiki/objects.html"
                  and n.lower().endswith((".md",".html",".htm")))


def render(p,claims,docs):
    esc=escape
    items={o["id"]:o for o in p["objects"]}
    by_kind={t:[i for i,o in items.items() if o["type"]==t] for t in LABELS}
    titles={k:esc(o["title"]) for k,o in items.items()}
    edges={k:[] for k in items}
    for n,(a,r,b,basis) in enumerate(p["relations"]):
        for here,there,direction,arrow in [(a,b,"out","→"),(b,a,"in","←")]:
            edges[here].append(f'<a class="nm-edge" data-edge="{n}" data-dir="{direction}" data-basis="{basis}" href="#node-{there}">'
                     f'<span>{arrow} {esc(r)}</span><b>{titles[there]}</b><small>{BASIS[basis]}</small></a>')
    types=[]
    select=[]
    panels=[]
    css=[]
    first=by_kind["Requirement"][0]
    for t,label in LABELS.items():
        members=by_kind[t]
        types.append(f'<a class="nm-choice" data-type="{t}" href="#node-{members[0]}"><b>{label}</b><small>{len(members)}</small></a>')
        css.append(f'#node-map:has([data-kind="{t}"]:target) [data-type="{t}"]')
        for i in members:
            o=items[i]
            search=" ".join([i,label,o["title"],*o["aliases"]])
            state=STATUS[claims[i]["state"]]
            pos=(" first" if i==members[0] else "")+(" last" if i==members[-1] else "")
            select.append(f'<a class="nm-obj{pos}" id="node-{i}" data-object="{i}" data-kind="{t}" data-search="{esc(search)}" '
                          f'href="#node-{i}"><small>{i}</small><b>{titles[i]}</b><span>{state}</span></a>')
            guide=esc(p.get("guides",{}).get(i,p.get("guide","")))
            panels.append(f'<div class="nm-focus" data-focus="{i}"><h3>{titles[i]}</h3><p>{esc(o["purpose"])}</p>'
                          f'<div class="nm-open"><a href="#{i}">상세 보기</a><a href="#{i}-proof">검사 근거</a>'
                          f'<a href="index.html{guide}">사용 안내</a></div>'
                          f'<div class="nm-links">{"".join(edges[i])}</div></div>')
    # :target provides navigation without executable content. Each ID is restricted by records.key.
    focus_rules="".join(f'#node-map:has(#node-{i}:target) [data-focus="{i}"]{{display:block}}' for i in items)
    active=", ".join(css+[f'#node-map:not(:has(.nm-obj:target)) [data-type="Requirement"]',
                           f'#node-map:not(:has(.nm-obj:target)) #node-{first}',"#node-map .nm-obj:target"])
    fallback="".join(f'#node-map:has([data-kind="{t}"]:target) [data-kind="{t}"]{{display:flex}}' for t in LABELS)
    book="".join(f'<a data-doc="{esc(n)}" href="{quote(n,safe="/.-_")}">{esc(n)}</a>' for n in docs)
    return f"""<article id="node-map" aria-labelledby="node-title" data-contract="{CONTRACT}">
<style>@supports selector(:has(*)){{
#node-map .nm-focus,#node-map .nm-obj{{display:none}}
#node-map:not(:has(.nm-obj:target)) [data-focus="{first}"]{{display:block}}
#node-map:not(:has(.nm-obj:target)) [data-kind="Requirement"]{{display:flex}}
{focus_rules}{fallback}
{active}{{--nm-arrow:block;background:#172e49;border-color:#589feb;color:#fff}}
}}</style>
<div class="nm-head"><div><h2 id="node-title">프로젝트 노드맵</h2><p>객체 {len(items)}개 · 관계 {len(p["relations"])}개</p></div>
<div class="nm-search" hidden><input id="node-search" type="search" placeholder="객체 이름, ID, 별칭 검색" aria-label="전체 객체와 문서 검색" aria-controls="node-results">
<div id="node-results" role="status" aria-live="polite" hidden></div></div></div>
<div id="node-route" aria-live="polite">유형을 선택하고 연결된 객체를 따라가세요. → 나가는 관계　← 들어오는 관계</div>
<section class="nm-idea" hidden data-key="{identity(p)}" data-rules="{esc(json.dumps(p.get('connections',[]),ensure_ascii=False))}">
<h3>연결 구상</h3>
<p>이 브라우저에 한 쌍을 저장합니다. 저장해도 실행하거나 승인하지 않습니다.</p>
<label>출발 <select></select></label> → <label>도착 <select></select></label>
<button type="button">구상 저장</button> <button type="button">다시 열기</button> <button type="button">연결하면 어떻게 되나요?</button>
<p role="status" aria-live="polite"></p></section>
<div class="nm-tree">
<div class="nm-col"><h3>프로젝트</h3><a class="nm-root" href="#node-map">{esc(p["title"])}</a></div>
<div class="nm-col"><h3>객체 유형</h3><div class="nm-rail">{"".join(types)}</div></div>
<div class="nm-col"><h3>객체</h3><div class="nm-rail">{"".join(select)}</div></div>
<div class="nm-col"><h3>연결과 근거</h3>{"".join(panels)}</div></div>
<details class="nm-docs"><summary>위키 문서 {len(docs)}개</summary><div>{book}</div></details>
</article>{END}"""


class EntryReader(HTMLParser):
    """Require a named, ordinary anchor outside explicitly hidden ancestors."""
    VOID={"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}
    def __init__(self):
        super().__init__()
        self.stack=[]
        self.entry=False

    def handle_starttag(self,tag,attrs):
        if tag in self.VOID:return
        a=dict(attrs)
        hidden=(tag in {"title","script","style","head","textarea","template"} or
                "hidden" in a or a.get("aria-hidden")=="true" or "style" in a or "inert" in a)
        node=tag=="a" and a.get("href")=="objects.html#node-map"
        self.stack.append((tag,hidden,node))

    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0]==tag:
                del self.stack[i:]
                break

    def handle_data(self,text):
        if text.strip() and any(s[2] for s in self.stack) and not any(s[1] for s in self.stack):
            self.entry=True


class MapReader(HTMLParser):
    def __init__(self):
        super().__init__()
        self.group=""
        self.rows=[]

    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if "data-focus" in a:
            self.group=a["data-focus"]
            self.rows.append(("focus",self.group))
        if tag!="a":return
        href=a.get("href","")
        if "data-object" in a:
            self.rows.append(("object",a["data-object"],a.get("id"),a.get("data-kind"),href))
        elif "data-type" in a:self.rows.append(("type",a["data-type"],href))
        elif "data-edge" in a:self.rows.append(("edge",a["data-edge"],self.group,a.get("data-dir"),a.get("data-basis"),href))
        elif "data-doc" in a:self.rows.append(("doc",a["data-doc"],href))
        elif self.group:self.rows.append(("open",self.group,href))


def witness(p,markup,docs):
    parser=MapReader()
    parser.feed(markup)
    parser.close()
    wanted=[]
    for t in LABELS:
        head=next(o["id"] for o in p["objects"] if o["type"]==t)
        wanted.append(("type",t,"#node-"+head))
    for o in p["objects"]:
        k=o["id"]
        wanted.extend([("object",k,"node-"+k,o["type"],"#node-"+k),("focus",k),
                       ("open",k,"#"+k),("open",k,"#"+k+"-proof"),
                       ("open",k,"index.html"+p.get("guides",{}).get(k,p.get("guide","")))])
    for index,(a,_,b,basis) in enumerate(p["relations"]):
        wanted.extend([("edge",str(index),a,"out",basis,"#node-"+b),("edge",str(index),b,"in",basis,"#node-"+a)])
    for doc in docs:wanted.append(("doc",doc,quote(doc,safe="/.-_")))
    require(Counter(wanted)==Counter(parser.rows),"Object map projection mismatch")
    return sorted(wanted),sorted(parser.rows)


def checked(p,claims,docs,html):
    text=html.decode("utf8")
    require(text.count(START)==text.count(END)==1,"Missing or duplicate object map")
    markup=text[text.index(START):text.index(END)+len(END)]
    require(markup==render(p,claims,docs),"Object map differs")
    witness(p,markup,docs)
    return dict(contract=CONTRACT,objects=len(p["objects"]),relations=len(p["relations"]),sha256=digest(markup.encode()))
