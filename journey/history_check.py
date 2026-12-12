"""Verify the read-only history view against real editor invocations and negative controls."""
from copy import deepcopy
from hashlib import sha256
import json
import subprocess
import sys

from history_view import EXCEPTIONS, NAMES, ROOT, load, need, unique, validate
from trial_edit import CASES, CHANGED, CHECK, EDITOR


def execute(source, text, history):
    # Only execute the bundled application. The observation document is data.
    p = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", "-c", source],
                       input=json.dumps(dict(text=text, history=history)), capture_output=True,
                       encoding="utf8", check=True, timeout=15)
    return json.loads(p.stdout)


def exercise(doc):
    need((doc["paths"], doc["blocked"], doc["left"], doc["right"]) ==
         (2, 3, "초안", "교정"), "기대 경로와 관측값이 다릅니다.")
    for key in ("old", "new"):
        trial = doc["report"][key]
        need(trial["tests"] == sha256(CHECK.encode()).hexdigest(), "검사기 불일치")
        need(trial["recovery"]["original"] == trial["recovery"]["restored"]
             and trial["recovery"]["missing"] == trial["changed"]["diagnose"] ==
             trial["changed"]["ready"] == "blocked", "변경 또는 손실의 차단 근거 누락")
        for stage, source in (("before", EDITOR), ("after", CHANGED)):
            result = trial[stage]
            need(result["source"] == sha256(source.encode()).hexdigest()
                 and result["ready"] == "eligible_local" and result["human"] == "pending",
                 "다른 구현 또는 수락 범위입니다.")
    for source in (EDITOR, CHANGED):
        for case, (text, history, expected) in zip(doc["cases"], CASES, strict=True):
            actual = execute(source, text, history)
            need(case["before"] == text and case["inputs"] == history
                 and actual == expected == [case["after"], case["status"]], "재실행 불일치")
            if case["status"] in EXCEPTIONS:
                need(case["after"] == text and case["target"] is None, "허위 복원")
    # This deliberately false prefix is indistinguishable to undo itself. The view
    # must reject the substitution even if *both* saved reports are rewritten.
    fake_history = ["위조", "완료"]
    fake_result = execute(EDITOR, "완료", fake_history)
    need(fake_result == ["위조", "restored"], "거짓 입력 반례 재검토 필요")
    forged = deepcopy(doc)
    for key in ("old", "new"):
        forged["report"][key]["cases"][0].update(history=fake_history, result=fake_result)
    forged["cases"][0].update(inputs=fake_history, after="위조", target="위조")
    forged["left"] = "위조"
    reject(forged)
    for index, changes in (
        (0, {"inputs": ["완료", "초안"]}), (0, {"window": [1, 3]}),
        (0, {"window": [True, 2]}), (1, {"target": "초안"}),
        (2, {"inputs": [], "status": "empty"}), (3, {"inputs": None, "status": "unknown"}),
        (4, {"status": "restored", "target": "초안"}), (5, {"target": None}),
    ):
        variant = deepcopy(doc)
        variant["cases"][index].update(changes)
        reject(variant)
    missing = deepcopy(doc)
    missing["cases"].pop()
    reject(missing)
    try:
        json.loads('{"history": null, "history": []}', object_pairs_hook=unique)
    except ValueError:
        pass
    else:
        raise ValueError("중복 항목 수락")


def reject(variant):
    try:
        validate(variant)
    except ValueError:
        return
    raise ValueError("확인되지 않은 이력 수락")


def view(*args):
    return subprocess.run([sys.executable, "-B", "-X", "utf8",
                           str(ROOT/"journey/history_view.py"), *args], check=True,
                          capture_output=True, encoding="utf8", timeout=15).stdout


def main():
    doc = load()
    exercise(doc)
    overview = view()
    for item in ("초안 → 완료", "교정 → 완료", "조회·제안·격리 실험", "실제 과거를 보장하지",
                 *EXCEPTIONS.values()):
        need(item in overview, "필수 설명 누락")
    for code in NAMES:
        detail = view("--case", code)
        need("["+code+"]" in detail and doc["report_sha256"] in detail and
             all(doc["report"][key]["before"]["head"] in detail for key in ("old", "new")),
             "실행 근거 누락")
    print("HISTORY32_OK")


if __name__ == "__main__":
    main()
