"""End to end tests with isolated project inputs and deliberate mutations."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"ops"))
import flow
import records
import start
import views


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=r=Path(tmp.name)
        for folder in ("Wiki","Build",".delivery"):
            (r/folder).mkdir()
        self.code=r/"Build/app.txt"
        self.code.write_bytes(b"demo")
        self.checker=r/"check.py"
        self.checker.write_text("""from pathlib import Path
if Path("fail").exists():raise ValueError("fixture")
if Path("drift").exists():Path("Build/app.txt").write_bytes(b"changed in process")
print('ACTUAL_OK')
""")
        (r/"Wiki/index.html").write_text('<link rel="stylesheet" href="common.css"><details><summary>About</summary></details><a href="objects.html#MOD">detail</a><a href="objects.html#node-map">Map</a><p data-claim="human">사람의 수락 여부는 별도로 확인합니다.</p><p data-claim="distribution">이 검사의 범위는 로컬 인도까지입니다.</p>',encoding="utf8")
        (r/"Wiki/common.css").write_bytes((ROOT/"standards/common.css").read_bytes())
        start.create(r,"TESTAPP","Game","Play","check.py","ACTUAL_OK",["Build/app.txt"])
        self.file=r/"Work/project.json"
        self.plan=flow.load_plan(r)
        self.rule=flow.contract(r,self.plan)
        (r/"Work/policy.json").write_bytes(records.canonical(self.rule))

    def write_plan(self):
        self.file.write_text(json.dumps(self.plan))

    def test_verified_no_human_or_release(self):
        self.assertEqual(flow.execute(self.root),flow.verify(self.root))
        state=flow.verify(self.root)
        self.assertEqual(len(state["claims"]),6)
        self.assertEqual(state["claims"]["REL"]["delivery"],"local_only")
        self.assertEqual(state["claims"]["REL"]["acceptance"],"pending")
        self.assertIn("Wiki/objects.html#MOD",views.answer(self.plan,state,"MOD",True))
        self.assertRaises(ValueError,views.answer,self.plan,state,"not-a-match")

    def test_history_replay(self):
        state=flow.execute(self.root)
        replay=flow.materialize(self.root,self.plan,self.rule,flow.target(self.root,self.plan,self.rule),records.read(self.root,"runs"))
        self.assertEqual(views.render(self.plan,state),views.render(self.plan,replay))

    def test_no_fake_status(self):
        self.plan["objects"][0]["verified"]=True
        self.write_plan()
        self.assertRaises(ValueError,flow.load_plan,self.root)

    def test_unknown_relation(self):
        self.plan["relations"][0][0]="MISSING"
        self.write_plan()
        self.assertRaises(ValueError,flow.load_plan,self.root)

    def test_missing_selection(self):
        self.plan["checks"]={}
        self.write_plan()
        self.assertRaises(ValueError,flow.load_plan,self.root)

    def test_verify_noop_substitution(self):
        self.checker.write_text("print('ACTUAL_OK')")
        self.assertRaisesRegex(ValueError,"Policy changed",flow.execute,self.root)

    def test_policy_change(self):
        self.plan["objects"][0]["criteria"]="easier"
        self.write_plan()
        self.assertRaises(ValueError,flow.execute,self.root)

    def test_active_fails_and_history_retained(self):
        first=flow.execute(self.root)
        (self.root/"fail").touch()
        self.assertRaises(ValueError,flow.execute,self.root)
        self.assertRaisesRegex(ValueError,"failed",flow.verify,self.root)
        history=records.read(self.root,"runs")
        self.assertEqual(history[1]["hash"],first["head"])
        self.assertEqual(flow.reduce_events(history[:3],first["snapshot"],self.plan["checks"])[0],"running")
        self.assertEqual(flow.reduce_events([history[1]],first["snapshot"],self.plan["checks"])[0],"conflicted")
        self.assertEqual(flow.reduce_events([],first["snapshot"],self.plan["checks"])[0],"unverified")

    def test_manual_projection(self):
        flow.execute(self.root)
        page=self.root/"Wiki/objects.html"
        page.write_bytes(b"trusted")
        self.assertRaisesRegex(ValueError,"projection",flow.verify,self.root)
        self.assertRaisesRegex(ValueError,"diff",flow.execute,self.root)
        self.assertEqual(page.read_bytes(),b"trusted")

    def test_ledger_tampering(self):
        flow.execute(self.root)
        path=self.root/"Work/runs.jsonl"
        path.write_bytes(path.read_bytes().replace(b"ACTUAL_OK",b"FORGED_OK"))
        self.assertRaises(ValueError,flow.verify,self.root)

    def test_changed_input(self):
        flow.execute(self.root)
        self.code.write_bytes(b"change")
        self.assertRaisesRegex(ValueError,"stale",flow.verify,self.root)

    def test_new_dependency(self):
        flow.execute(self.root)
        (self.root/"Build/new.txt").write_bytes(b"unknown")
        self.assertRaisesRegex(ValueError,"stale",flow.verify,self.root)

    def test_inflight_drift(self):
        (self.root/"drift").touch()
        self.assertRaisesRegex(ValueError,"changed during",flow.execute,self.root)

    def test_author_text_cannot_certify(self):
        flow.execute(self.root)
        (self.root/"Wiki/index.html").write_text("passed")
        self.assertRaisesRegex(ValueError,"stale",flow.verify,self.root)
