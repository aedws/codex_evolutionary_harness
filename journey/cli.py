"""Inspect a real 2.0 installation from a separate, read-only command surface."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "ops"))
from identity import inventory
from records import safe

VERSION = "2.1"
PIN = "79de4f7e381c435ff0bf9288bd2bdf39424a977376f9bcf15eea4a578fe798d4"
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


def contract(plan, key):
    nodes = {n["id"]: n for n in plan["objects"]}
    require(key in nodes, "Unknown node " + key)
    n = nodes[key]
    edges = [r for r in plan["relations"] if key == r[0] or key == r[2]]
    checks = {test: plan["checks"][test] for test in n["tests"]}
    return dict(id=key, name=n["title"], role=n["type"], intent=n["purpose"],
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


def show(root, key):
    stage = "installation"
    try:
        installed(root)
        stage = "bootstrap"
        ready = call(root, "ready")
        if ready["delivery"] != "eligible_local":
            stage = next(s for s in STAGES if ready[s] == "blocked")
            raise ValueError(ready["reason"])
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["show"])
    parser.add_argument("node")
    parser.add_argument("--project", type=Path, required=True)
    args = parser.parse_args()
    result = show(args.project.absolute(), args.node)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(result["delivery"] != "eligible_local")


if __name__ == "__main__":
    sys.exit(main())
