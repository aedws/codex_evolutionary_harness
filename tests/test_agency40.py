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
from regress import renamed


def register(studies, level):
    rows = {}
    for i, (name, study) in enumerate(studies.items()):
        rows[name] = dict(project=name, source=f"s{i}", ancestry=f"a{i}", fixture=f"f{i}",
                          domain=f"d{i//2}", eligible=True, available=True, passed=True,
                          shared=False, holdout=bool(i % 2), proposer="planner",
                          implementer=f"dev-{i}", evaluator="judge",
                          design=study["hashes"]["frozen.json"])
    return dict(level=level, projects=rows, cause="synthetic", applicability="test",
                exclusions="real users", counterexamples="shared data",
                removedAssumptions="local names", uncertainty="unverified identities")


class Agency40(unittest.TestCase):
    def setUp(self):
        self.d = a.decode((ROOT / "Wiki/studies.json").read_bytes())
        self.p = a.decode((ROOT / "promotion/studies.json").read_bytes())
        self.names = list(self.p["studies"])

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
