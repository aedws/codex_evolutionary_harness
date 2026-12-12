"""Two rounds of the isolated CSV exercise per version (Windows, Python 3.12).
Run journey/cycle_table.py --baseline ../previous --out ../new-trials.
Only the trusted harness source is selectable. All project folders are new.
"""
import json
import os
import re
import subprocess
import sys
from argparse import ArgumentParser
from pathlib import Path
from time import perf_counter_ns

from cli import PIN
from roundtrip_data import FLOW, PY, interrupt, invoke, trial
from trial_data import CHECKER, CODE, EDIT, ROOT, SOURCE, digest, need, write

CHECK = "Tools/check.py"
REQUEST = "빈 열 이름을 거부하되 원래 행 번호도 알려 줘."
COMMAND = "journey/cli.py"
BASELINE_PIN = "056a070ca429629c71ba9929eba404cef2c709745c34d117ef6e13e2a2c346ac"


class Trace:
    """Observe the driver thread only. Never replace or skip a command."""
    def __init__(self, root):
        self.root = root
        self.steps = []
        self.pending = {}
        self.retry = False
        self.targets = {subprocess.run.__code__, interrupt.__code__, write.__code__,
                        Path.mkdir.__code__, Path.rename.__code__}

    def observe(self, frame, event, value):
        code = frame.f_code
        if code not in self.targets:
            return
        if event == "call":
            self.pending[frame] = perf_counter_ns()
        elif event == "return":
            ns = perf_counter_ns() - self.pending.pop(frame)
            if code == subprocess.run.__code__:
                if isinstance(value, subprocess.CompletedProcess):
                    self.command(value.args, value.returncode, ns)
            elif code == interrupt.__code__:
                child = frame.f_locals.get("child")
                if child and child.returncode is not None:
                    self.command(child.args, child.returncode, ns, stopped=True)
            else:
                file = frame.f_locals.get("file") or frame.f_locals["self"]
                if file.is_relative_to(self.root):
                    name = file.relative_to(self.root).as_posix()
                    self.steps.append(dict(cmd=f"{code.co_name} {name}", ns=ns,
                                           code=0, kind="setup", operation="filesystem"))

    def command(self, args, status, ns, stopped=False):
        parts = ["python", *args[1:]] if args[0] == sys.executable else list(args)
        parts = ["<copy>" if token == str(self.root) else
                 "<revision>" if re.fullmatch("[a-f0-9]{64}", token) else token for token in parts]
        kind = "other"
        if stopped:
            kind = "interrupt"
        elif FLOW in parts:
            action = parts[parts.index(FLOW)+1]
            if action == "recover" and status == 0:
                self.retry = True
            elif action == "run" and self.retry:
                self.retry = False
                kind = "retry"
            elif action in ("head", "ready", "inventory", "status"):
                kind = "lookup"
            elif action in ("outline", "draft", "plan", "seal", "bootstrap"):
                kind = "setup"
        elif COMMAND in parts or "diff" in parts:
            kind = "lookup"
        elif parts[0] == "git" or any(name in parts for name in (
                "scripts/seed.py", ".delivery/delivery.py", ".ops/start.py", ".ops/agent.py")):
            kind = "setup"
        self.steps.append(dict(cmd=subprocess.list2cmdline(parts), ns=ns, code=status, kind=kind))


def git(root, *args):
    # Use a disposable index and no user hooks, credentials, filters or remotes.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    result = subprocess.run(["git", *args], cwd=root, env=env, capture_output=True,
                            encoding="utf8", timeout=20)
    need(result.returncode == 0, "Isolated Git operation failed")
    return result.stdout.splitlines()


def check_changes(answer, details, expected):
    """Bind each old and current digest to its own path, in both CLI views."""
    for output in (answer, details):
        need("인도 보류" in output and "2건 변경" in output, "Expected two blocked changes")
    for path, old, new in expected:
        need(old != new, "Unchanged fixture")
        suffix = f"{path}  {old[:12]} → {new[:12]}"
        for output in (answer, details):
            need(output.count(path) == 1 and any(line.endswith(suffix) for line in output.splitlines()),
                 "Incorrect change or digest prefix: " + path)
        need(f"{suffix}\n  이전 {old}\n  현재 {new}\n" in details + "\n",
             "Unbound old or current digest: " + path)


def additional(tool, root, row):
    source, checker = root / SOURCE, root / CHECK
    need(source.read_bytes() == CODE.encode() and checker.read_bytes() == CHECKER.encode(),
         "Unexpected converter fixture")
    git(root, "init", "--quiet", "--template=")
    git(root, "add", "--", SOURCE, CHECK)
    query = ["MOD", "--project", str(root)]
    stable = {name: digest(root / name) for name in
              ("Work/runs.jsonl", "Work/project.json", "Work/review.json", "Work/policy.json",
               "Work/agents.jsonl", "Wiki/objects.html", "Work/projection.json")}
    proposal = json.loads(invoke(tool, COMMAND, "explore", *query, "--propose", REQUEST))
    row["version"] = proposal["version"]
    need(row["version"] == {"old": "3.5", "new": "4.0"}[row["side"]], "Wrong CLI version")
    draft = proposal["draft"]
    need(draft["basis"] == dict(installation=row["installation"], execution=row["head"],
                                snapshot=row["snapshot"])
         and draft["request"] == REQUEST and draft["anchors"] == ["MOD"]
         and draft["knowledge"] == "UNKNOWN" and draft["delivery"] == "unverified"
         and draft["approved"] is False and draft["execution"] is False and not draft["evidence"]
         and proposal["exploration"]["changes"] is False, "Unexpected proposal")
    write(source, EDIT)
    write(checker, CHECKER.replace("if len(cases) != 6:", "if not len(cases) == 6:"))
    try:
        changed = digest(checker)
        need(changed != row["checker"] and digest(source) == row["edited"], "No second edit")
        answer = invoke(tool, COMMAND, "now", *query, blocked=True)
        details = invoke(tool, COMMAND, "now", *query, "--details", blocked=True)
        check_changes(answer, details, [(SOURCE, row["source"], digest(source)),
                                        (CHECK, row["checker"], changed)])
        names = git(root, "diff", "--name-only")
        need(set(names) == {SOURCE, CHECK}, "Incorrect changed-file view")
        status = json.loads(invoke(root, FLOW, "ready", blocked=True))
        need(status["delivery"] == "blocked" and status["human"] == "pending", "Edit not blocked")
    finally:
        write(source, CODE)
        write(checker, CHECKER)
    need(not git(root, "diff", "--name-only"), "Index differs after restore")
    need(invoke(root, CHECK) == "EXPORT_OK", "Original converter failed")
    ready = json.loads(invoke(root, FLOW, "ready"))
    final = invoke(tool, COMMAND, "now", *query)
    need("로컬 인도 가능" in final and ready["snapshot"] == row["snapshot"]
         and ready["delivery"] == "eligible_local" and ready["human"] == "pending"
         and digest(source) == row["source"] and digest(checker) == row["checker"]
         and all(digest(root / k) == v for k, v in stable.items()), "Unexpected state change")
    row.update(proposed=True, blocked=True, both_listed=SOURCE in answer and CHECK in answer,
               changed_checker=changed, git=names, now=answer, now_details=details,
               restored_now=final, journals=stable, proposal=draft["knowledge"])


def audit(root, row):
    runs = [json.loads(line) for line in (root / "Work/runs.jsonl").read_bytes().splitlines()]
    need(len(runs) == 10 and [e["kind"] for e in runs] == ["started", "finished"] * 5
         and [runs[i]["hash"] for i in (1, 3, 4, 5, 7, 9)] ==
         [row["initial"], row["edited_head"], row["started"], row["closed"],
          row["retry"]["head"], row["head"]], "Unexpected execution chain")
    need(runs[5]["data"]["cancelled"] is True and not runs[5]["data"]["results"]
         and all(e["data"]["results"]["TEST"]["marker"] == "EXPORT_OK" for e in
                 (runs[1], runs[3], runs[7], runs[9])), "Unexpected check history")
    for idx, key in enumerate(("source", "edited", "edited", "edited", "source")):
        start, end = (e["data"] for e in runs[2*idx:2*idx+2])
        need(start["attempt"] == end["attempt"] and start["target"] == end["target"]
             and start["inputs"][SOURCE] == row[key], "Source differs")
    policy = root / "Work/policy.json"
    need(digest(policy) == runs[8]["data"]["policy"] == row["plan"]
         and json.loads(policy.read_bytes())["verifiers"][CHECK] == row["checker"],
         "Checker differs from the sealed policy")
    receipt = json.loads((root / "Work/projection.json").read_bytes())
    need(row["proof"] == receipt["logic"]["sha256"] and runs[9]["data"]["target"] == row["snapshot"]
         and runs[7]["data"]["target"] == row["retry"]["snapshot"], "Unbound proof or snapshot")


def cycle(number, side, tool, stage):
    root = stage / side
    trace = Trace(root)
    start = perf_counter_ns()
    need(sys.getprofile() is None, "Unexpected profiler")
    sys.setprofile(trace.observe)
    try:
        row = trial(number, side, tool, stage)
        need(row["installation"] == {"old": BASELINE_PIN, "new": PIN}[side],
             "Installation does not match the selected version")
        additional(tool, root, row)
    finally:
        sys.setprofile(None)
    exits = [e["code"] for e in trace.steps if e["kind"] == "interrupt"]
    recover = [e["code"] for e in trace.steps if FLOW + " recover " in e["cmd"]]
    need(len(exits) == 1 and exits[0] != 0 and recover == [1, 0]
         and sum(e["kind"] == "retry" for e in trace.steps) == 1, "Missing real recovery")
    row.update(edited_head=row.pop("prior"), closed=row.pop("cancelled"), steps=trace.steps,
               interrupted_exit=exits[0], wrong_rejected=True, elapsed_ns=perf_counter_ns()-start)
    audit(root, row)
    return row


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True, help="Trusted 3.5 source")
    parser.add_argument("--out", type=Path, required=True, help="New folder, outside both sources")
    args = parser.parse_args()
    old = args.baseline.resolve(strict=True)
    out = args.out.resolve()
    need(os.name == "nt" and old != ROOT and not os.path.lexists(args.out)
         and not os.path.lexists(out), "Fresh output required")
    for code in (old, ROOT):
        need(not out.is_relative_to(code) and not (code / ".ops").exists()
             and all((code / path).is_file() for path in ("scripts/seed.py", "ops/flow.py", COMMAND)),
             "Expected separate source trees")
    for parent in out.parents:
        need(not any((parent / path).exists() for path in (".ops", "Work/project.json", ".harness-seed.json")),
             "Never run inside an installed project")
    need(json.loads((old / "installation.json").read_bytes())["sha256"] == BASELINE_PIN != PIN,
         "Expected a trusted 3.5 installation")
    out.mkdir(parents=True)
    stages = [out / str(n) for n in (1, 2)]
    for stage in stages:
        stage.mkdir()
    rows = []
    for side, tool in (("old", old), ("new", ROOT)):
        for n, stage in enumerate(stages, 1):
            rows.append(cycle(n, side, tool, stage))
            print("TABLE_ROUND_OK", side, n, flush=True)
    need([(r["side"], r["round"], r["installation"]) for r in rows] ==
         [(side, n, pin) for side, pin in (("old", BASELINE_PIN), ("new", PIN)) for n in (1, 2)],
         "Missing or mixed installations")
    events = [event for row in rows for event in (
        row["initial"], row["edited_head"], row["started"], row["closed"], row["retry"]["head"], row["head"])]
    need(len(set(events)) == 24 and all(len({r[key] for r in rows}) == 1
         for key in ("source", "edited", "checker", "changed_checker", "cases")),
         "Repeated execution or different task")
    report = json.dumps(dict(rows=rows, scope="isolated exercise; synthetic reviews", human="pending"),
                        ensure_ascii=False, indent=2)
    need(not re.search(r"(?i)([a-z]:[/\\]|/home/|/users/)", report), "Unexpected local path")
    with (out / "report.json").open("xb") as stream:
        stream.write((report + "\n").encode())
    print("TABLE_OK", digest(out / "report.json"))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        sys.exit("TABLE_BLOCKED " + type(error).__name__)
