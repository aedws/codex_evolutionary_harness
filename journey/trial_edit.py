"""Replay a text editor in two fresh, isolated installations.

From the candidate repository, use
py -3.12 -B journey/trial_edit.py ../After30 ../editor-test
with HARNESS_LEAN set. All project-level review events are synthetic test
fixtures. This script cannot collect or attest to a user's opinion.
"""
import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
FLOW = ".ops/flow.py"
SRC = "Build/editor.py"
EDITOR = '''"""Replace text and undo the latest edit from an observed history."""
import json
import sys


def undo(text, history):
    if history is None:
        return text, "unknown"
    if not history:
        return text, "empty"
    if history[-1] != text:
        return text, "mismatch"
    return history[-2] if len(history) > 1 else "", "restored"


if __name__ == "__main__":
    print(json.dumps(undo(**json.load(sys.stdin)), ensure_ascii=False))
'''
CHANGED = EDITOR.replace("if history is None:", "if history is None:  # No observation")
CASES = [
    ["완료", ["초안", "완료"], ["초안", "restored"]],
    ["완료", ["교정", "완료"], ["교정", "restored"]],
    ["완료", None, ["완료", "unknown"]],
    ["완료", [], ["완료", "empty"]],
    ["완료", ["초안"], ["완료", "mismatch"]],
    ["첫 줄", ["첫 줄"], ["", "restored"]],
]
CHECK = '''import json
import runpy
from pathlib import Path

cases = json.loads(Path("Wiki/results.json").read_bytes())["cases"]
expected = ''' + json.dumps(CASES, ensure_ascii=False).replace("null", "None") + '''
if cases != expected:
    raise ValueError("Editor cases changed")
undo = runpy.run_path("Build/editor.py")["undo"]
for current, history, result in cases:
    if list(undo(current, history)) != result:
        raise ValueError("Undo result differs")
print("EDITOR_OK")
'''


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def write(file, value):
    if not isinstance(value, str):
        value = json.dumps(value, indent=2, ensure_ascii=False) + "\n"
    file.write_bytes(value.encode("utf8"))


def play(distribution, folder):
    def cmd(cwd, *args, fail=False, stdin=None):
        p = subprocess.run([sys.executable, "-B", "-X", "utf8", *map(str, args)],
                           cwd=cwd, input=stdin, capture_output=True, timeout=150, encoding="utf8")
        need(p.returncode == int(fail), (args[0], p.returncode, p.stderr[-360:], p.stdout[-200:]))
        return p.stdout

    def flow(*args, fail=False):
        return json.loads(cmd(folder, FLOW, *args, fail=fail))

    def diagnose():
        return json.loads(cmd(distribution, "journey/cli.py", "diagnose", "MOD",
                              "--project", folder, fail=True))

    def exercise(job):
        # Use only the fresh, offline test project created in this invocation.
        spec = folder / "Work/project.json"
        plan = json.loads(spec.read_bytes())
        plan["required_jobs"] = [job]
        write(spec, plan)
        flow("outline")
        flow("draft")
        flow("bootstrap", "exercise")
        need(json.loads((folder / "Work/access.json").read_bytes())["source"] ==
             "exercise:isolated-offline", "Not isolated")
        agent = ".ops/agent.py"
        worker = ["--worker", "fixture-reader"]
        notes = ["--notes", "Synthetic exercise only"]
        a = json.loads(cmd(folder, agent, "assign", job, *worker, "--role", "test",
                           "--mode", "query", "--request", "Exercise", "--criteria", "Synthetic only"))
        h = json.loads(cmd(folder, agent, "receive", job, *worker, "--revision", a["revision"]))
        t = json.loads(cmd(folder, agent, "return", job, *worker, "--revision", h["hash"],
                           *notes, "--files", "Work/review.json", "Wiki/index.html"))
        reviewed = json.loads(cmd(folder, agent, "review", job, "--revision", t["hash"], *notes))
        flow("seal", flow("plan")["digest"])
        run = flow("run")
        check = flow("check")
        proof = flow("proof")
        decision = flow("ready")
        need(check["status"] == "verified" and decision["delivery"] == "eligible_local" and
             decision["human"] == "pending" and
             run["snapshot"] == proof["snapshot"] == check["snapshot"] == decision["snapshot"],
             "Different evidence")
        return dict(source=sha(folder/SRC), review=reviewed["hash"], snapshot=run["snapshot"],
                    proof=proof["sha256"], head=flow("head")["hash"],
                    ready=decision["delivery"], human=decision["human"])

    cmd(distribution, "scripts/seed.py", "init", "--target", folder)
    install = flow("inventory")["sha256"]
    need(install == json.loads((distribution/"installation.json").read_bytes())["sha256"], "Drift")
    cmd(folder, ".delivery/delivery.py", "prepare")
    (folder/"Build").mkdir()
    (folder/"Tools").mkdir()
    write(folder/SRC, EDITOR)
    write(folder/"Tools/check.py", CHECK)
    write(folder/"Wiki/results.json", dict(cases=CASES))
    page = folder/"Wiki/index.html"
    title = "텍스트 편집기"
    intent = "같은 문장이 보여도 마지막으로 수정하기 전 문장을 복원합니다."
    label = "등록한 편집 사례는 {value}건입니다."
    explanation = ("입력 이력이 없거나 끝이 현재 문장과 다르면 복원하지 않습니다. "
                   "이력이 비어 있는 경우와 이력을 관측하지 못한 경우를 구별합니다. "
                   "마지막 문장이 같아도 앞선 이력의 진위는 증명할 수 없습니다.")
    write(page, page.read_text("utf8").replace("REPLACE_BEFORE_DELIVERY", intent+" "+explanation)
          .replace("</article>", '<p data-claim="cases">'+label.format(value=len(CASES))+'</p></article>'))
    cmd(folder, ".ops/start.py", "EDIT", title, intent, "Tools/check.py", "EDITOR_OK", "Wiki/results.json")
    spec = folder/"Work/project.json"
    project = json.loads(spec.read_bytes())
    project["logic"]["sources"].append(dict(id="cases", test="TEST", file="Wiki/results.json",
                                          path=["cases", "$length"], label=label))
    project["logic"]["steps"].append(dict(id="cases", subject="cases", value=len(CASES),
                                        inline=True, after=["test/TEST"]))
    mod = next(node for node in project["objects"] if node["id"] == "MOD")
    mod.update(source=SRC, criteria=intent, limit=explanation, next="편집 이력과 현재 문장을 확인하세요.")
    write(spec, project)
    replay = []
    for text, history, expected in CASES:
        raw = cmd(folder, SRC, stdin=json.dumps(dict(text=text, history=history)))
        actual = json.loads(raw)
        need(actual == expected, "Editor CLI failed")
        replay.append(dict(text=text, history=history, result=actual))
    before = exercise("READ-1")
    write(folder/SRC, CHANGED)
    blocked = flow("ready", fail=True)
    diag = diagnose()
    need(blocked["delivery"] == diag["delivery"] == "blocked" and
         diag["stage"] == "review" and "Review snapshot stale" in blocked["reason"],
         "Changed code accepted")
    marker = cmd(folder, "Tools/check.py").strip()
    need(marker == "EDITOR_OK", "Product behavior changed")
    after = exercise("READ-2")
    need(all(before[k] != after[k] for k in ("source", "review", "head", "snapshot", "proof")),
         "Old evidence reused")
    wiki = folder/"Wiki/objects.html"
    saved = folder/"saved-map.html"
    need(not saved.exists(), "Conflicting backup")
    expected = sha(wiki)
    runs = sha(folder/"Work/runs.jsonl")
    wiki.rename(saved)
    try:
        lost = flow("ready", fail=True)
        need(lost["delivery"] == "blocked", "Missing wiki accepted")
        flow("repair", after["head"])
        need(sha(wiki) == expected and runs == sha(folder/"Work/runs.jsonl"), "Failed recovery")
    finally:
        if not wiki.exists():
            saved.rename(wiki)
    final = flow("ready")
    need(final["delivery"] == "eligible_local" and final["snapshot"] == after["snapshot"], "Stale")
    return dict(install=install, source=SRC, change="Comment on missing history branch",
                tests=sha(folder/"Tools/check.py"), cases=replay, before=before, after=after,
                changed=dict(ready=blocked["delivery"], diagnose=diag["delivery"], stage=diag["stage"],
                             reason=diag["reason"], check=marker),
                recovery=dict(missing=lost["delivery"], original=expected, restored=sha(wiki),
                              runs=runs, ready=final["delivery"]))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("baseline", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    root = args.output.resolve()
    root.mkdir()
    report = dict(scope="isolated offline exercise, synthetic project reviews, no user confirmation",
                  commands=["scripts/seed.py init", "Build/editor.py", ".ops/flow.py ready",
                            "journey/cli.py diagnose MOD", "Tools/check.py", ".ops/flow.py repair"])
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = {k: pool.submit(play, dist, root/k) for k,dist in
                [("old", args.baseline.resolve()), ("new", ROOT)]}
        for key, job in jobs.items():
            report[key] = job.result()
    for key in ("cases", "tests", "changed"):
        need(report["old"][key] == report["new"][key], "Different behavior")
    for phase in ("before", "after"):
        need(report["old"][phase]["source"] == report["new"][phase]["source"], "Different files")
    write(root/"report.json", report)
    print("EDITOR_BOTH_VERIFIED", sha(root/"report.json"))


if __name__ == "__main__":
    main()
