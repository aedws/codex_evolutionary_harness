"""Synthetic, temporary journals. No agent launch, user response or promotion.

The generic journal enforces reader separation. The promotion policy additionally
requires distinct implementers for the first two tasks. Exercise both paths.
"""
from pathlib import Path
import json
import sys
import tempfile

sys.dont_write_bytecode = True
import decision
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ops"))
import agent


FILES = {
    "WRITER1": ["ops/agent.py", "ops/readiness.py"],
    "WRITER2": ["ops/start.py"],
    "AUDIT": ["promotion/independence.py"],
    "READ": ["README.md", "Wiki/index.html"],
}
WRITERS = list(FILES)[:3]
READERS = ["READ"]


def check(condition, label):
    if not condition:
        raise RuntimeError(label)


def ensure_blocked(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except ValueError:
        return
    raise RuntimeError("Expected rejection: " + fn.__name__)


def assign(root, job, worker, scope, request="inspect"):
    return agent.assign(root, job, worker, "fixture", "change" if scope else "query",
                        request, scope, "compare evidence")


def complete(root, job, worker, files, reader=False):
    order = assign(root, job, worker, [] if reader else files)
    started = agent.move(root, job, "received", worker, order["revision"])
    for name in files:
        path = root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        if not path.exists():
            path.write_bytes(("synthetic " + name).encode())
    returned = agent.move(root, job, "returned", worker, started["hash"],
                          notes="fixture result", files=files)
    return agent.move(root, job, "reviewed", "main", returned["hash"],
                      notes="fixture comparison")["hash"]


def setup(root, workers):
    (root / "Work").mkdir(parents=True)
    (root / "Work/project.json").write_text(json.dumps({"required_jobs": list(FILES)}), "utf8")
    return {job: complete(root, job, worker, FILES[job], job in READERS)
            for job, worker in zip(FILES, workers, strict=True)}


def partitions(prefix="0"):
    # Restricted growth strings enumerate each equality relation exactly once.
    if len(prefix) == 4:
        yield prefix
        return
    for group in range(int(max(prefix)) + 2):
        yield from partitions(prefix + str(group))


def matrix(base):
    prior, current, rejected = set(), set(), set()
    cases = list(partitions())
    check(len(cases) == len(set(cases)) == 15, "Incomplete partition enumeration")
    for case in cases:
        root = base / case
        revisions = setup(root, ["actor" + group for group in case])
        items, count = agent.jobs(root)
        check(count == 16, "Incomplete fixture")
        people = [items[job]["assigned"]["worker"] for job in FILES]
        # Previous decision.roles required only these two pairwise inequalities.
        if people[0] != people[1] and people[2] != people[3]:
            prior.add(case)
        if case[3] in case[:3]:
            ensure_blocked(agent.independent, items, WRITERS, READERS)
            rejected.add(case)
        else:
            check(agent.independent(items, WRITERS, READERS), "Independent reader denied")
        if case[3] in case[:3] or case[0] == case[1]:
            ensure_blocked(decision.roles, root)
        else:
            check(decision.roles(root) == revisions, "Wrong selected reviews")
            current.add(case)
    check(current == {"0102", "0112", "0123"}, "Loss of lawful assignments")
    check(prior - current == {"0101", "0110", "0120", "0121"}, "Incorrect restriction")
    check(len(rejected) == 10, "Reader overlap coverage")
    return dict(partitions=len(cases), prior_admissible=len(prior), admissible=len(current),
                overlaps_blocked=len(prior - current), writer_reader_blocked=len(rejected),
                retained=sorted(current), newly_blocked=sorted(prior - current))


def controls(base):
    passed = []
    root = base / "handoffs"
    root.mkdir()

    def refuse(label, fn, *args, **kwargs):
        _, before = agent.jobs(root)
        ensure_blocked(fn, *args, **kwargs)
        check(agent.jobs(root)[1] == before, "Rejected operation changed journal")
        passed.append(label)

    order = assign(root, "JOB", "owner", ["Build"])
    check(assign(root, "JOB", "owner", ["Build"]) == order and agent.jobs(root)[1] == 1,
          "Replayed assignment was appended")
    passed.append("same_request_idempotent")
    refuse("wrong_worker", agent.move, root, "JOB", "received", "other", order["revision"])
    refuse("scope_case", assign, root, "OTHER", "other", ["bUiLd/inner"])
    refuse("nested_scope", assign, root, "OTHER", "other", ["Code/a", "CODE"])
    refuse("id_case", assign, root, "job", "owner", ["Other"])
    started = agent.move(root, "JOB", "received", "owner", order["revision"])
    refuse("duplicate_receive", agent.move, root, "JOB", "received", "owner",
           order["revision"], transport="codex-exec")
    (root / "Build").mkdir()
    (root / "Build/result").write_text("v1", "utf8")
    (root / "Other").write_text("other", "utf8")
    args = (root, "JOB", "returned", "owner", started["hash"])
    refuse("changed_transport", agent.move, *args, notes="result",
           files=["Build/result"], transport="codex-exec")
    refuse("outside_scope", agent.move, *args, notes="result", files=["Other"])
    returned = agent.move(*args, notes="result", files=["Build/result"])
    refuse("duplicate_return", agent.move, *args, notes="result", files=["Build/result"])
    (root / "Build/result").write_text("v2", "utf8")
    refuse("changed_before_review", agent.move, root, "JOB", "reviewed", "main",
           returned["hash"], notes="compare")
    agent.move(root, "JOB", "rejected", "main", returned["hash"], notes="changed")
    refuse("reassigned_id", assign, root, "JOB", "new", ["Build"])
    retry = assign(root, "RETRY", "new", ["Build"])
    check(retry["state"] == "assigned", "Fresh reassignment denied")
    passed.append("fresh_job_after_rejection")
    assign(root, "Q", "read-one", [])
    refuse("duplicate_query", assign, root, "Q2", "Read_One", [], " INSPECT ")
    check(assign(root, "Q3", "read-one", [], "other question")["state"] == "assigned",
          "Different query denied")
    passed.append("different_query")

    root = base / "extra"
    reviewers = ["one", "two", "three", "reader"]
    pins = setup(root, reviewers)
    before = agent.jobs(root)[0]
    outside = assign(root, "EXTRA", "Rea_der", ["new.txt"])
    refuse("stale_journal", agent.independent, before, WRITERS, READERS)
    refuse("unselected_open_writer", decision.roles, root)
    agent.move(root, "EXTRA", "cancelled", "main", outside["revision"], notes="unused")
    check(decision.roles(root) == pins, "Never received a change assignment")
    passed.append("cancel_before_receive")
    refuse("receive_cancelled", agent.move, root, "EXTRA", "received", "Rea_der", outside["revision"])
    reassigned = assign(root, "EXTRA2", "re-ader", ["new.txt"])
    started = agent.move(root, "EXTRA2", "received", "re-ader", reassigned["revision"])
    agent.move(root, "EXTRA2", "cancelled", "main", started["hash"], notes="already started")
    refuse("cancel_after_receive", decision.roles, root)

    root = base / "unlisted"
    setup(root, reviewers)
    complete(root, "OTHER", "READER", ["other.txt"])
    refuse("unselected_reviewed_writer", decision.roles, root)
    refuse("partial_journal", agent.independent,
           {k: v for k, v in agent.jobs(root)[0].items() if k in FILES}, WRITERS, READERS)

    root = base / "alias"
    setup(root, ["person1", "Person-1", "writer", "observer"])
    refuse("writer_id_alias", decision.roles, root)
    root = base / "evidence"
    pins = setup(root, reviewers)
    for job in FILES:
        path = root / FILES[job][0]
        original = path.read_bytes()
        path.write_bytes(original + b" drift")
        refuse("changed_after_review_" + job, decision.roles, root)
        path.write_bytes(original)
        check(decision.roles(root) == pins, "Restored evidence denied")
    passed.append("restored_evidence")
    (root / "Work/project.json").write_text(
        json.dumps({"required_jobs": [*FILES, "ABSENT"]}), "utf8")
    refuse("missing_required_job", decision.roles, root)
    return passed


def run():
    with tempfile.TemporaryDirectory(prefix="role-fixtures-") as temp:
        base = Path(temp)
        result = matrix(base)
        names = controls(base)
        return {**result, "controls": len(names), "control_cases": names, "synthetic": True}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True))
