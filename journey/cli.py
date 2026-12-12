"""Inspect a real 2.0 installation from a separate, read-only command surface."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "ops"))
from identity import inventory
from records import safe, read, exclusive, identity, key as valid_key

VERSION = "4.0"
PIN = "3319bf23c178534faf36b16f77a279d83237a1a11fc0c6c15d97f8e66e112121"
FLOW = "py -3.12 -B .ops/flow.py "
STAGES = ("installation", "bootstrap", "review", "verification")
REPAIR = {
    "installation": "보존한 설치와 지문을 대조하고 별도 경로에 재설치하세요.",
    "bootstrap": "원본과 접근 결정을 확인하고 초기 설정을 다시 실행하세요.",
    "review": "새 검토 ID로 초기 설정과 독립 검토를 반복하세요.",
    "verification": "입력이 같으면 head로 기록을 확인하고 생성 문서 손상은 repair로 복구하세요. 입력 변경은 새 검토가 필요합니다."
}


def require(value, reason):
    if not value:
        raise ValueError(reason)


def read_json(root, path):
    return json.loads(safe(root, path).read_bytes())


def installed(root):
    require(inventory(root)["sha256"] == PIN, "Unrecognized installation")


def call(root, *args):
    installed(root)
    p = subprocess.run([sys.executable, "-B", "-X", "utf8", ".ops/flow.py", *args],
                       cwd=root, capture_output=True, timeout=100, encoding="utf8")
    if args == ("ready",):
        try:
            data = json.loads(p.stdout)
        except json.JSONDecodeError as exc:
            detail = p.stderr.strip().splitlines()
            raise ValueError(detail[-1][:320] if detail else "No valid ready response") from exc
        require((p.returncode == 0) == (data["delivery"] == "eligible_local"), "Inconsistent ready result")
        return data
    require(p.returncode == 0, p.stderr[-330:])
    return json.loads(p.stdout)


FEATURE_FIELDS = ("inputs", "outputs", "effects", "conditions", "exceptions", "recovery", "unknown")


def readable(text):
    return isinstance(text, str) and text.strip() and all(c.isprintable() or c in "\r\n\t" for c in text)


def contract(plan, key):
    nodes = {n["id"]: n for n in plan["objects"]}
    require(key in nodes, "Unknown node " + key)
    n = nodes[key]
    edges = [r for r in plan["relations"] if key == r[0] or key == r[2]]
    checks = {test: plan["checks"][test] for test in n["tests"]}
    card = dict(id=key, name=n["title"], role=n["type"], intent=n["purpose"],
                inputs=list(dict.fromkeys([n["source"], *[c["file"] for c in checks.values()]])),
                outputs=["delivery", "reason", "snapshot", "evidence"], checks=checks,
                guarantee=n["criteria"], impact=edges, effects="조회만 수행합니다. 검토·실행·배포 기록은 변경하지 않습니다.",
                exceptions="대상 미등록, 지문 변경, 필수 검토 또는 근거 누락 시 인도를 차단합니다.",
                rules={"MUST": ["보존된 설치 지문 대조", "초기 설정과 독립 검토", "같은 버전의 검사와 증명"],
                       "MAY": [FLOW+"ready", FLOW+"check", FLOW+"proof", FLOW+"view "+key],
                       "MUST NOT": ["검토 우회", "사람 수락 자동 확정", "이전 판정 재사용"]},
                UNKNOWN=[n["limit"], "실제 사용자의 수락과 운영 권한"],
                evidence=sorted({v for c in checks.values() for v in c["evidence"]}),
                recovery=REPAIR)
    features = plan.get("features", {})
    require(isinstance(features, dict) and features.keys() <= nodes.keys(), "Unknown feature anchor")
    if "feature_index" in plan or "features" in plan:
        from flow import validate_features
        try:validate_features(plan)
        except (ValueError,KeyError,TypeError):
            card["feature_status"]="unverified"
            card["UNKNOWN"].append("기능 계약을 확인하지 못했습니다. 공통 조회 정보만 표시합니다.")
            return card
    if key in features:
        feature = features[key]
        require(isinstance(feature, dict) and set(feature) == set(FEATURE_FIELDS)
                and all(isinstance(values, list) and values and all(readable(v) for v in values)
                        for values in feature.values()), "Invalid feature contract")
        card["lookup"] = {name:card[name] for name in FEATURE_FIELDS if name in card}
        card["lookup"]["unknown"] = list(card["UNKNOWN"])
        card["feature"] = feature
        card.update(feature)
        card["UNKNOWN"].extend(feature["unknown"])
    else:
        card["feature_status"]="unverified"
        card["UNKNOWN"].append("미등록 기능 계약 · 조회 및 설계만 가능")
    return card


def blocked_inputs(root):
    """Read declarations and the current bytes, never import a project module or run a test."""
    from flow import load_plan, files
    from readiness import scope
    installed(root)
    access = scope(root)
    plan = load_plan(root,draft=True)
    paths = list(plan["inputs"]) + list(plan["policy_files"]) + ["Work/project.json", "Work/access.json"]
    if access == "owner_recorded":
        paths.append("Work/owner.json")
    for check in plan["checks"].values():
        paths.append(check["file"])
        paths.extend(check["evidence"])
    facts = files(root, list(dict.fromkeys(paths)))
    require(plan == read_json(root, "Work/project.json") and scope(root) == access, "Changing inputs")
    snapshot = identity(dict(installation=PIN, project=plan, files=facts))
    runs = read(root, "runs")
    history = None
    if runs:
        require(len(runs) >= 2 and runs[-2]["kind"] == "started" and runs[-1]["kind"] == "finished",
                "Unfinished or conflicting execution")
        start, end = runs[-2]["data"], runs[-1]["data"]
        require(start["target"] == end["target"] and start["attempt"] == end["attempt"],
                "Mismatched attempt")
        history = dict(execution=runs[-1]["hash"], snapshot=start["target"],
                       results={k:v["code"] for k,v in end["results"].items()},
                       reusable=False)
    return plan, dict(input_snapshot=snapshot, scope=access, history=history)


def read_only_card(root, key, ready):
    require(ready["installation"] == PIN and ready["bootstrap"] == "bootstrap_ready"
            and ready["delivery"] == "blocked", "No local inspection scope")
    plan, basis = blocked_inputs(root)
    card = contract(plan, key)
    require(blocked_inputs(root) == (plan, basis), "Input changed during inspection")
    return dict(**basis, project=plan["id"], node=card, read_only=True, knowledge="UNKNOWN",
                verified_for=None, execution=False, approved=False,
                notice="현재 계약과 등록 입력만 열람합니다. 과거 실행은 현재 판의 통과 근거가 아닙니다.")


def show(root, key):
    stage = "installation"
    try:
        installed(root)
        stage = "bootstrap"
        ready = call(root, "ready")
        if ready["delivery"] != "eligible_local":
            stage = next(s for s in STAGES if ready[s] == "blocked")
            refusal = dict(version=VERSION, delivery="blocked", stage=stage, human="pending",
                           reason=ready["reason"], recovery=REPAIR[stage],
                           check_cwd="--project로 지정한 프로젝트 루트", check=FLOW+"check")
            if stage in ("review", "verification"):
                try:
                    refusal.update(read_only_card(root, key, ready))
                except (OSError, KeyError, ValueError, TypeError, RuntimeError, IndexError, AttributeError):
                    refusal["inspection"] = "계약 또는 입력을 대조하지 못해 조회를 보류합니다."
            return refusal
        stage = "verification"
        plan = read_json(root, "Work/project.json")
        verified = call(root, "check")
        require(verified["snapshot"] == ready["snapshot"] and verified["status"] == "verified" and
                verified["joint"]["installation"] == PIN and all(verified["results"].get(k) == "verified"
                for k in plan["checks"]), "State changed during lookup")
        require(plan == read_json(root, "Work/project.json"), "Project changed during lookup")
        keys = [node["id"] for node in plan["objects"]]
        if key not in keys:
            return dict(version=VERSION, delivery="blocked", stage="lookup", human="pending",
                        project_delivery=ready["delivery"], reason="등록되지 않은 노드 ID입니다.",
                        recovery="ID를 확인하고 다시 조회하세요.", available=keys)
        card = contract(plan, key)
        return dict(version=VERSION, project=plan["id"], **ready, node=card, check_cwd="--project로 지정한 프로젝트 루트", check=FLOW+"check",
                    reason="설치, 초기 설정, 독립 검토와 현재 판의 제품 검사 및 위키 증명이 일치합니다.",
                    head=verified["joint"]["bootstrap"]["head"], results=verified["results"])
    except (OSError, KeyError, ValueError, RuntimeError, TypeError, IndexError, StopIteration,
            subprocess.SubprocessError) as err:
        return dict(version=VERSION, delivery="blocked", stage=stage, human="pending", reason=str(err),
                    recovery=REPAIR[stage], check_cwd="--project로 지정한 프로젝트 루트", check=FLOW+"check")


NEXT = {
    "valid": ("check", "현재 근거를 다시 확인할 수 있습니다. 복구가 필요하지 않습니다."),
    "damaged": ("repair", "직전 검사에 사용한 입력이 같습니다. 생성 문서만 복원합니다."),
    "interrupted": ("recover", "작업과 하위 프로세스 종료를 확인하고 중단을 기록한 뒤 다시 진단하세요."),
    "waiting": ("wait", "실행 중에는 기다리세요. 실행 원장을 바꾸지 않습니다."),
    "changed": ("review", "변경을 확인하고 새 검토 ID로 초기 설정과 검토를 반복하세요."),
    "invalid": ("inspect", "원본·지문과 접근 결정을 확인한 뒤 다시 진단하세요."),
    "lookup": ("select", "목록에서 노드를 선택하세요."),
    "retry": ("run", "현재 검토를 확인한 뒤 검사를 실행하세요.")
}


def route(status, head, locked):
    stage=status.get("stage")
    if locked:return "waiting"
    if stage=="lookup":return "lookup"
    if stage in ("installation","bootstrap"):return "invalid"
    if head.get("kind")=="started":return "interrupted"
    if stage=="review":return "changed"
    if status["delivery"]=="eligible_local":return "valid"
    msg=status["reason"]
    if msg in ("Verification failed","Verification stale","Verification unverified"):return "retry"
    if head.get("kind")=="finished" and (msg in ("Object projection differs","Projection receipt differs")
          or ("No such file or directory" in msg and ("objects.html" in msg or "projection.json" in msg))):
        return "damaged"
    return "invalid"


def transition(status, head, locked):
    state=route(status,head,locked)
    action,note=NEXT[state]
    cmd=None
    if action in ("recover","repair"):
        cmd=FLOW+action+" "+head["hash"]
    elif action in ("check","run"):
        cmd=FLOW+action
    return dict(state=state,action=action,command=cmd,note=note,
                denied=[k for k in ("repair","recover") if k!=action],
                changes=False,requires_recheck=True)


def confirmed_projection_loss(root):
    """Recompute the original target and proof without trusting a damaged projection."""
    installed(root)
    script="""import sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/".ops"))
import flow
root=Path.cwd()
p,rule=flow.configured(root)
t=flow.target(root,p,rule)
state=flow.materialize(root,p,rule,t,flow.read(root,"runs"))
if state["status"]!="verified":sys.exit(2)
html=flow.views.render(p,state)
receipt=flow.canonical(flow.binding(p,state,html))
def different(name,raw):
    path=flow.safe(root,name)
    return not path.exists() or path.read_bytes()!=raw
if different("Wiki/objects.html",html) or different("Work/projection.json",receipt):
    print("DERIVED_ONLY")
"""
    probe=subprocess.run([sys.executable,"-I","-B","-c",script],cwd=root,timeout=90,capture_output=True)
    return probe.returncode==0 and probe.stdout.strip()==b"DERIVED_ONLY"


def diagnose(root,key):
    def latest():
        events=read(root,"runs")
        return {k:events[-1][k] for k in ("kind","seq","hash","time")} if events else {}
    try:
        installed(root)
        before=latest()
        result=show(root,key)
        after=latest()
        require(before==after,"Run changed during diagnosis")
        locked=False
        lock=safe(root,"Work/execution.lck")
        if lock.is_file() and lock.stat().st_size:
            try:
                with exclusive(root,"execution"):
                    require(latest()==after,"Head changed during diagnosis")
            except FileExistsError:
                locked=True
        elif after.get("kind")=="started":
            result.update(delivery="blocked",stage="verification",reason="실행 잠금이 없거나 비어 있어 실행 여부가 미확인입니다.")
            result.update(run_head=after,next=dict(state="unknown",action="inspect",command=None,
                note="작업과 하위 프로세스 종료를 확인한 뒤에만 현재 실행 지문으로 중단을 기록하고 재진단하세요.",
                denied=["repair","recover"],changes=False,requires_recheck=True))
            result["recovery"]=result["next"]["note"]
            return result
        if locked:
            result.update(delivery="blocked",stage="verification",reason="Operation in progress")
        decision=result
        if not locked and after.get("kind")=="finished" and result.get("stage")=="verification":
            if confirmed_projection_loss(root):
                decision=dict(result,reason="Projection receipt differs")
            elif route(result,after,False)=="damaged":
                decision=dict(result,reason="Cannot confirm a matching verified run")
        require(latest()==after,"Head changed while preparing recovery")
        result.update(run_head=after,next=transition(decision,after,locked),head_source="bootstrap")
        if result["next"]["state"] in ("waiting","interrupted","retry","invalid"):
            result["recovery"]=result["next"]["note"]
        return result
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,IndexError) as e:
        return dict(version=VERSION,delivery="blocked",stage="diagnosis",reason=str(e),human="pending",
                    next=transition(dict(stage="installation",delivery="blocked"),{},False))


def influence(plan, key):
    """Use only explicit edge directions to narrow checks. Always verify all at release."""
    nodes={n["id"]:n for n in plan["objects"]}
    require(key in nodes,"Unknown impact source")
    checks=set(plan["checks"])
    undirected={k:set() for k in nodes}
    downstream={k:set() for k in nodes}
    reasons=set()
    if len(nodes)!=len(plan["objects"]):reasons.add("duplicate object")
    if {k for k,n in nodes.items() if n.get("type")=="Test"}!=checks:
        reasons.add("test object mismatch")
    links=plan.get("relations")
    if not isinstance(links,list):
        links=[]
        reasons.add("missing relationships")
    for edge in links:
        if not isinstance(edge,(tuple,list)) or len(edge)!=4 or not all(isinstance(x,str) for x in edge):
            reasons.add("missing edge data")
            continue
        left,label,right,kind=edge
        if left==right:
            reasons.add("loop")
            continue
        if left not in nodes or right not in nodes:
            reasons.add("unknown endpoint")
            continue
        undirected[left].add(right)
        undirected[right].add(left)
        if label in ("depends_on","requires"):left,right=right,left
        elif label not in ("affects","feeds"):reasons.add("unspecified impact direction")
        if kind!="confirmed_by_runtime":reasons.add("unconfirmed dependency")
        downstream[left].add(right)
    def reach(graph):
        seen={key}
        fringe=[key]
        while fringe:
            for child in graph[fringe.pop()]-seen:
                seen.add(child)
                fringe.append(child)
        return seen
    all_related=reach(undirected)
    if set(nodes)!=all_related:reasons.add("disconnected")
    known=set()
    for item in nodes.values():
        tests=item.get("tests")
        linked=set(tests) if isinstance(tests,list) and all(isinstance(t,str) for t in tests) else set()
        if not linked or linked-checks:reasons.add("incomplete test mapping")
        # A declared check is a dependency even without a duplicate visual edge.
        # Do not infer that every source sharing this check affects every other.
        downstream[item["id"]].update((linked & set(nodes))-{item["id"]})
        known.update(linked)
    if checks-known:reasons.add("unmapped test")
    affected=reach(downstream)
    selected=set() if reasons else {t for n in affected for t in nodes[n]["tests"]}
    if not selected:reasons.add("empty selection")
    if reasons:selected=checks
    return dict(direct=sorted(undirected[key]), indirect=sorted(all_related-undirected[key]-{key}),
                paths=links,affected=sorted(set(nodes) if reasons else affected),
                checks={k:plan["checks"][k]["file"] for k in sorted(selected)},
                fallback=sorted(reasons),full=sorted(checks),release="full_required",
                scope="preview_only",verified_by_preview=False)


def confirmed_run(root,model,plan):
    if model["delivery"] == "blocked":
        current, basis = blocked_inputs(root)
        require(model.get("read_only") is True and current == plan and
                all(model[k] == value for k,value in basis.items()) and
                model["run_head"] == call(root, "head"), "Blocked inspection inputs changed")
        return
    verified=call(root,"check")
    require(verified["snapshot"]==model["snapshot"] and plan==read_json(root,"Work/project.json")
            and model["run_head"]==call(root,"head"), "Execution or input changed during lookup")


def impact(root,key):
    result=diagnose(root,key)
    if result["delivery"]=="eligible_local" or (result.get("read_only") is True
            and result["next"]["state"] not in ("waiting","interrupted","unknown")):
        try:
            plan=read_json(root,"Work/project.json")
            view=guarded_influence(plan,key)
            confirmed_run(root,result,plan)
            result["impact"]=view
        except (OSError,KeyError,ValueError,TypeError,RuntimeError,subprocess.SubprocessError) as exc:
            return dict(version=VERSION,delivery="blocked",stage="impact",reason=str(exc),human="pending")
    return result


def related_tests(plan,keys):
    return sorted({t for k in keys for t in influence(plan,k)["checks"]})


def test_scope(plan,keys):
    views=[guarded_influence(plan,key) for key in keys]
    return dict(estimated=related_tests(plan,keys),
                preview=sorted({k for v in views for k in v["checks"]}),
                required=sorted(plan["checks"]),
                unresolved=sorted({r for v in views for r in v["fallback"]}),
                policy="Graph estimates are advisory. Release requires all checks.",
                automatic_discovery=False)


def proposal(plan, sources, text, *, context=None, condition=None, expect=None, unknown=None, name=None):
    """Compose a proposal without project write authority or new executable commands."""
    require(readable(text), "A readable request is required")
    extra = dict(condition=condition, expect=expect, unknown=unknown)
    require(all(value is None or readable(value) for value in extra.values()), "Unreadable proposal detail")
    anchors=list(dict.fromkeys(sources))
    require(anchors,"Select an existing anchor")
    if name is not None:
        require(valid_key(name) not in {n["id"] for n in plan["objects"]}, "Name already registered")
    scope=test_scope(plan,anchors)
    cards=[contract(plan,k) for k in dict.fromkeys(anchors+scope["required"])]
    material=[plan,anchors,text,context]
    if name is not None:
        material.append(name)
    if any(value is not None for value in extra.values()):
        material.append(extra)
    material=json.dumps(material,ensure_ascii=False,sort_keys=True).encode()
    identifier="DRAFT-"+hashlib.sha256(material).hexdigest()[:16].upper()
    require(identifier not in {n["id"] for n in plan["objects"]},"Draft identifier collision")
    union=lambda field:sorted({item for c in cards for item in c[field]})
    return dict(id=identifier,basis=context,coverage=scope,request=text,name=name or text,**extra,
                anchors=anchors,knowledge="UNKNOWN",execution=False,
                rules={"MUST":["새 관측과 수락 기준 등록","권한을 유지하고 새 검토 받기"],
                       "MAY":["독립 사본에서 실험","반례 기록"],"MUST NOT":["현재 판정 승계","인증·검토 생략"]},
                unresolved=union("UNKNOWN")+["새 기능의 수락 조건, 부작용과 반례"]+([unknown] if unknown else []),
                inherited_evidence=union("evidence"),references=[c["id"] for c in cards],
                evidence=[],approved=False,
                inputs=union("inputs"),outputs=[],delivery="unverified",
                amendment=["격리 사본에서 새 노드, 관계와 검사를 등록합니다.",
                           "위키에 조건과 미확인 영역을 적고 outline과 draft를 실행합니다.",
                           "권한 범위를 확인하고 초기 설정, 독립 검토와 새 실행을 거칩니다."])


def explore(root,key,request=None,include=(),*,condition=None,expect=None,unknown=None):
    try:
        name = None
        if request is not None and include:
            installed(root)
            from readiness import scope as access_scope
            access_scope(root)
            spec = read_json(root, "Work/project.json")
            if key not in {n["id"] for n in spec["objects"]}:
                name = valid_key(key)
                key = include[0]
        result=impact(root,key)
        if "impact" not in result:return result
        plan=read_json(root,"Work/project.json")
        if request is not None and include:
            require(plan == spec,"Project changed while selecting proposal anchors")
        view=result["impact"]
        keys=list(dict.fromkeys([key,*include]))
        parts=[contract(plan,i) for i in keys]
        scope=test_scope(plan,keys)
        tests=scope["required"]
        cards=[contract(plan,k) for k in tests]
        result["exploration"]=dict(parts=parts,tests=cards,coverage=scope,
             unknown=sorted({u for c in parts+cards for u in c["UNKNOWN"]}),
             verified_for=result.get("snapshot"),unproven_links=view["fallback"],
             scope="read_only",changes=False)
        if request is not None:
            if result["delivery"]=="eligible_local":
                context=dict(snapshot=result["snapshot"],execution=result["run_head"]["hash"],installation=PIN)
            else:
                context=dict(snapshot=result["input_snapshot"],execution=None,installation=PIN,
                             kind="unverified_inputs")
            result["draft"]=proposal(plan,keys,request,context=context,name=name,
                                     condition=condition,expect=expect,unknown=unknown)
        confirmed_run(root,result,plan)
        return result
    except (OSError,KeyError,TypeError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
        return dict(version=VERSION,delivery="blocked",stage="explore",reason=str(exc),human="pending")


PREVIOUS="5c09add4403df4c347e20494073c0b49c0ed99763c9f3343d2a5a61a69900e89"


def brief(root,key,guide=False):
    """Keep the entire execution ID and the boundary of the claim visible."""
    result=diagnose(root,key)
    if result["delivery"]!="eligible_local":
        return 1,"인도 보류 · "+result["reason"]+"\n"+result["next"]["note"]
    raw=(HERE/"evidence/2.5/verified.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest()==PREVIOUS,"Previous evidence differs")
    r=json.loads(raw)
    require(r["version"]=="2.5" and r["previous"]=="2.4","Wrong comparison")
    rows=[
        f'{key} · 로컬 인도 {result["delivery"]} · 사람 수락 {result["human"]}',
        "제품 실행 "+result["run_head"]["hash"],
        f'2.5 위키 검사 과제 · 사용자 조작 {r["old"]}회 → {r["new"]}회 · 체감 미측정',
        "상세 근거는 diagnose와 journey/evidence/2.5/verified.json에서 확인합니다."]
    if guide:
        next_action=result["next"]
        require(next_action["state"]=="valid" and next_action["action"]=="check" and
                next_action["command"]==FLOW+"check" and next_action["changes"] is False,"Unsafe next action")
        rows.insert(3,"다음 명령 · 프로젝트 루트에서 현재 근거 대조 · 실행은 선택 사항")
        rows.insert(4,next_action["command"])
    return 0,"\n".join(rows)


def guarded_influence(plan,key,reads=None):
    """A graph can suggest a subset. Without corroboration it cannot narrow a run."""
    view=influence(plan,key)
    tests=set(plan["checks"])
    proposed=set(view["checks"])
    reason=None
    if reads is None and proposed!=tests:
        reason="no observed coverage"
    elif reads is not None:
        nodes={n["id"] for n in plan["objects"]}
        if (not isinstance(reads,dict) or set(reads)!=tests or any(not isinstance(row,(set,list)) or not row or
                any(not isinstance(x,str) or x not in nodes for x in row) for row in reads.values())):
            reason="incomplete observations"
        else:
            for check,inputs in reads.items():
                for source in inputs:
                    other=influence(plan,source)
                    if other["fallback"] or check not in other["checks"]:
                        reason="unexplained observed input"
    if not reason and proposed!=tests:
        # A map of reads alone cannot prove that an unrecorded read did not occur.
        reason="observed coverage not proven exhaustive"
    if reason:
        view.update(estimated=sorted(proposed),fallback=sorted({reason,*view["fallback"]}),
                    checks={k:plan["checks"][k]["file"] for k in sorted(tests)},
                    affected=sorted(n["id"] for n in plan["objects"]))
    return view


def summary(root,key):
    result=impact(root,key)
    if result["delivery"]!="eligible_local":
        advice=result.get("next",{}).get("note",result.get("recovery","현재 근거를 확인하세요."))
        return 1,"인도 보류 · "+result["reason"]+"\n"+advice
    view=result["impact"]
    plan=read_json(root,"Work/project.json")
    limits=[(k,contract(plan,k)["UNKNOWN"][0]) for k in view["full"]]
    confirmed_run(root,result,plan)
    node=result["node"]
    require(result["next"]["action"]=="check" and result["next"]["command"]==FLOW+"check",
            "Current verification not available")
    rows=[
        f'{key} · {node["name"]} · 인도 {result["delivery"]} · 사람 수락 {result["human"]} · {result["scope"]}',
        "판 지문 "+result["snapshot"],"제품 실행 "+result["run_head"]["hash"],
        "다음 명령 "+result["next"]["command"],"보장 "+node["guarantee"],"예외 "+node["UNKNOWN"][0],
        "추정 검사 "+", ".join(view.get("estimated",view["checks"])),
        "인도 필수 "+", ".join(view["full"])+" · 선별만으로 인도 불가",
        "불확실성 "+(", ".join(view["fallback"]) or "그래프 밖의 의존성은 미확인"),
        *[f"{name} 예외 {limit}" for name,limit in limits],
    ]
    return 0,"\n".join(rows)


def wire_card(value):
    # Keep the legacy Python API used by desk. In JSON each new card already
    # exposes both sets as lookup.unknown and unknown. Avoid colliding names
    # for consumers that cannot distinguish "UNKNOWN" from "unknown".
    if isinstance(value, list):
        return [wire_card(item) for item in value]
    if isinstance(value, dict):
        extended = "feature" in value and "lookup" in value and "unknown" in value
        return {k:wire_card(v) for k,v in value.items() if not (extended and k == "UNKNOWN")}
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["show","diagnose","impact","explore","desk","brief","guide","summary","now"])
    parser.add_argument("--no-open",action="store_true",help="Print the local wiki address without opening a browser")
    parser.add_argument("node")
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--propose")
    parser.add_argument("--condition")
    parser.add_argument("--expect")
    parser.add_argument("--unknown")
    parser.add_argument("--include",action="append",default=[])
    parser.add_argument("--details", action="store_true", help="now에서 바뀐 파일별 전체 지문을 표시합니다.")
    args = parser.parse_args(argv)
    # Resolve lexical parent components before passing the path to child commands.
    # Never normalize a parent crossing an alias into a different project.
    import os
    lexical=Path(os.path.abspath(args.project))
    if lexical.resolve()!=args.project.resolve():parser.error("Ambiguous project location")
    args.project=lexical
    if args.details and args.action!="now":parser.error("--details requires now")
    if args.no_open and args.action!="desk":parser.error("--no-open requires desk")
    details = dict(condition=args.condition, expect=args.expect, unknown=args.unknown)
    if any(value is not None for value in details.values()):
        if args.action != "explore" or args.propose is None:
            parser.error("Use explore --propose to describe an unregistered requirement")
    if args.action=="desk":
        if args.propose is not None or args.include:parser.error("Use explore for proposals")
        from desk import serve
        return serve(args.project.absolute(),args.node,not args.no_open)
    if args.action=="explore":
        result=explore(args.project.absolute(),args.node,args.propose,args.include,**details)
    elif args.propose is not None or args.include:
        parser.error("Proposals and composition require explore")
    elif args.action=="now":
        from now import describe
        try:status,answer=describe(args.project.absolute(),args.node,args.details)
        except (OSError,ValueError,KeyError,TypeError,RuntimeError,subprocess.SubprocessError):
            status,answer=1,"인도 보류 · 현재 판의 상태를 확인하지 못했습니다. diagnose로 다시 확인하세요."
        print(answer)
        return status
    elif args.action=="summary":
        try:status,answer=summary(args.project.absolute(),args.node)
        except (OSError,ValueError,KeyError,TypeError,RuntimeError,subprocess.SubprocessError):
            status,answer=1,"미확인 · 현재 판과 제품 실행을 다시 확인하세요."
        print(answer)
        return status
    elif args.action in ("brief","guide"):
        try:status,answer=brief(args.project.absolute(),args.node,args.action=="guide")
        except (OSError,ValueError,KeyError,TypeError):status,answer=1,"미확인 · 진단과 비교 근거를 확인하세요."
        print(answer)
        return status
    else:result = {"show":show,"diagnose":diagnose,"impact":impact}[args.action](args.project.absolute(), args.node)
    print(json.dumps(wire_card(result), ensure_ascii=False, indent=2))
    return int(result["delivery"] != "eligible_local")


if __name__ == "__main__":
    sys.exit(main())
