"""Translate sealed facts and visible sentences into a finite Lean proposition."""
from html.parser import HTMLParser
import json
import manual
import nodes
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from records import digest, identity, key, require, safe, sha

HERE=Path(__file__).resolve().parent
MODEL=HERE/"Wiki.lean"
VERSION="4.22.0"
COMMIT="ba2cbbf09d4978f416e0ebd1fceeebc2c4138c05"
WIN_SHA="9b5af669d8dc9b5826a1f5427584915eeca659e9bf34c7ee72667b93c0bfdcb0"
THEOREMS=("NoContradictions","MatchesEvidence","PremisesFirst","AllCovered")
# A key includes its condition. Different conditions may legitimately have different actions.
TEXT={
  "human":("pending","사람의 수락 여부는 별도로 확인합니다."),
  "distribution":("local","이 검사의 범위는 로컬 인도까지입니다."),
  "same-input-passed-damaged":("repair","입력이 그대로이고 마지막 검사가 통과했다면 손상된 생성 문서를 repair로 복원합니다."),
  "abandoned-attempt":("recover","작업이 종료되고 시작 기록만 남았다면 recover로 해당 시도를 실패로 닫습니다."),
  "changed-input":("run","입력이 바뀌었다면 변경 내용을 검토한 뒤 run으로 다시 검사합니다.")
}

def defaults():
    return {"sources":[],"sums":[],"steps":[dict(id=name,subject=name,value=value,after=["verified"],inline=name in ("human","distribution"))
                                 for name,(value,_) in TEXT.items()]}


def executable():
    supplied=os.environ.get("HARNESS_LEAN")
    installed=Path(".toolchains")/"lean-4.22.0-windows"/"bin"/"lean.exe"
    candidates=[Path(supplied)] if supplied else [HERE.parent.parent/installed,Path.home()/installed]
    found=shutil.which("lean")
    if found and not supplied:candidates.append(Path(found))
    path=next((p.resolve() for p in candidates if p.is_file()),None)
    require(path is not None,"Lean 4.22.0 required. Run install_lean.py or set HARNESS_LEAN")
    if os.name=="nt":require(sha(path)==WIN_SHA,"Unexpected Lean executable")
    return path


def prove(source):
    exe=executable()
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(("LEAN_","LAKE_"))}
    with tempfile.TemporaryDirectory(prefix="wiki-proof-") as tmp:
        def run(argv,data=b""):
            try:
                p=subprocess.run([str(exe),*argv],cwd=tmp,env=env,input=data,stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT,timeout=45)
            except (OSError,subprocess.TimeoutExpired) as exc:
                raise ValueError("Lean unavailable or timed out") from exc
            out=p.stdout.decode("utf8","replace").strip()
            require(p.returncode==0,"Lean rejected the wiki · "+out[:900])
            return out
        version=run(["--version"])
        require("version "+VERSION+"," in version and COMMIT in version,"Lean version mismatch")
        transcript=run(["--stdin"],source.encode())
    require(transcript.splitlines()==["'"+n+"' does not depend on any axioms" for n in THEOREMS],
            "Lean did not certify all four theorems without axioms")
    return transcript


class Claims(HTMLParser):
    def __init__(self):
        super().__init__()
        self.current=None
        self.found=[]
    def handle_starttag(self,tag,attrs):
        ids=[v for k,v in attrs if k=="data-claim"]
        require(self.current is None,"A formal sentence must be plain text")
        if ids:
            require(tag=="p" and len(attrs)==1 and ids[0],"Use a single <p data-claim> for each statement")
            self.current=key(ids[0])
            self.words=[]
    def handle_data(self,data):
        if self.current:self.words.append(data)
    def handle_endtag(self,tag):
        if self.current:
            require(tag=="p","Close the claim paragraph")
            self.found.append((self.current,"".join(self.words).strip()))
            self.current=None


def outline(wiki):
    text={}
    for path in sorted(wiki.rglob("*")):
        if path.suffix.lower() not in {".md",".html",".htm",".txt"}:continue
        name=path.relative_to(wiki).as_posix()
        if name=="objects.html":continue
        text[name]=sha(safe(wiki,name))
    return text


def displayed(wiki):
    sentences=[]
    for name in outline(wiki):
        path=safe(wiki,name)
        if path.suffix.lower() not in {".html",".htm"}:continue
        scan=Claims()
        scan.feed(path.read_text("utf8"))
        scan.close()
        require(scan.current is None,"Unclosed data-claim")
        require(name=="index.html" or not scan.found,"Place inline claims in Wiki/index.html")
        sentences.extend(scan.found)
    return sentences


def atom(value):
    require(type(value) is int and 0<=value<10**12 or
            type(value) is str and re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,79}",value),"Invalid fact value")
    return value


def encode(rules,steps,snapshot,graph=((),())):
    # Never splice user strings or arbitrary proof terms into Lean code.
    names={}
    def number(x):
        if isinstance(x,tuple):
            return "(1000000 + "+" + ".join(str(atom(y)) for y in x)+")"
        if type(x) is int:return 1000000+atom(x)
        require(len(names)<999999,"Symbol table too large")
        return names.setdefault(x,len(names)+1)
    def refs(ids):return "["+",".join(str(number(i)) for i in ids)+"]"
    def record(*fields):return "  ⟨"+", ".join(map(str,fields))+"⟩"
    def table(name,kind,rows):
        return "def "+name+" : List "+kind+" := [\n"+",\n".join(rows)+"\n]\n"
    require(re.fullmatch("[0-9a-f]{64}",snapshot),"Invalid snapshot")
    source=MODEL.read_text("utf8")+"\n-- snapshot "+snapshot+"\n"
    source+=table("facts","Rule",[record(number(k),number(v),refs(deps)) for k,(v,deps) in rules.items()])
    source+=table("page","Statement",[record(number(i),number(k),number(v),refs(deps)) for i,k,v,deps in steps])
    for label,rows in zip(("expectedMap","observedMap"),graph,strict=True):
        codes=refs(["map/"+json.dumps(row,ensure_ascii=False,separators=(",",":")) for row in rows])
        source+="def "+label+" : List Nat := "+codes+"\n"
    for name,expr in zip(THEOREMS,("consistent page","page.all (agrees facts)","follows facts [] page","(covered facts page && decide (observedMap = expectedMap))")):
        source+="theorem "+name+" : "+expr+" = true := by decide\n#print axioms "+name+"\n"
    return source,[[n,k] for k,n in names.items()]

def certify(p,wiki,snapshot,raw,claims,inputs,root=None):
    return _prove_page(p,wiki,snapshot,raw,claims,inputs,root)


def draft(p,wiki,inputs,root=None):
    """A conditional proof under the declared test premises. Never persist as a run."""
    proof=_prove_page(p,wiki,identity([p,inputs]),None,None,inputs,root)
    return dict(mode="draft",eligible_for_delivery=False,
                premise="검사 통과를 가정한 초안입니다. 실행 결과와 인도 자격은 run과 check에서 판정합니다.",
                manual=proof["manual"],theorems=proof["theorems"],statements=proof["statements"],transcript=proof["transcript"])


def _prove_page(p,wiki,snapshot,raw,claims,inputs,root):
    spec=p.get("logic")
    require(isinstance(spec,dict) and set(spec)=={"steps","sources","sums"},"Missing wiki logic contract")
    rules={}
    steps=[]
    def rule(k,expected,deps):
        require(k not in rules,"Duplicate logical key "+k)
        rules[k]=(atom(expected),deps)
    roots=[]
    for name,c in p["checks"].items():
        if raw is not None:
            row=raw[name]
            passed=(row["code"]==0 and row["marker"]==c["marker"] and
                    row["evidence"]=={f:inputs[f] for f in c["evidence"]})
            require(passed,"No successful evidence for "+name)
        k="test/"+name
        rule(k,"verified",[])
        steps.append((k,k,"verified",[]))
        roots.append(k)
    for o in p["objects"]:
        name=o["id"]
        c=claims[name] if claims is not None else {"state":"verified","tests":o["tests"]}
        if claims is not None:require(c["acceptance"]=="pending" and c["delivery"]=="local_only","Invalid approval scope")
        k="object/"+name
        rule(k,"verified",["test/"+n for n in o["tests"]])
        steps.append((k,k,c["state"],["test/"+n for n in c["tests"]]))
    rule("verified","verified",roots)
    steps.append(("verified","verified","verified",roots))
    for k,(answer,_) in TEXT.items():rule(k,answer,["verified"])
    labels={}
    for src in spec["sources"]:
        require(set(src)=={"id","file","path","test","label"},"Unexpected evidence field")
        name=key(src["id"])
        path=src["file"]
        test=key(src["test"])
        require(path.startswith("Wiki/") and path.endswith(".json") and path in p["checks"][test]["evidence"],
                "Fact outside verified wiki evidence")
        doc=safe(wiki,path[5:])
        data=doc.read_bytes()
        require(digest(data)==inputs[path],"Fact file changed")
        value=json.loads(data)
        require(isinstance(src["path"],list) and src["path"],"Missing JSON path")
        for field in src["path"]:
            if field=="$length" and isinstance(value,list):
                value=len(value)
                continue
            require(isinstance(value,dict) and isinstance(field,str) or
                    isinstance(value,list) and type(field) is int and field>=0,"Invalid JSON path")
            value=value[field]
        rule(name,value,["test/"+test])
        require(isinstance(src["label"],str) and src["label"].strip(),"Missing text label")
        labels[name]=src
    for total in spec["sums"]:
        require(set(total)=={"id","terms","label"} and isinstance(total["terms"],list)
                and len(total["terms"])>=2 and len(set(total["terms"]))==len(total["terms"])
                and isinstance(total["label"],str) and total["label"].strip(),"Invalid sum declaration")
        name=key(total["id"])
        needs=total["terms"]
        require(name not in rules and all(k in labels and type(rules[k][0]) is int for k in needs),
                "Use distinct numeric observations")
        rules[name]=(tuple(rules[k][0] for k in needs),needs)
        labels[name]=total
    require(1<=len(spec["steps"])<=128,"Missing or excessive wiki claims")
    rows=[]
    for step in spec["steps"]:
        require(set(step)=={"id","subject","value","after","inline"} and type(step["inline"]) is bool,"Invalid logical statement")
        i,k,v,after=key(step["id"]),key(step["subject"]),atom(step["value"]),step["after"]
        require(isinstance(after,list) and all(isinstance(x,str) for x in after),"Invalid premise")
        steps.append((i,k,v,after))
        if k in labels:
            src=labels[k]
            text=src["label"].replace("{value}",str(v))
            require(src["label"].count("{value}")==1,"Use one {value} slot")
            where=" + ".join(src["terms"]) if "terms" in src else src["file"]+" → "+" → ".join(map(str,src["path"]))
        else:
            text=TEXT.get(k,("",""))[1]
            where="운영 규칙 · "+k
        rows.append(dict(id=i,text=text,source=where,after=after,inline=step["inline"]))
    booklet=None
    if p["kind"]=="harness":
        require(root is not None,"Harness README root required")
        booklet=manual.extend(root,p,VERSION,THEOREMS,raw,inputs,rules,steps,TEXT)
    docs=nodes.documents(inputs)
    states=claims or {o["id"]:{"state":"unverified"} for o in p["objects"]}
    graph=nodes.witness(p,nodes.render(p,states,docs),docs)
    source,symbols=encode(rules,steps,snapshot,graph)
    try:transcript=prove(source)
    except ValueError as exc:
        bad=[i for i,k,v,_ in steps if k not in rules or (sum(rules[k][0]) if isinstance(rules[k][0],tuple) else rules[k][0])!=v]
        raise ValueError("Wiki claims "+str(bad or [x["id"] for x in rows])+" · "+str(exc)) from exc
    visible={row["id"] for row in rows if row["inline"]}
    for row in rows:
        if row["inline"]:
            require(all("/" in ref or ref=="verified" or ref in visible for ref in row["after"]),
                    "A visible conclusion needs visible premises")
    observed=displayed(wiki)
    expected=[(x["id"],x["text"]) for x in rows if x["inline"]]
    require({"human","distribution"}<={step["subject"] for step in spec["steps"] if step["inline"]},
            "Show approval and delivery scope inline in index.html")
    require(expected==observed,"Formal text, order or data-claim mismatch. Expected "+str(expected)[:500])
    reader=nodes.EntryReader()
    reader.feed((wiki/"index.html").read_text("utf8"))
    reader.close()
    require(reader.entry,"Missing visible objects.html#node-map link in Wiki/index.html")
    return dict(map=dict(contract=nodes.CONTRACT,rows=len(graph[0]),documents=len(docs)),manual=booklet,version=VERSION,commit=COMMIT,theorems=list(THEOREMS),transcript=transcript,
                program=source,sha256=digest(source.encode()),symbols=symbols,statements=rows,
                object_count=len(p["objects"]),test_count=len(roots),snapshot=snapshot)
