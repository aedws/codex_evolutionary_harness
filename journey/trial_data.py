"""Compare the same CSV export in two fresh, isolated CLI installations.

py -3.12 -B journey/trial_data.py --baseline ../previous --out ../new-trials

The review events here are synthetic test fixtures only. They stay within
the newly created exercises. They cannot stand in for a person's response.
"""
import argparse
import hashlib
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "Build/export.py"
CODE = '''import csv
import json
import sys

rows = list(csv.DictReader(sys.stdin, strict=True))
if any(None in row or None in row.values() for row in rows):
    sys.exit("INVALID_WIDTH")
print(json.dumps(rows, ensure_ascii=False))
'''
EDIT = CODE.replace("list(csv.DictReader(sys.stdin, strict=True))",
                    "[*csv.DictReader(sys.stdin, strict=True)]")
CASES = [
    {"csv": "name,city\nLee,Seoul\n", "json": [{"name":"Lee","city":"Seoul"}]},
    {"csv": 'name,city\n"이,하나",부산\n', "json": [{"name":"이,하나","city":"부산"}]},
    {"csv": "name,city\n", "json": []},
    {"csv": "name,city\nLee,\n", "json": [{"name":"Lee","city":""}]},
    {"csv": "name,city\nLee\n", "error": "INVALID_WIDTH"},
    {"csv": "name,city\nLee,Seoul,extra\n", "error": "INVALID_WIDTH"},
]
CHECKER = '''from pathlib import Path
import json
import subprocess
import sys

cases = json.loads(Path("Wiki/results.json").read_bytes())["cases"]
if len(cases) != 6:
    sys.exit("Missing example")
for case in cases:
    p = subprocess.run([sys.executable, "-B", "-X", "utf8", "Build/export.py"],
                       input=case["csv"], capture_output=True, encoding="utf8", timeout=5)
    if "error" in case:
        valid = p.returncode == 1 and not p.stdout and p.stderr.strip() == case["error"]
    else:
        valid = p.returncode == 0 and not p.stderr and json.loads(p.stdout) == case["json"]
    if not valid:
        sys.exit("Unexpected conversion")
print("EXPORT_OK")
'''


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def write(file, content):
    if not isinstance(content, str):
        content = json.dumps(content, ensure_ascii=False, indent=2) + "\n"
    file.write_bytes(content.encode())


def publish(out, report):
    # An OS error embeds the absolute path, sometimes escaped via repr().
    for key in ("old", "new"):
        missing = str(out / key / "Wiki/objects.html")
        for phase in report[key]["phases"]:
            for item in (phase["ready"], phase["diagnose"]):
                if "reason" in item:
                    for source in (repr(missing), missing):
                        item["reason"] = item["reason"].replace(source, "Wiki/objects.html")
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    for prefix in (out, Path.home()):
        for value in (str(prefix), prefix.as_posix(), repr(str(prefix))[1:-1]):
            need(json.dumps(value, ensure_ascii=False)[1:-1] not in text, "Local path in report")
    write(out / "report.json", text)


def exercise(tool, root, observe=None):
    log = []

    def run(*args, cwd=root, failure=False):
        p = subprocess.run([sys.executable, "-B", "-X", "utf8", *args], cwd=cwd,
                           capture_output=True, encoding="utf8", timeout=150)
        need((p.returncode != 0) == failure, (args[0:2], p.stderr[-260:], p.stdout[-140:]))
        return p.stdout

    def flow(*args, failure=False):
        return json.loads(run(".ops/flow.py", *args, failure=failure))

    def review(job):
        def action(*args):
            return json.loads(run(".ops/agent.py", *args))
        # Exercise the installed protocol without claiming an independent human review.
        worker = ["--worker", "fixture-reader"]
        note = ["--notes", "Synthetic test only"]
        assigned = action("assign", job, *worker, "--role", "test", "--mode", "query",
                          "--request", "Test fixture", "--criteria", "Test record")
        received = action("receive", job, *worker, "--revision", assigned["revision"])
        returned = action("return", job, *worker, "--revision", received["hash"], *note,
                          "--files", "Work/review.json", "Wiki/index.html")
        return action("review", job, "--revision", returned["hash"], *note)["hash"]

    def record(phase, expected):
        failed = expected != "valid"
        status = flow("ready", failure=failed)
        args = ["journey/cli.py", "diagnose", "MOD", "--project", str(root)]
        result = json.loads(run(*args, cwd=tool, failure=failed))
        need(status["delivery"] == result["delivery"] == ("blocked" if failed else "eligible_local")
             and result["next"]["state"] == expected and status["human"] == "pending",
             (phase, result["next"], status.get("reason")))
        test = run("Tools/check.py").strip()
        need(test == "EXPORT_OK", "Product verification failed")
        log.append(dict(phase=phase, source=digest(root / SOURCE), checker=digest(root / "Tools/check.py"),
                        cases=digest(root / "Wiki/results.json"), test=test, ready=status, diagnose=result))

        if observe is not None:
            observe(phase, log[-1])

    def verify(job):
        flow("outline")
        need(flow("draft")["mode"] == "draft", "Unexpected draft")
        flow("bootstrap", "exercise")
        reviewer = review(job)
        plan = flow("plan")["digest"]
        flow("seal", plan)
        version = flow("run")["snapshot"]
        state = flow("check")
        proof = flow("proof")
        need(state["status"] == "verified" and version == state["snapshot"] == proof["snapshot"],
             "Snapshot changed during verification")
        return dict(review=reviewer, plan=plan, snapshot=version, proof=proof["sha256"], head=flow("head")["hash"])

    run("scripts/seed.py", "init", "--target", str(root), cwd=tool)
    run(".delivery/delivery.py", "prepare")
    for name in ["Build", "Tools"]:
        (root / name).mkdir()
    write(root / SOURCE, CODE)
    write(root / "Tools/check.py", CHECKER)
    write(root / "Wiki/results.json", {"cases": CASES})
    page = root / "Wiki/index.html"
    text = page.read_text("utf8").replace("REPLACE_BEFORE_DELIVERY",
        "CSV 표의 열 이름을 유지하면서 각 행을 JSON으로 내보냅니다. 열 개수가 맞지 않는 행은 거부합니다.")
    write(page, text.replace("</article>", '<p data-claim="cases">내보내기 검사 입력은 6종입니다.</p></article>'))
    run(".ops/start.py", "EXPORT", "표 내보내기", "CSV를 JSON으로 변환합니다.",
        "Tools/check.py", "EXPORT_OK", "Wiki/results.json")
    file = root / "Work/project.json"
    plan = json.loads(file.read_bytes())
    module = next(x for x in plan["objects"] if x["id"] == "MOD")
    module.update(source=SOURCE, criteria="등록한 표의 열 이름과 값을 유지하고 열 개수 오류를 거부합니다.",
                  limit="중복 열 이름과 다른 문자 인코딩은 확인하지 않았습니다.")
    plan["logic"]["sources"].append(dict(id="cases", test="TEST", file="Wiki/results.json",
                                         path=["cases", "$length"], label="내보내기 검사 입력은 {value}종입니다."))
    plan["logic"]["steps"].append(dict(id="cases", subject="cases", value=6, inline=True, after=["test/TEST"]))
    write(file, plan)
    initial = verify("READ-1")
    record("initial", "valid")
    write(root / SOURCE, EDIT)
    record("changed", "changed")
    need(log[-1]["ready"]["review"] == "blocked" and "Review snapshot stale" in log[-1]["ready"]["reason"],
         "Old review not blocked")
    plan["required_jobs"] = ["READ-2"]
    write(file, plan)
    final = verify("READ-2")
    record("reviewed", "valid")
    need(all(initial[k] != final[k] for k in ("review", "snapshot", "proof", "head")), "Reused evidence")
    need(log[0]["source"] != log[1]["source"] == log[2]["source"], "Source mismatch")
    original = root / "Wiki/objects.html"
    saved = root / ".local/saved-map.html"
    need(not saved.exists(), "Unexpected backup")
    receipt = root / "Work/runs.jsonl"
    prior = digest(receipt)
    original.rename(saved)
    try:
        record("missing_map", "damaged")
        run(".ops/flow.py", "repair", "0" * 64, failure=True)
        need(not original.exists(), "Unrelated repair succeeded")
        flow("repair", final["head"])
        need(digest(original) == digest(saved) and digest(receipt) == prior, "Inexact recovery")
    finally:
        if not original.exists():
            saved.rename(original)
    record("restored", "valid")
    need(log[-1]["ready"]["snapshot"] == final["snapshot"], "Snapshot changed on repair")
    return dict(installation=flow("inventory")["sha256"], initial=initial, final=final,
                recovery=dict(map=digest(original), runs=prior, wrong_head="blocked"), phases=log)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    old, out = args.baseline.resolve(strict=True), args.out.resolve()
    need(old != ROOT and not out.is_relative_to(old) and not out.is_relative_to(ROOT),
         "Use two source folders and a fresh external destination")
    out.mkdir()
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = {key: pool.submit(exercise, tool, out / key) for key, tool in [("old", old), ("new", ROOT)]}
        pair = {key: job.result() for key, job in jobs.items()}
    for a, b in zip(pair["old"]["phases"], pair["new"]["phases"], strict=True):
        need(all(a[k] == b[k] for k in ("phase", "source", "checker", "cases", "test"))
             and a["ready"]["delivery"] == b["ready"]["delivery"], "Cross-version mismatch")
    report = dict(scope="isolated exercise, synthetic review only", human="pending",
                  commands=["py -3.12 -B Tools/check.py", "py -3.12 -B .ops/flow.py ready",
                            "py -3.12 -B journey/cli.py diagnose MOD --project <project>"],
                  source=SOURCE, before=CODE, after=EDIT, cases=CASES, **pair)
    publish(out, report)
    print("EXPORT_TRIAL_OK")


if __name__ == "__main__":
    main()
