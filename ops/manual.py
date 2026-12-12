"""Parse the visible README assertions, then check them in the same Lean instance as the wiki."""
import ast
import json
import re
from pathlib import Path
from records import digest, require, safe

STAGES=("outline","draft","bootstrap","plan","seal","run","check","proof","ready","package","compare")
FORMATS={
    "node-view":"모든 새 프로젝트에 적용하는 노드맵 계약은 {v}입니다.",
    "edition":"이 문서는 로컬 CLI {v} 기준입니다.",
    "seed":"새 프로젝트의 씨앗 버전은 {v}입니다.",
    "contract":"씨앗에는 계약 {v}이 적용됩니다.",
    "files":"설치할 때 원본 파일 {v}개의 지문을 대조합니다.",
    "lean":"논리 검증에 쓰는 Lean 버전은 {v}입니다.",
    "families":"위키에서 탐색하는 객체 유형은 {v}가지입니다.",
    "modules":"하네스의 회귀 검사 대상은 테스트 모듈 {v}개입니다.",
    "tests":"현재 버전의 필수 회귀 검사는 {v}건입니다.",
    "theorems":"Lean은 동일한 입력에 대해 정리 {v}개를 검사합니다.",
    "sample-count":"같은 검사에 쓴 입력은 {v}가지입니다.",
    "revision-count":"비교한 코드의 버전은 최초본과 변경본, 수정본을 합쳐 {v}개입니다.",
    "failed-check":"변경본 검사에서 나온 종료 코드는 {v}입니다.",
    "criteria":"후속 승급 전에 따로 판정한 위험은 {v}가지입니다.",
    "draft":"초안으로 인도할 수 {v}.",
    "adoption":"격리 시험이 끝나면 기존 프로젝트에 자동으로 적용되는 변경은 {v}.",
}
VERSIONS={"edition","seed","lean"}
# All keys here are also subjects in the wiki. No separate truth table for the README.
CROSS=("human","distribution","same-input-passed-damaged","abandoned-attempt","changed-input")
MARKER=re.compile(r"<!-- lean:([a-z-]+) -->")
STEP=re.compile(r"py -3\.12 -B \.(ops/flow|delivery/delivery)\.py ([a-z]+)(.*)")

def observations(root,p,version,theorems,raw):
    seed=json.loads(safe(root,"seed-manifest.json").read_bytes())
    tree=ast.parse(safe(root,"scripts/kit.py").read_text("utf8"))
    definitions=[ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
                 and any(isinstance(t,ast.Name) and t.id=="TESTS" for t in n.targets)]
    require(len(definitions)==1 and len(set(definitions[0]))==len(definitions[0]),"Ambiguous kit tests")
    require(all(safe(root,"tests/test_"+name+".py").is_file() for name in definitions[0]),"Missing test module")
    count=int(p["checks"]["TEST-CORE"]["marker"].split()[1])
    if raw is not None:
        lines=raw["TEST-CORE"]["output"].splitlines()
        require(any(line.startswith("Ran "+str(count)+" tests in ") for line in lines),"Unobserved test count")
    channel=ast.parse(safe(root,"promotion/channel.py").read_text("utf8"))
    flags=[ast.literal_eval(x.value) for x in ast.walk(channel) if isinstance(x,ast.keyword)
           and x.arg in ("automatic_project_adoption","project_adoption")]
    require(flags==[False,False],"Review the new adoption policy")
    wiki=root/"Wiki" if (root/"Wiki").is_dir() else root.parent/"Wiki"
    record=json.loads(safe(wiki,"observations.json").read_bytes())
    summary=json.loads(safe(wiki,"summary.json").read_bytes())
    example={"sample-count":len(record["cases"]["cases"]),"revision-count":len(record["inputs"]),
             "failed-check":record["changed"]["exit"],"criteria":len(summary["requirements"]),
             "node-view":p["node_view"]}
    return dict(**example,edition=p["title"].split()[-1],seed=seed["distribution_version"],
                contract=seed["contract_version"],files=len(seed["files"]),lean=version,
                families=len({o["type"] for o in p["objects"]}),modules=len(definitions[0]),
                tests=count,theorems=len(theorems),draft="없습니다",adoption="없습니다" if not any(flags) else "있습니다")


def parse(text):
    lines=text.splitlines()
    tags={}
    in_code=False
    for i,line in enumerate(lines):
        if line.startswith("\x60\x60\x60"):in_code=not in_code
        if "lean:" not in line:continue
        m=MARKER.fullmatch(line)
        require(m and not in_code and m[1] not in tags and i+1<len(lines),"Malformed or duplicate README marker")
        tags[m[1]]=i+1
    require(not in_code and set(tags)==set(FORMATS)|set(CROSS)|{"workflow"},"README coverage differs")
    start=tags.pop("workflow")
    require(lines[start]=="\x60\x60\x60powershell","Missing workflow")
    actions=[]
    for line in lines[start+1:]:
        if line=="\x60\x60\x60":break
        m=STEP.fullmatch(line)
        require(m,"Malformed README command "+line)
        tool,verb,args=m.groups()
        if tool.startswith("delivery"):
            require(verb in {"check","package"} and args==" Result.zip","Invalid package command")
            if verb=="check":verb="compare"
        else:
            require(verb in STAGES[:-2] and args==(" 검토한지문" if verb=="seal" else ""),"Invalid flow command")
        actions.append(verb)
    require(len(actions)==len(STAGES),"Missing workflow step")
    return {k:lines[i] for k,i in tags.items()},actions


def extend(root,p,version,theorems,raw,inputs,rules,steps,scope):
    data=safe(root,"README.md").read_bytes()
    require(digest(data)==inputs.get("README.md"),"Unbound README")
    text=data.decode("utf8")
    rows,actions=parse(text)
    for ref in re.findall(r"\]\(([^)\s]+)\)",text):
        if ref.startswith("https://"):continue
        require(safe(root,ref).is_file(),"Broken README link "+ref)
    observed=observations(root,p,version,theorems,raw)
    for k in rows:
        if k not in FORMATS:continue
        fmt=FORMATS[k]
        a,b=fmt.split("{v}")
        m=re.fullmatch(re.escape(a)+r"(.+?)"+re.escape(b),rows[k])
        require(m,"README sentence changed: "+k)
        value=m[1]
        if k=="node-view":
            require(re.fullmatch(r"[a-z0-9-]+",value),"Invalid README map contract")
        elif k in VERSIONS:
            require(re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,2}",value),"Invalid README version")
        elif type(observed[k]) in (int,tuple):
            require(re.fullmatch(r"[1-9]\d{0,5}",value),"Invalid README count")
            value=int(value)
        else:
            require(value in {"있습니다","없습니다"},"Invalid README decision")
        name="readme/"+k
        needs=["verified"]
        rules[name]=(observed[k],needs)
        steps.append((name,name,value,needs))
    for k in CROSS:
        expected=scope[k][1]
        value=scope[k][0] if rows[k]==expected else "disagrees"
        steps.append(("readme/"+k,k,value,["verified"]))
    for i,stage in enumerate(STAGES):
        prior=["verified"] if i==0 else ["cli/"+STAGES[i-1]]
        rules["cli/"+stage]=("called",prior)
        actual="cli/"+actions[i]
        steps.append((actual,actual,"called",["verified"] if i==0 else ["cli/"+actions[i-1]]))
    wiki=root/"Wiki" if (root/"Wiki").is_dir() else root.parent/"Wiki"
    replay=json.loads(safe(wiki,"observations.json").read_bytes())
    sequence=[["first","최초 검사 후"],["stale","코드 변경 직후"],["pending","수정 후 새 검토 전"],["last","새 검토와 검사 후"]]
    for key,shown in sequence:
        prefix="| "+shown+" | `"
        found=[x for x in text.splitlines() if x.startswith(prefix)]
        require(len(found)==1 and found[0].endswith("` |"),"Missing or duplicate example")
        label="trace/"+key
        rules[label]=(replay[key]["delivery"],["verified"])
        steps.append((label,label,found[0][len(prefix):-3],["verified"]))
    require(text.count("\npy -3.12 -B journey/compare.py\n")==1 and
            all(safe(root,name).is_file() for name in ("journey/compare.py","assets/cover.png",
                "assets/change.gif","assets/change.png","assets/harness.png")),
            "Missing first-run route")
    return {"sha256":digest(data),"sentences":rows,"workflow":actions}
