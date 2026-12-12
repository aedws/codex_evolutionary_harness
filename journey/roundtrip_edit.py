"""Windows-only recovery exercise on newly installed editor copies.

Usage: py -3.12 -B journey/roundtrip_edit.py ../Candidate32 ../verify33
The destination is an evidence parent. Never run against its existing projects.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from trial_edit import CASES, CHANGED, CHECK, EDITOR, FLOW, ROOT, SRC, need, play, sha, write


# The checker still runs every real case. Only this private, deliberately
# interrupted invocation waits after completing its checks. No child is killed.
PAUSE = """
import os, sys
if os.environ.get("EDITOR_TEST_WAIT") == "yes":
    sys.stdout.flush()
    with Path("editor-checking").open("x", encoding="ascii") as notice:
        notice.write(str(os.getpid()))
    sys.stdin.buffer.read(1)
"""


def run(root, *args, fail=False, stdin=None):
    p = subprocess.run([sys.executable, "-X", "utf8", "-B", *args], cwd=root,
                       text=True, encoding="utf8", input=stdin, capture_output=True,
                       timeout=150, env=dict(os.environ, EDITOR_TEST_WAIT="no"))
    need(p.returncode == int(fail), (args[0], args[1:2], p.returncode, p.stderr[-240:]))
    if fail:
        need("BLOCKED" in p.stderr or "blocked" in p.stdout, "Unexpected rejection")
    return p.stdout


def flow(root, *args, fail=False):
    return json.loads(run(root, FLOW, *args, fail=fail))


def review(root, job):
    spec = root/"Work/project.json"
    plan = json.loads(spec.read_bytes())
    plan["required_jobs"] = [job]
    write(spec, plan)
    flow(root, "outline")
    flow(root, "draft")
    flow(root, "bootstrap", "exercise")
    need(json.loads((root/"Work/access.json").read_bytes())["source"] ==
         "exercise:isolated-offline", "Offline test project required")

    def action(verb, *args):
        return json.loads(run(root, ".ops/agent.py", verb, job, *args))
    worker = ["--worker", "fixture-reader"]
    notes = ["--notes", "Synthetic recovery exercise only"]
    order = action("assign", *worker, "--role", "test", "--mode", "query",
                   "--request", "Test fixture", "--criteria", "Synthetic only")
    receipt = action("receive", *worker, "--revision", order["revision"])
    sent = action("return", *worker, "--revision", receipt["hash"], *notes,
                  "--files", "Work/review.json", "Wiki/index.html")
    signed = action("review", "--revision", sent["hash"], *notes)
    flow(root, "seal", flow(root, "plan")["digest"])
    return signed["hash"]


def interrupt(root, previous):
    # Only the handle of the .ops/flow.py run launched here can be terminated.
    # The secondary handle has SYNCHRONIZE access only, solely for waiting.
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    marker = root/"editor-checking"
    need(not marker.exists(), "Prior exercise detected")
    with subprocess.Popen([sys.executable, "-X", "utf8", "-B", FLOW, "run"],
                          cwd=root, env=dict(os.environ, EDITOR_TEST_WAIT="yes"),
                          stdin=subprocess.PIPE, stdout=subprocess.DEVNULL) as child:
        handle = None
        until = time.monotonic() + 55
        try:
            while child.poll() is None and time.monotonic() < until:
                if marker.exists() and marker.stat().st_size:
                    break
                time.sleep(.025)
            need(child.poll() is None and marker.is_file(), "Checker did not start")
            checker_pid = int(marker.read_text("ascii"))
            handle = kernel.OpenProcess(0x00100000, False, checker_pid)
            need(handle, "Cannot verify checker lifetime")
            # Reading never writes the ledger. flow head revalidates the chain below.
            event = json.loads((root/"Work/runs.jsonl").read_bytes().splitlines()[-1])
            need(event["kind"] == "started" and event["previous"] == previous and
                 event["data"]["inputs"][SRC] == sha(root/SRC), "Not our attempt")
            child.terminate()
            exit_code = child.wait(timeout=15)
            need(exit_code != 0, "The operation already completed")
        finally:
            child.stdin.close()  # EOF releases our checker normally.
            if handle:
                try:
                    need(kernel.WaitForSingleObject(handle, 15000) == 0, "Checker still running")
                finally:
                    kernel.CloseHandle(handle)
    need(flow(root, "head")["hash"] == event["hash"], "Interrupt was not preserved")
    return event, exit_code


def verify(root):
    execution = flow(root, "run")
    ready = flow(root, "ready")
    proof = flow(root, "proof")
    checked = flow(root, "check")
    event = flow(root, "head")
    head = event["hash"]
    receipt = json.loads((root/"Work/projection.json").read_bytes())
    need(ready["delivery"] == "eligible_local" and ready["human"] == "pending"
         and checked["status"] == "verified" and checked["seq"] == event["seq"]
         and receipt["head"] == head and receipt["target"] == checked["snapshot"]
         and execution["snapshot"] == checked["snapshot"] == proof["snapshot"] ==
         ready["snapshot"], "Verification was not bound to this run")
    return dict(head=head, snapshot=ready["snapshot"], proof=proof["sha256"])


def exercise(dist, private, index, side):
    # A new parent and a never-existing child are required. No caller supplies
    # an editable project path or a process identifier.
    root = private/f"round-{index}-{side}"
    need(not root.exists() and not root.is_symlink(), "Existing project")
    trial = play(dist, root)
    product, checker = root/SRC, root/"Tools/check.py"
    for file in (product, checker, root/"Work/project.json"):
        need(file.resolve().is_relative_to(root.resolve()) and file.stat().st_nlink == 1
             and not file.is_symlink(), "Unexpected fixture path")
    need(product.read_text("utf8") == CHANGED and checker.read_text("utf8") == CHECK
         and trial["source"] == SRC and trial["after"]["source"] == sha(product)
         and trial["after"]["head"] == flow(root, "head")["hash"], "Wrong editor")
    write(checker, CHECK + PAUSE)
    review1 = review(root, "INTERRUPT-3")
    event, exit_code = interrupt(root, trial["after"]["head"])
    need(flow(root, "ready", fail=True)["delivery"] == "blocked", "Unfinished run accepted")
    run(root, FLOW, "recover", trial["after"]["head"], fail=True)
    need(flow(root, "head")["hash"] == event["hash"], "Wrong recovery changed state")
    closed = flow(root, "recover", event["hash"])
    need(closed["kind"] == "finished" and closed["previous"] == event["hash"]
         and closed["data"]["cancelled"] is True and closed["data"]["drift"] is True
         and closed["data"]["results"] == {} and closed["data"]["attempt"] ==
         event["data"]["attempt"], "Missing cancellation receipt")
    need(flow(root, "ready", fail=True)["delivery"] == "blocked", "Cancelled run accepted")
    retry = verify(root)
    need(retry["snapshot"] == event["data"]["target"], "Retry used a different input")
    write(product, EDITOR)
    write(checker, CHECK)
    need(flow(root, "ready", fail=True)["delivery"] == "blocked", "Previous review reused")
    review2 = review(root, "RESTORE-4")
    final = verify(root)
    need(final["snapshot"] != retry["snapshot"] and review2 != review1 and
         sha(product) == trial["before"]["source"] and sha(checker) == trial["tests"] and
         run(root, "Tools/check.py").strip() == "EDITOR_OK", "Restoration mismatch")
    for text, history, expected in CASES:
        actual = json.loads(run(root, SRC, stdin=json.dumps(dict(text=text, history=history))))
        need(actual == expected, "Editor semantics changed")
    installation = flow(root, "inventory")["sha256"]
    need(installation == trial["install"], "Installation changed")
    return dict(round=index, side=side, interrupted=True, recovered=True, restored=True,
                source=sha(product), head=final["head"], installation=installation,
                changed_source=trial["after"]["source"], original=trial["before"],
                changed=trial["after"], wiki=trial["recovery"], reviews=[review1,review2],
                interrupted_head=event["hash"], interrupted_exit=exit_code,
                cancelled_head=closed["hash"], stale_recovery_rejected=True,
                retry=retry, final=final, checked_cases=len(CASES),
                human="pending", ledger=sha(root/"Work/runs.jsonl"))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("baseline", type=Path)
    cli.add_argument("evidence", type=Path)
    args = cli.parse_args()
    need(os.name == "nt", "This recovery exercise requires Windows")
    out = args.evidence.resolve()
    target = out/"roundtrip-editor.json"
    need(out.is_dir() and not target.exists(), "Choose an unused evidence destination")
    private = Path(tempfile.mkdtemp(prefix="roundtrip-editor-", dir=out))
    rows = []
    with ThreadPoolExecutor(max_workers=2) as workers:
        for index in (1, 2):
            jobs = [workers.submit(exercise, dist, private, index, key)
                    for key, dist in (("old", args.baseline.resolve()), ("new", ROOT))]
            for job in jobs:
                row = job.result()
                rows.append(row)
                print(index, row["side"], row["head"], flush=True)
    need(len({r["source"] for r in rows}) == 1 and len({r["head"] for r in rows}) == 4,
         "Missing independent editor executions")
    with target.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(dict(rows=rows, scope="isolated exercises, synthetic reviews, no user acceptance"),
                  stream, indent=2)
        stream.write("\n")
    print("EDITOR_ROUNDTRIP_OK", sha(target))


if __name__ == "__main__":
    main()
