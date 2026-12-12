"""Two installations per version. Run only with synthetic reviews, in fresh copies.

py -3.12 -B journey/cycle_text.py --baseline ../Candidate33 --out ../verify34/text/A
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import perf_counter_ns as tick

from cli import PIN
from records import identity
from roundtrip_edit import PAUSE, flow, interrupt, review, run, verify
from trial_edit import CASES, CHANGED, CHECK, EDITOR, FLOW, ROOT, SRC, need, play, sha, write

TEST = "Tools/check.py"
REQUEST = "되돌린 문장을 다시 적용하는 기능을 추가해 주세요."
HEADS = ("initial", "edited_head", "started", "closed", "head")
KINDS = ("setup", "lookup", "retry", "interrupt", "other")


def digest(text):
    return hashlib.sha256(text.encode("utf8")).hexdigest()


class Trace:
    """Observe the existing fixtures' real subprocess calls without replacing them."""
    def __init__(self, root):
        self.root = root
        self.steps = []
        self.phase = "fixture"
        self.writes = []

    def observe(self, frame, event, result):
        if frame.f_code is write.__code__ and event == "return":
            self.writes.append(str(frame.f_locals["file"].relative_to(self.root).as_posix()))
        if frame.f_code is not subprocess.run.__code__:
            return
        if event == "call":
            self.start = tick()
        elif event == "return" and result is not None:
            elapsed = tick() - self.start
            argv = [str(v) for v in result.args[1:]]
            for flag in ("-X", "utf8", "-B"):
                argv.remove(flag)
            args = ["<project>" if s == str(self.root) else
                    "<digest>" if re.fullmatch("[0-9a-f]{64}", s) else s for s in argv]
            need(not any(Path(s).is_absolute() for s in args), "Unredacted path")
            op = args[1] if len(args) > 1 else ""
            if op == "run" and self.phase == "retry":
                kind = "retry"
            elif op in ("now", "diagnose", "explore", "inventory", "head", "ready"):
                kind = "lookup"
            elif op in ("init", "prepare", "outline", "draft", "bootstrap") or args[0] == ".ops/start.py":
                kind = "setup"
            else:
                kind = "other"
            cmd = "py -3.12 -B " + subprocess.list2cmdline(args)
            self.steps.append(dict(cmd=cmd, ns=elapsed, code=result.returncode,
                                   kind=kind, phase=self.phase,
                                   output=digest(result.stdout or ""), errors=digest(result.stderr or "")))

    def stop(self, previous):
        self.phase = "interrupt"
        # interrupt() includes one subsequent 'head' command. Do not bill it twice.
        offset = len(self.steps)
        start = tick()
        event, code = interrupt(self.root, previous)
        elapsed = tick() - start - sum(s["ns"] for s in self.steps[offset:])
        self.steps.insert(offset, dict(cmd="py -3.12 -B " + FLOW + " run", ns=elapsed,
                                       code=code, kind="interrupt", phase=self.phase))
        return event, code


def cli(tool, root, action, *args, code):
    result = subprocess.run([sys.executable, "-B", "-X", "utf8", "journey/cli.py", action,
                             "MOD", "--project", str(root), *args],
                            cwd=tool, capture_output=True, timeout=150, encoding="utf8")
    need(result.returncode == code and not result.stderr, "Unexpected CLI outcome")
    return result.stdout.strip()


def exercise(tool, trace, side, index):
    root = trace.root
    trial = play(tool, root)
    product, checker, ledger = root / SRC, root / TEST, root / "Work/runs.jsonl"
    for file in (product, checker, root / "Work/project.json"):
        need(file.resolve().is_relative_to(root.resolve()) and file.stat().st_nlink == 1
             and not file.is_symlink(), "Unexpected fixture path")
    initial, edited = trial["before"], trial["after"]
    need(edited["source"] == sha(product) == digest(CHANGED) and sha(checker) == digest(CHECK)
         and flow(root, "head")["hash"] == edited["head"], "Wrong editor")
    trace.phase = "prepare-stop"
    write(checker, CHECK + PAUSE)
    first = review(root, "INTERRUPT-3")
    started, exit_code = trace.stop(edited["head"])
    trace.phase = "recover"
    need(flow(root, "ready", fail=True)["delivery"] == "blocked", "Unfinished run accepted")
    previous = sha(ledger)
    run(root, FLOW, "recover", edited["head"], fail=True)
    need(sha(ledger) == previous and flow(root, "head")["hash"] == started["hash"],
         "Stale recovery changed the log")
    closed = flow(root, "recover", started["hash"])
    need(closed["kind"] == "finished" and closed["previous"] == started["hash"]
         and closed["data"]["cancelled"] is True and closed["data"]["drift"] is True
         and closed["data"]["results"] == {} and closed["data"]["attempt"] ==
         started["data"]["attempt"], "Missing cancellation receipt")
    need(flow(root, "ready", fail=True)["delivery"] == "blocked", "Cancelled run accepted")
    trace.phase = "retry"
    retry = verify(root)
    need(retry["snapshot"] == started["data"]["target"], "Retry input changed")
    retry_policy = json.loads((root / "Work/policy.json").read_bytes())
    trace.phase = "both-changed"
    write(product, EDITOR)
    write(checker, CHECK)
    before = sha(ledger)
    answer = cli(tool, root, "now", code=1)
    both = SRC in answer and TEST in answer
    need("인도 보류" in answer and SRC in answer and both == (side == "new")
         and str(root) not in answer and str(tool) not in answer
         and sha(ledger) == before, "Incorrect changed-file summary")
    need(flow(root, "ready", fail=True)["delivery"] == "blocked", "Old approval reused")
    trace.phase = "restore"
    second = review(root, "RESTORE-4")
    final = verify(root)
    need(first != second and retry["snapshot"] != final["snapshot"]
         and sha(product) == initial["source"] and sha(checker) == trial["tests"]
         and run(root, TEST).strip() == "EDITOR_OK", "Restoration mismatch")
    for text, history, expected in CASES:
        actual = json.loads(run(root, SRC, stdin=json.dumps(dict(text=text, history=history))))
        need(actual == expected, "Editor semantics changed")
    trace.phase = "propose"
    unchanged = [sha(p) for p in (ledger, product, checker, root / "Work/project.json")]
    found = json.loads(cli(tool, root, "explore", "--propose", REQUEST, code=0))
    draft = found["draft"]
    need(found["delivery"] == "eligible_local" and found["exploration"]["changes"] is False
         and draft["request"] == REQUEST and draft["anchors"] == ["MOD"]
         and draft["knowledge"] == "UNKNOWN" and draft["execution"] is False
         and draft["approved"] is False and draft["delivery"] == "unverified"
         and draft["evidence"] == [] and draft["basis"]["execution"] == final["head"]
         and draft["basis"]["snapshot"] == final["snapshot"]
         and unchanged == [sha(p) for p in (ledger, product, checker, root / "Work/project.json")],
         "Proposal changed the project or acquired authority")
    events = [json.loads(line) for line in ledger.read_bytes().splitlines()]
    final_policy = json.loads((root / "Work/policy.json").read_bytes())
    need([e["hash"] for e in events if e["kind"] == "finished"] ==
         [initial["head"], edited["head"], closed["hash"], retry["head"], final["head"]]
         and [e["kind"] for e in events] == ["started", "finished"] * 5
         and events[4]["hash"] == started["hash"]
         and all(e["previous"] == a["hash"] for a,e in zip(events, events[1:]))
         and events[6]["data"]["inputs"][SRC] == digest(CHANGED)
         and events[6]["data"]["policy"] == identity(retry_policy)
         and retry_policy["verifiers"][TEST] == digest(CHECK + PAUSE)
         and events[8]["data"]["inputs"][SRC] == sha(product)
         and events[8]["data"]["policy"] == identity(final_policy)
         and final_policy["verifiers"][TEST] == sha(checker)
         and flow(root, "head")["hash"] == final["head"]
         and flow(root, "inventory")["sha256"] == trial["install"] == PIN, "Ledger mismatch")
    return dict(side=side, round=index, **final, retry=retry, initial=initial["head"],
                edited_head=edited["head"], started=started["hash"], closed=closed["hash"],
                interrupted_exit=exit_code, restored=True, recovered=True, wrong_rejected=True,
                proposed=True, blocked=True, both_listed=both, source=sha(product),
                edited=edited["source"], checker=sha(checker), edited_checker=digest(CHECK + PAUSE),
                installation=trial["install"], human="pending", steps=trace.steps, writes=trace.writes,
                ledger=sha(ledger), events=len(events), cases=len(CASES), now=answer,
                policy=identity(final_policy), retry_policy=identity(retry_policy),
                wiki=trial["recovery"], proposal=draft["id"], reviews=[first,second])


def validate(rows):
    need([(r["side"],r["round"]) for r in rows] ==
         [(s,n) for s in ("old","new") for n in (1,2)], "Missing installations")
    ids = set()
    for r in rows:
        need(all(r[k] is True for k in ("restored","recovered","wrong_rejected","proposed","blocked"))
             and r["both_listed"] is (r["side"] == "new") and r["human"] == "pending"
             and type(r["interrupted_exit"]) is int and r["interrupted_exit"] != 0
             and r["source"] == digest(EDITOR) and r["edited"] == digest(CHANGED)
             and r["checker"] == digest(CHECK) and r["edited_checker"] == digest(CHECK + PAUSE)
             and {s["kind"] for s in r["steps"]} == set(KINDS)
             and all(type(s["ns"]) is int and s["ns"] > 0 for s in r["steps"]), "Bad trial")
        for value in [*(r[k] for k in HEADS), r["ledger"], r["snapshot"], r["proof"],
                      *(r["retry"][k] for k in ("head","proof","snapshot"))]:
            need(re.fullmatch("[a-f0-9]{64}", value) and value not in ids and value != "0"*64,
                 "Repeated or missing event, proof or snapshot")
            ids.add(value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    old, out = args.baseline.resolve(strict=True), args.out.resolve()
    need(os.name == "nt" and old != ROOT and not out.is_relative_to(ROOT)
         and not out.is_relative_to(old) and not args.out.is_symlink()
         and sys.getprofile() is None, "Fresh external Windows test folder required")
    out.mkdir(parents=True)
    rows = []
    for side,tool in (("old",old),("new",ROOT)):
        for index in (1,2):
            root = out / f"{side}-{index}"
            need(not root.exists() and not root.is_symlink(), "Existing project")
            trace = Trace(root)
            start = tick()
            sys.setprofile(trace.observe)
            try:
                row = exercise(tool, trace, side, index)
            finally:
                sys.setprofile(None)
            row["wall_ns"] = tick() - start
            rows.append(row)
            print(side, index, row["head"], row["wall_ns"], flush=True)
    validate(rows)
    target = out / "report.json"
    with target.open("x", encoding="utf8", newline="\n") as f:
        json.dump(dict(rows=rows, scope="Isolated fixtures, synthetic review, no user confirmation"),
                  f, indent=2, ensure_ascii=False)
        f.write("\n")
    print("TEXT_CYCLE_OK", sha(target))


if __name__ == "__main__":
    main()
