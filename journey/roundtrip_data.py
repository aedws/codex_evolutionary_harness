"""Two independent CSV round trips. Windows, Python 3.12, Lean 4.

py -3.12 -B journey/roundtrip_data.py --baseline ../previous --out ../trials/roundtrip-data.json

Only creates fresh installations beside the report. No existing project can
be selected. All review events are synthetic and human acceptance is pending.
"""
import argparse
import ctypes
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from trial_data import CODE, EDIT, ROOT, SOURCE, digest, exercise, need, write

PY = [sys.executable, "-B", "-X", "utf8"]
FLOW = ".ops/flow.py"


class Accounting(ctypes.Structure):
    # Windows JOBOBJECT_BASIC_ACCOUNTING_INFORMATION, information class 1.
    _fields_ = [("times", ctypes.c_int64 * 4), ("faults", ctypes.c_uint32),
                ("total", ctypes.c_uint32), ("active", ctypes.c_uint32),
                ("terminated", ctypes.c_uint32)]


def interrupt(root, previous):
    """Terminate just this run after its checker starts. Wait for normal child exit."""
    journal = root / "Work/runs.jsonl"
    prefix = journal.read_bytes()
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = ctypes.c_void_p
    handle = ctypes.c_void_p(kernel.CreateJobObjectW(None, None))
    need(handle.value, "Cannot track child lifetime")

    def active():
        info = Accounting()
        need(kernel.QueryInformationJobObject(handle, 1, ctypes.byref(info), ctypes.sizeof(info), None),
             "Cannot inspect test job")
        return info.active

    try:
        # No kill-on-close setting and no PID lookup. Only the handle of our
        # own runner is terminated. A checker already started must finish.
        with subprocess.Popen([*PY, FLOW, "run"], cwd=root, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL) as child:
            need(kernel.AssignProcessToJobObject(handle, ctypes.c_void_p(int(child._handle))),
                 "Cannot isolate test job")
            need(journal.read_bytes() == prefix, "Attempt started before isolation")
            deadline = time.monotonic() + 120
            while child.poll() is None and time.monotonic() < deadline:
                if active() >= 2:
                    lines = journal.read_bytes()
                    if lines != prefix:
                        need(lines.startswith(prefix), "History changed")
                        event = json.loads(lines[len(prefix):])
                        need(event["previous"] == previous and event["kind"] == "started",
                             "Unexpected run head")
                        child.terminate()
                        need(child.wait(timeout=10) != 0, "Run completed normally")
                        while active() and time.monotonic() < deadline:
                            time.sleep(0.02)
                        need(active() == 0 and journal.read_bytes() == lines, "Unsettled child")
                        return event
                time.sleep(0.01)
            raise ValueError("No interrupted check")
    finally:
        kernel.CloseHandle(handle)


def invoke(root, *args, blocked=False):
    result = subprocess.run([*PY, *args], cwd=root, capture_output=True,
                            encoding="utf8", timeout=150)
    need(result.returncode == (1 if blocked else 0), "Unexpected CLI result")
    return result.stdout.strip()


def restore(root):
    """Revert product source, require new review, and recompute every result."""
    plan = root / "Work/project.json"
    data = json.loads(plan.read_bytes())
    data["required_jobs"] = ["READ-3"]
    write(plan, data)

    def flow(*args):
        return json.loads(invoke(root, FLOW, *args))

    def agent(verb, *args):
        return json.loads(invoke(root, ".ops/agent.py", verb, "READ-3", *args))

    flow("outline")
    need(flow("draft")["mode"] == "draft", "Unexpected draft")
    flow("bootstrap", "exercise")
    worker = ["--worker", "fixture-reader"]
    note = ["--notes", "Synthetic test only"]
    sent = agent("assign", *worker, "--role", "test", "--mode", "query",
                 "--request", "Restored CSV exercise", "--criteria", "Test record")
    received = agent("receive", *worker, "--revision", sent["revision"])
    reply = agent("return", *worker, "--revision", received["hash"], *note,
                  "--files", "Work/review.json", "Wiki/index.html")
    reviewed = agent("review", "--revision", reply["hash"], *note)["hash"]
    seal = flow("plan")["digest"]
    flow("seal", seal)
    return reviewed, seal


def trial(number, side, tool, folder):
    root = folder / side
    need(not root.exists() and root.parent == folder, "Fresh target required")
    earlier = exercise(tool, root)
    source = root / SOURCE
    original, edited = earlier["phases"][0], earlier["phases"][-1]

    def flow(*args, blocked=False):
        return json.loads(invoke(root, FLOW, *args, blocked=blocked))

    def blocked(gate):
        result = flow("ready", blocked=True)
        need(result["delivery"] == "blocked" and result[gate] == "blocked"
             and result["human"] == "pending", "Delivery not blocked at the expected gate")

    def inspect(state):
        diagnosis = json.loads(invoke(tool, "journey/cli.py", "diagnose", "MOD", "--project",
                                      str(root), blocked=state != "valid"))
        need(diagnosis["next"]["state"] == state, "Unexpected diagnosis")
        return diagnosis["next"]

    def rerun():
        run = flow("run")
        check = flow("check")
        proof = flow("proof")
        ready = flow("ready")
        need(check["status"] == run["status"] == "verified" and check["results"] == {"TEST": "verified"}
             and run["snapshot"] == check["snapshot"] == proof["snapshot"] == ready["snapshot"]
             and ready["installation"] == earlier["installation"] and ready["human"] == "pending"
             and ready["scope"] == "exercise" and ready["delivery"] == "eligible_local",
             "Fresh local verification failed")
        need(invoke(root, "Tools/check.py") == "EXPORT_OK", "CSV cases failed")
        inspect("valid")
        return dict(head=flow("head")["hash"], proof=proof["sha256"], snapshot=ready["snapshot"])

    need(source.read_bytes() == EDIT.encode() and digest(source) == edited["source"],
         "Expected reviewed change")
    previous = earlier["final"]["head"]
    event = interrupt(root, previous)
    started = event["hash"]
    need(flow("head")["hash"] == started, "Interrupted head changed")
    blocked("verification")
    need(inspect("interrupted")["command"].endswith("recover " + started), "Unexpected recovery")
    invoke(root, FLOW, "recover", previous, blocked=True)
    need(flow("head")["hash"] == started, "Wrong head was accepted")
    cancelled = flow("recover", started)
    need(cancelled["kind"] == "finished" and cancelled["previous"] == started
         and cancelled["data"]["attempt"] == event["data"]["attempt"]
         and cancelled["data"]["cancelled"] is True and cancelled["data"]["results"] == {},
         "Recovery did not record an unsuccessful attempt")
    blocked("verification")
    inspect("retry")
    retried = rerun()
    need(retried["snapshot"] == earlier["final"]["snapshot"] and digest(source) == edited["source"]
         and retried["head"] != previous, "Retry changed the target or reused a result")

    write(source, CODE)
    blocked("review")
    inspect("changed")
    review, plan = restore(root)
    final = rerun()
    need(review not in (earlier["initial"]["review"], earlier["final"]["review"])
         and digest(source) == original["source"] != edited["source"]
         and digest(root / "Tools/check.py") == original["checker"]
         and digest(root / "Wiki/results.json") == original["cases"]
         and final["snapshot"] not in (retried["snapshot"], earlier["initial"]["snapshot"])
         and flow("inventory")["sha256"] == earlier["installation"], "Rollback mismatch")
    return dict(round=number, side=side, interrupted=True, recovered=True, restored=True,
                source=digest(source), head=final["head"], installation=earlier["installation"],
                initial=earlier["initial"]["head"], edited=edited["source"], prior=previous,
                started=started, cancelled=cancelled["hash"], retry=retried, review=review,
                plan=plan, snapshot=final["snapshot"], proof=final["proof"], test="EXPORT_OK",
                cases=original["cases"], checker=original["checker"], human="pending")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path, help="Trusted harness source")
    parser.add_argument("--out", required=True, type=Path, help="Fresh report path outside both sources")
    args = parser.parse_args()
    old = args.baseline.resolve(strict=True)
    parent = args.out.parent.resolve(strict=True)
    out = parent / args.out.name
    folder = out.with_suffix("")
    need(os.name == "nt" and out.name == "roundtrip-data.json" and not os.path.lexists(out)
         and not os.path.lexists(folder) and old != ROOT, "Use a fresh Windows trial")
    for code in (ROOT, old):
        need(not parent.is_relative_to(code) and not (code / ".ops").exists()
             and all((code / name).is_file() for name in ("ops/flow.py", "scripts/seed.py", "journey/cli.py")),
             "Expected separate source trees and external results")
    for path in (parent, *parent.parents):
        need(not any((path / name).exists() for name in (".ops", "Work/project.json", ".harness-seed.json")),
             "Never run inside an existing project")
    folder.mkdir()
    rows = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        for number in (1, 2):
            stage = folder / str(number)
            stage.mkdir()
            jobs = [pool.submit(trial, number, side, tool, stage) for side, tool in (("old", old), ("new", ROOT))]
            rows.extend(job.result() for job in jobs)
            print("EXPORT_ROUND_OK", number, flush=True)
    need(len({row["head"] for row in rows}) == 4
         and all(len({row[k] for row in rows}) == 1 for k in ("source", "edited", "cases", "checker")),
         "Cross-round mismatch")
    report = dict(scope="isolated exercise, synthetic review only", human="pending", rows=rows)
    with out.open("xb") as stream:
        stream.write((json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode())
    print("EXPORT_ROUNDTRIP_OK", digest(out))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.exit("EXPORT_ROUNDTRIP_BLOCKED " + type(exc).__name__)
