"""Synthetic gate controls only. No approval, adoption or external actions."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "promotion"))
import agency as a
from regress import counterexamples, renamed


def register(studies, level):
    rows = {}
    for i, (name, study) in enumerate(studies.items()):
        rows[name] = dict(project=name, source=f"s{i}", ancestry=f"a{i}", fixture=f"f{i}",
                          domain=f"d{i//2}", eligible=True, available=True, passed=True,
                          shared=False, holdout=bool(i % 2),
                          proposer="planner" if i < 2 else f"planner-{i//2}",
                          implementer=f"dev-{i}", evaluator=f"judge-{i}", reader=f"reader-{i}",
                          design=study["hashes"]["frozen.json"])
    return dict(level=level, projects=rows, cause="synthetic", applicability="test",
                exclusions="real users", counterexamples="shared data",
                removedAssumptions="local names", uncertainty="unverified identities")


class Agency40(unittest.TestCase):
    def setUp(self):
        self.d, self.p = a.archive35()
        self.names = list(self.p["studies"])

    def test_frozen_archive_only(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(a, "ROOT", Path(tmp)):
            for folder in ("promotion", "Wiki"):
                (a.ROOT / folder).mkdir()
                original = (ROOT / folder / "studies35.json").read_bytes()
                for name in ("studies.json", "studies35.json"):
                    (a.ROOT / folder / name).write_bytes(original)
            self.assertEqual(counterexamples(self.d, self.p, a.historical(), current=False), 83)
            with self.assertRaises(ValueError):
                a.replay()
            (a.ROOT / "Wiki/studies35.json").write_bytes(original + b" ")
            with self.assertRaises(ValueError):
                a.historical()

    def test_minimum(self):
        self.assertGreaterEqual(len(a.historical()), 2)
        with self.assertRaises(ValueError):
            a.evaluate(self.d, self.p)
        for n in (1, 0):
            for obj in self.d, self.p:
                obj["studies"] = {k: obj["studies"][k] for k in self.names[:n]}
            self.d["observed"] = self.d["observed"][:n]
            with self.assertRaises(ValueError):
                a.evaluate(self.d, self.p)
            with self.assertRaises(ValueError):
                a.trials_for_registry(self.d, self.p)

    def test_renamed(self):
        first, second = self.names[:2]
        files, task = renamed(self.d["studies"][first], self.p["studies"][first])
        self.assertEqual(a.scope(files, task), self.d["observed"][0])
        self.d["studies"][second] = files
        self.p["studies"][second] = task
        self.d["observed"][1] = self.d["observed"][0]
        with self.assertRaises(ValueError):
            a.trials_for_registry(self.d, self.p)

    def test_population(self):
        first, second = self.names[:2]
        studies = {k: self.p["studies"][k] for k in (first, second)}
        registry = register(studies, "domain")
        a.population(registry, studies)
        with self.assertRaises(ValueError):
            a.population(dict(registry, level="core"), studies)
        for field, value in (("project", first), ("source", "s0"), ("ancestry", "a0"),
                             ("fixture", "f0"), ("shared", True), ("passed", False),
                             ("holdout", False), ("available", False), ("eligible", False),
                             ("evaluator", "DEV_0"), ("evaluator", "planner"), ("domain", "other")):
            bad = deepcopy(registry)
            bad["projects"][second][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                a.population(bad, studies)
        registry["projects"]["failed"] = dict(registry["projects"][first], passed=False)
        with self.assertRaises(ValueError):
            a.population(registry, studies)

    def test_core(self):
        studies = {str(i): {"hashes": {"frozen.json": a.identity(i)}} for i in range(4)}
        registry = register(studies, "core")
        a.population(registry, studies)
        registry["projects"]["3"]["domain"] = "d0"
        with self.assertRaises(ValueError):
            a.population(registry, studies)

    def test_core_separation_and_census(self):
        studies = {str(i): {"hashes": {"frozen.json": a.identity(i)}} for i in range(6)}
        registry = register(studies, "core")
        a.population(registry, studies)
        for key, value in (("reader", "READ_ER-0"), ("evaluator", "Judge_0"),
                           ("implementer", "dev0"), ("proposer", "PL_ANNE-R"),
                           ("reader", "dev0"), ("reader", "judge0"), ("reader", "planner"),
                           ("evaluator", "reader0"), ("implementer", "planner"),
                           ("holdout", True), ("reader", ""), ("design", a.identity(0))):
            bad = deepcopy(registry)
            bad["projects"]["2"][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                a.population(bad, studies)
        del registry["projects"]["2"]["reader"]
        with self.assertRaises(ValueError):
            a.population(registry, studies)

    def test_core_requires_every_installation(self):
        studies = {str(i): {"hashes": {"frozen.json": a.identity(i)}} for i in range(4)}
        registry = register(studies, "core")
        reduced = {k: {} for k in list(studies)[:-1]}
        data = dict(studies=studies, integrated=reduced)
        policy = dict(data, population=registry, installation=a.identity("installation"))
        with self.assertRaises(ValueError):
            a.trials_for_registry(data, policy)

    def test_installed_binding(self):
        name = next(iter(self.p["integrated"]))
        data = self.d["integrated"][name]
        policy = self.p["integrated"][name]
        args = self.d["studies"][name], self.p["studies"][name], self.p["installation"]
        project = a.decode(data["stale/Work/project.json"])["id"]
        attempts, events = a.installed(data, policy, *args, project)
        self.assertEqual((len(attempts), len(events)), (3, 3))
        with self.assertRaises(ValueError):
            a.installed(data, policy, *args, "other")
        for phase in a.PHASES:
            files = data.copy()
            del files[phase+"/Work/runs.jsonl"]
            with self.subTest(phase=phase), self.assertRaises(ValueError):
                a.installed(files, dict(policy, hashes=a.hashes(files)), *args, project)
        for extra in ("other/Work/runs.jsonl", "failed/alt/Work/runs.jsonl"):
            files = {**data, extra: data["failed/Work/runs.jsonl"]}
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                a.installed(files, dict(policy, hashes=a.hashes(files)), *args, project)

    def test_observations_are_exact(self):
        observed = self.d["observed"]
        rounded = deepcopy(observed)
        rounded[0]["questions"] = float(rounded[0]["questions"])
        for values in (observed[:-1], observed[::-1], observed*2, rounded):
            with self.subTest(values=values), self.assertRaises(ValueError):
                a.trials_for_registry(dict(self.d, observed=values), self.p)

    def test_promotion_cannot_downgrade(self):
        old, new = a.identity("old"), a.identity("new")
        with tempfile.TemporaryDirectory() as tmp, patch.object(a, "ROOT", Path(tmp)):
            for path in ("promotion", "Wiki", "journey"):
                (a.ROOT / path).mkdir()
            (a.ROOT / "installation.json").write_text(json.dumps({"sha256": self.p["installation"]}), "utf8")
            for key, path in (("interface","journey/cli.py"), ("projection","journey/now.py")):
                raw = (ROOT / path).read_bytes()
                (a.ROOT / path).write_bytes(raw)
                self.p[key] = a.digest(raw)
            self.p["population"] = register(self.p["studies"], "project")
            self.assertEqual(len(a.evaluate(self.d, self.p)), 2)
            for n in (2, 1, 0):
                for obj in self.d, self.p:
                    obj["studies"] = {k: obj["studies"][k] for k in self.names[:n]}
                self.d["observed"] = self.d["observed"][:n]
                for level in ("domain", "core"):
                    matrix = register(self.p["studies"], level)
                    self.p["population"] = matrix
                    for path, obj in (("promotion", self.p), ("Wiki", self.d)):
                        (a.ROOT / path / "studies.json").write_text(json.dumps(obj), "utf8")
                    h = a.bundle_digest()
                    entries = {k: dict(contract=k, baseline=old, candidate=new, evidence=h,
                                       passed=True) for k in a.NAMES}
                    entries["matrix"] = a.identity(matrix)
                    with self.subTest(n=n, level=level), self.assertRaises(ValueError):
                        a.check(entries, old, new, h)
