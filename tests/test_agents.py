"""Handoff tests. Never invoke a model. Every launch receives an explicit local runner."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock

OPS = Path(__file__).resolve().parents[1] / "ops"
sys.path.insert(0, str(OPS))
import agent
import records


class AgentTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "독립 작업"
        self.root.mkdir()
        self.file = "game/scene.json"
        self.path = self.root / self.file
        self.path.parent.mkdir()
        self.path.write_bytes(b'{"scene":1}')
        (self.root / "notes.txt").write_bytes(b"outside change assignment")
        self.job, self.worker = "UI-1", "artist"
        self.model = "gpt-test"

    def assign(self, **options):
        order = dict(job=self.job, worker=self.worker, role="장면", mode="change",
                     request="장면을 확인하세요", scope=["game"], criteria="장면 경로와 근거", timeout=11)
        order.update(options)
        return agent.assign(self.root, **order)

    def step(self, state, revision, actor=None, **kw):
        return agent.move(self.root, self.job, state, actor or self.worker, revision, **kw)

    def submit(self):
        received = self.step("received", self.assign()["revision"])
        return self.step("returned", received["hash"], notes="장면 확인", files=[self.file])

    def current(self):
        return agent.jobs(self.root)[0][self.job]

    def events(self):
        return records.read(self.root, "agents")

    def native(self, action, *args, blocked=False):
        self.assertIn(action, ("assign", "receive", "return", "review", "show", "list", "reject", "cancel"))
        result = subprocess.run([sys.executable, "-X", "utf8", "-B", str(OPS / "agent.py"),
                                 "--root", str(self.root), action, *args],
                                cwd=self.root, timeout=15, capture_output=True, encoding="utf8")
        if blocked:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("BLOCKED", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def launch(self, revision, runner, model=None):
        return agent.launch(self.root, self.job, revision, model or self.model, runner=runner)

    def runner(self, output=None):
        if output is None:
            output = json.dumps(dict(notes="장면 확인", files=[self.file]), ensure_ascii=False)
        return Mock(return_value=subprocess.CompletedProcess(["stand-in"], 0, stdout=output))

    def test_native_cli_round_trip(self):
        assigned = self.native("assign", self.job, "--worker", self.worker, "--role", "장면",
                               "--mode", "change", "--request", "장면 확인", "--criteria", "증거 한 건",
                               "--scope", "game")
        self.assertEqual(assigned["order"]["family"], "gpt")
        self.native("receive", self.job, "--worker", "other", "--revision", assigned["revision"],
                    blocked=True)
        received = self.native("receive", self.job, "--worker", self.worker, "--revision", assigned["revision"])
        self.assertEqual(received["data"]["transport"], "native")
        returned = self.native("return", self.job, "--worker", self.worker, "--revision", received["hash"],
                               "--notes", "검사 통과. 사람 검토 대기.", "--files", self.file)
        expected = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.assertEqual(returned["data"]["evidence"], {self.file: expected})
        self.assertEqual(self.native("show", self.job)["state"], "returned")
        self.native("review", self.job, "--revision", returned["hash"], "--notes", "결과와 근거 대조")
        final = self.native("list")[self.job]
        self.assertEqual(final["state"], "reviewed")
        self.assertEqual(final["reviewed"]["reviewer"], "main")
        self.assertEqual([e["kind"] for e in self.events()], ["assigned", "received", "returned", "reviewed"])

    def test_retry_assignment_only_if_identical(self):
        initial = self.assign()
        self.assertEqual(self.assign(), initial)
        with self.assertRaises(ValueError):
            self.assign(request="different request")
        self.assertEqual(len(self.events()), 1)

    def test_worker_and_revision_binding(self):
        first = self.assign()["revision"]
        with self.assertRaises(ValueError):
            self.step("received", first, "other")
        second = self.step("received", first)["hash"]
        for who, ref in ((self.worker, first), ("other", second)):
            with self.subTest(actor=who, revision=ref), self.assertRaises(ValueError):
                self.step("returned", ref, who, notes="test", files=[self.file])
        self.assertEqual(self.current()["revision"], second)

    def test_interleaved_assignments_keep_independent_revisions(self):
        first = self.assign()
        second = self.assign(job="DOC-2", worker="writer", scope=["notes.txt"])
        current = self.step("received", first["revision"])
        other = agent.move(self.root, "DOC-2", "received", "writer", second["revision"])
        self.step("returned", current["hash"], notes="scene", files=[self.file])
        agent.move(self.root, "DOC-2", "returned", "writer", other["hash"],
                   notes="guide", files=["notes.txt"])
        jobs, count = agent.jobs(self.root)
        self.assertEqual(count, 6)
        self.assertEqual(set(jobs["UI-1"]["returned"]["evidence"]), {self.file})
        self.assertEqual(set(jobs["DOC-2"]["returned"]["evidence"]), {"notes.txt"})

    def test_writer_lock_prevents_dispatch_before_receipt(self):
        first = self.assign()
        runner = self.runner()
        with records.exclusive(self.root, "agents-writer"):
            with self.assertRaises(FileExistsError):
                self.launch(first["revision"], runner)
        runner.assert_not_called()
        self.assertEqual(self.current(), first)

    def test_queries_do_not_claim_writable_scope(self):
        for opts in (dict(mode="query"), dict(scope=[]), dict(mode="other"), dict(worker="main"),
                     dict(timeout=0), dict(timeout=3601), dict(criteria=" ")):
            with self.subTest(options=opts), self.assertRaises(ValueError):
                self.assign(**opts)
        self.assertEqual(self.events(), [])

    def test_unsafe_and_reserved_scopes(self):
        for path in ("../x", "/x", r"game\scene.json", "game/../x", "C:/x", "Work/agents.jsonl",
                     ".ops/run", ".delivery/ui.json", ".git/index", ".harness/cache", "SEED/AGENTS.md"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.assign(scope=[path])
        self.assertEqual(self.events(), [])

    def test_overlapping_writer_blocked_until_review(self):
        self.assign()
        self.assign(job="UI-2", scope=["game-other"])
        with self.assertRaises(ValueError):
            self.assign(job="UI-3", scope=["GAME/scene.json"])
        returned = self.submit()
        with self.assertRaises(ValueError):
            self.assign(job="UI-3", scope=["game/scene.json"])
        self.step("reviewed", returned["hash"], "main", notes="검사 완료")
        self.assertEqual(self.assign(job="UI-3", scope=[self.file])["state"], "assigned")

    def test_invalid_evidence_does_not_advance_job(self):
        revision = self.step("received", self.assign()["revision"])["hash"]
        for files in ([], [self.file] * 2, [self.file, "notes.txt"], ["game/../notes.txt"],
                      ["game/absent.txt"], ["game-other/a"]):
            with self.subTest(files=files), self.assertRaises((ValueError, FileNotFoundError)):
                self.step("returned", revision, notes="test", files=files)
        with self.assertRaises(ValueError):
            self.step("returned", revision, notes=" ", files=[self.file])
        self.assertEqual(self.current()["revision"], revision)

    def test_worker_cannot_review_own_return(self):
        returned = self.submit()
        for state in ("reviewed", "rejected"):
            with self.subTest(state=state), self.assertRaises(ValueError):
                self.step(state, returned["hash"], notes="approved")
        self.assertEqual(self.current()["state"], "returned")

    def test_changed_evidence_blocks_review_and_allows_rejection(self):
        returned = self.submit()
        self.path.write_bytes(b'{"scene":2}')
        with self.assertRaisesRegex(ValueError, "Changed worker evidence"):
            self.step("reviewed", returned["hash"], "main", notes="review")
        self.assertEqual(self.current()["state"], "returned")
        self.step("rejected", returned["hash"], "main", notes="changed file")
        self.assertEqual(self.current()["state"], "rejected")

    def test_cancelled_work_cannot_return(self):
        received = self.step("received", self.assign()["revision"])
        closed = self.step("cancelled", received["hash"], "main", notes="cancelled")
        with self.assertRaises(ValueError):
            self.step("returned", closed["hash"], notes="late", files=[self.file])
        self.assertEqual(self.current()["state"], "cancelled")

    def test_gpt_query_runner_read_only(self):
        start = self.assign(mode="query", scope=[])
        runner = self.runner()
        result = self.launch(start["revision"], runner)
        self.assertEqual(result["kind"], "returned")
        self.assertEqual(self.current()["received"]["transport"], "codex-exec")
        runner.assert_called_once()
        argv = runner.call_args.args[0]
        kw = runner.call_args.kwargs
        self.assertEqual(argv[:2], ["codex", "exec"])
        self.assertEqual(argv[argv.index("--sandbox")+1], "read-only")
        self.assertEqual(argv[argv.index("--model")+1], self.model)
        self.assertEqual(argv[argv.index("-C")+1], str(self.root))
        self.assertEqual(argv[-1], "-")
        self.assertEqual(kw["cwd"], self.root)
        self.assertEqual(kw["timeout"], 11)
        self.assertTrue(kw["check"])
        self.assertEqual(kw["input"], agent.instruction(start["order"]))
        self.assertEqual(json.loads(kw["input"].splitlines()[-1]), start["order"])

    def test_change_runner_single_execution(self):
        start = self.assign()
        runner = self.runner()
        result = self.launch(start["revision"], runner)
        argv = runner.call_args.args[0]
        self.assertEqual(argv[argv.index("--sandbox")+1], "workspace-write")
        for revision in (start["revision"], result["hash"]):
            with self.assertRaises(ValueError):
                self.launch(revision, runner)
        runner.assert_called_once()
        self.assertEqual(self.current()["state"], "returned")

    def test_wrong_model_rejected_before_dispatch(self):
        start = self.assign()
        runner = self.runner()
        for family in ("other-4", "gpt-x/typo", "gpt-x extra"):
            with self.subTest(model=family), self.assertRaises(ValueError):
                self.launch(start["revision"], runner, family)
        runner.assert_not_called()
        self.assertEqual(self.current()["state"], "assigned")

    def test_timeout_does_not_retry_or_reopen(self):
        start = self.assign()
        runner = Mock(side_effect=subprocess.TimeoutExpired(["stand-in"], 11))
        with self.assertRaises(subprocess.TimeoutExpired):
            self.launch(start["revision"], runner)
        stopped = self.current()
        self.assertEqual(stopped["state"], "failed")
        self.assertEqual(stopped["failed"]["notes"], "TimeoutExpired")
        self.assertEqual(self.assign(), stopped)
        with self.assertRaises(ValueError):
            self.launch(stopped["revision"], runner)
        runner.assert_called_once()
        self.assertNotIn("returned", stopped)

    def test_runner_failure_retains_only_error_type(self):
        runner = Mock(side_effect=subprocess.CalledProcessError(1, ["stand-in"], stderr="untrusted output"))
        with self.assertRaises(subprocess.CalledProcessError):
            self.launch(self.assign()["revision"], runner)
        self.assertEqual(self.current()["failed"]["notes"], "CalledProcessError")
        self.assertNotIn("untrusted output", json.dumps(self.events()))
        runner.assert_called_once()

    def test_malformed_and_out_of_scope_responses(self):
        payloads = ("not json", "null", "{}", '["test"]', '{"notes":"bad","files":[{}]}',
                    '{"notes":"empty","files":[]}', '{"notes":"bad","files":[1]}',
                    '{"notes":"bad","files":["notes.txt"]}', '{"notes":42,"files":["game/scene.json"]}')
        for i, data in enumerate(payloads):
            with self.subTest(response=data):
                self.job = "UI-" + str(i)
                start = self.assign()
                runner = self.runner(data)
                with self.assertRaises(ValueError):
                    self.launch(start["revision"], runner)
                runner.assert_called_once()
                self.assertEqual(self.current()["state"], "failed")
                self.assertNotIn("returned", self.current())

    def test_replay_rejects_changed_or_partial_journal(self):
        self.submit()
        path = self.root / "Work/agents.jsonl"
        raw = path.read_bytes()
        for damaged in (raw[:-1], raw.replace(b"UI-1", b"UI-2", 1), raw + raw.splitlines(keepends=True)[0]):
            with self.subTest(length=len(damaged)), self.assertRaises(ValueError):
                path.write_bytes(damaged)
                self.current()
        path.write_bytes(raw)
        self.assertEqual(self.current()["state"], "returned")
