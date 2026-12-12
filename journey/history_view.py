"""Read the isolated text editor observations without modifying a project."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
WIKI = ROOT/"Wiki" if (ROOT/"Wiki").is_dir() else ROOT.parent/"Wiki"
REPORT_SHA = "1dc5605071fd3a929d3cb730519024d8cec9792481369bd2cd79efb6fcc30662"
NAMES = ("draft", "revision", "unknown", "empty", "mismatch", "first")
EXCEPTIONS = {
    "unknown": "모름 · 기록했는지 확인할 수 없습니다.",
    "empty": "없음 · 이 구간에 기록된 수정이 없습니다.",
    "mismatch": "불일치 · 마지막 기록이 현재 문장과 다릅니다.",
}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def project(report):
    """Pin the original report before deriving any statement from a supplied history."""
    raw = (json.dumps(report, indent=2, ensure_ascii=False) + "\n").encode("utf8")
    need(sha256(raw).hexdigest() == REPORT_SHA, "두 판의 관측 기록이 바뀌었습니다.")
    need(report["old"]["cases"] == report["new"]["cases"], "두 판의 결과가 다릅니다.")
    cases = []
    for name, item in zip(NAMES, report["new"]["cases"], strict=True):
        history = item["history"]
        text, status = item["result"]
        window = None if history is None else ([1, len(history)] if history else [])
        cases.append(dict(id=name, window=window, inputs=history, before=item["text"],
                          command="undo", after=text, status=status,
                          target=text if status == "restored" else None))
    routes = [c for c in cases if c["before"] == "완료" and c["status"] == "restored"]
    return dict(paths=len(routes), blocked=sum(c["target"] is None for c in cases),
                left=routes[0]["target"], right=routes[1]["target"], cases=cases,
                report_sha256=REPORT_SHA, report=report)


def validate(doc):
    expected = project(doc["report"])
    # Equivalence in Python would admit True in place of 1 and 2.0 for 2.
    need(json.dumps(doc, sort_keys=True) == json.dumps(expected, sort_keys=True),
         "입력 순서, 관측 구간 또는 복원 결과가 원본과 다릅니다.")
    return expected


def unique(items):
    obj = dict(items)
    need(len(items) == len(obj), "중복된 근거 항목입니다.")
    return obj


def load():
    return validate(json.loads((WIKI/"history.json").read_bytes(), object_pairs_hook=unique))


def describe(item):
    if item["window"] is None:
        period = "구간 미확인"
    elif not item["window"]:
        period = "빈 구간"
    else:
        start, end = item["window"]
        period = f"사건 {start}~{end}"
    sequence = " → ".join(item["inputs"] or [])
    heading = f"[{item['id']}] {period}" + ("　" + sequence if sequence else "")
    if item["status"] == "restored":
        destination = item["target"] or "빈 문서"
        return f"{heading}　|　되돌리기 후 {destination}"
    return f"{heading}　|　{item['before']} 유지 · {EXCEPTIONS[item['status']]}"


def main():
    parser = argparse.ArgumentParser(description="두 편집기 시험에서 확인한 한 단계 되돌리기")
    parser.add_argument("--case", choices=NAMES, help="해당 입력과 실행 근거만 펼칩니다.")
    args = parser.parse_args()
    try:
        doc = load()
    except (OSError, KeyError, TypeError, ValueError, IndexError) as exc:
        print("미확인 · 복원과 인도 판단을 보류합니다. 기록을 다시 확인하세요.", file=sys.stderr)
        print(str(exc), file=sys.stderr)
        return 1
    print("같은 ‘완료’도 직전 문장에 따라 ‘초안’ 또는 ‘교정’으로 돌아갔습니다.")
    print("각 행은 별도 시험입니다. 사건 번호는 입력한 수정 순서이고, 되돌리기는 한 번 실행했습니다.")
    for case in doc["cases"]:
        if not args.case or args.case == case["id"]:
            print(describe(case))
    print("빈 기록·미관측·끝 문장 불일치에서는 복원하지 않습니다. 조회·제안·격리 실험은 계속할 수 있습니다.")
    print("편집기 자체는 앞부분만 조작한 입력을 걸러 내지 못합니다. 이 화면은 보관한 표본만 대조합니다.")
    print("시험에 넣은 순서와 결과만 확인했습니다. 임의의 이력은 끝이 같아도 실제 과거를 보장하지 않습니다.")
    if args.case:
        for key, title in (("old", "기준판"), ("new", "후보판")):
            row = doc["report"][key]["before"]
            print(title, "실행", row["head"])
        print("원본 기록", REPORT_SHA)
    else:
        print("근거 보기　py -3.12 -B journey/history_view.py --case draft")
    return 0


if __name__ == "__main__":
    sys.exit(main())
