"""Isolated host controls. No direct owner answers or release decisions."""
import ast
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"journey"))
import host


class Terminal(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.parent=Path(temp.name).resolve()
        self.home=self.parent/"vault"
        for name in ("one","two"):
            d=self.parent/name/"Work"
            d.mkdir(parents=True)
            for key in ("project","review","policy"):
                (d/(key+".json")).write_text('{"id":"same"}',encoding="utf8")
            self.access=dict(role="local",mode="loopback_read_only",source="exercise:isolated-offline")
            (d/"access.json").write_bytes(host.canonical(self.access))
        # The unit fixture isolates the terminal. Real installations are tested separately.
        self.enterContext(patch.object(host,"installed",return_value=None))
        self.prompt=self.enterContext(patch.object(host.Session,"_prompt",return_value="n"))

    def session(self,name="one"):
        return host.Session(self.parent/name,self.home)

    def route(self,kind="permission",project="one",scope="read",**kw):
        result=self.session(project).question(kind,"item",scope,"inspect","선택",**kw)
        self.assertFalse(any(result[k] for k in ("adopt","accept","execute")))
        return result

    def test_reopen_change_revoke_expiry(self):
        self.assertTrue(self.route()["ask"])
        self.assertEqual(self.route()["answer"],"n")
        self.assertEqual(self.prompt.call_count,1)
        self.prompt.return_value="y"
        self.assertTrue(self.route(forget=True)["ask"])
        self.assertEqual(self.route()["answer"],"y")
        self.assertEqual(self.prompt.call_count,2)
        self.assertTrue(self.route(project="two")["ask"])
        self.assertTrue(self.route(scope="other")["ask"])
        with patch.object(host.time,"time_ns",return_value=host.time.time_ns()+86401*10**9):
            self.assertTrue(self.route()["ask"])
        self.assertTrue(self.route()["ask"])  # clock moved back
        (self.parent/"one/Work/access.json").write_text("{}",encoding="utf8")
        with self.assertRaises(ValueError):
            self.route()

    def test_owner_reference_is_part_of_the_revision(self):
        self.route()
        d=self.parent/"one/Work"
        (d/"access.json").write_bytes(host.canonical(dict(self.access,source="owner:Work/owner.json")))
        for ref in ("first","replacement"):
            decision=dict(role="local",mode="loopback_read_only",project="same",reference=ref)
            (d/"owner.json").write_bytes(host.canonical(decision))
            self.assertTrue(self.route()["ask"])
            self.assertFalse(self.route()["ask"])
        (d/"owner.json").write_bytes(host.canonical(dict(decision,project="different")))
        with self.assertRaises(ValueError):
            self.route()
        self.assertEqual(self.prompt.call_count,3)

    def test_conflict_tamper_gate_and_external(self):
        self.route()
        key,path,rows=self.session()._load()
        q=rows[0]["request"]
        rows.append(dict(rows[0],answer="y",binding=host.identity([q,"y"])))
        host.atomic(path,host.canonical(dict(rows=rows,mac=host.mac(key,rows))))
        self.assertEqual(self.route()["state"],"conflict")
        stored=path.read_bytes()
        for _ in range(2):
            self.assertTrue(self.route("external")["ask"])
        for k in ("acceptance","understanding"):
            with patch.object(host.Session,"_gate") as gate:
                self.assertEqual(self.route(k)["state"],"dedicated_gate")
                gate.assert_called_once()
        self.assertEqual(stored,path.read_bytes())
        self.assertEqual(self.prompt.call_count,4)
        changed=json.loads(stored)
        changed["rows"][0]["answer"]="y"
        host.atomic(path,host.canonical(changed))
        with self.assertRaises(ValueError):
            self.route()
        self.assertEqual(self.prompt.call_count,4)

    def test_closed_surface(self):
        with self.assertRaises(ValueError):
            host.Session(self.parent/"one",self.parent/"one/facts")
        tree=ast.parse(Path(host.__file__).read_bytes())
        prompts=[n for n in ast.walk(tree) if isinstance(n,ast.Call)
                 and isinstance(n.func,ast.Name) and n.func.id=="input"]
        self.assertEqual(len(prompts),1)
        self.assertTrue(any(isinstance(f,ast.FunctionDef) and f.name=="_prompt"
                            and prompts[0] in ast.walk(f) for f in ast.walk(tree)))
