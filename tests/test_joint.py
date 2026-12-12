"""Real installed CLI and seed core. Synthetic work orders only inside disposable test folders."""
from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"ops"))
import agent
import records

FLOW=".ops/flow.py"
DELIVER=".delivery/delivery.py"


def invoke(root,*args,blocked=False):
    p=subprocess.run([sys.executable,"-B","-X","utf8",*args],cwd=root,capture_output=True,
                     encoding="utf8",timeout=100)
    if (p.returncode!=0)!=blocked:
        raise AssertionError((args,p.returncode,p.stdout[-300:],p.stderr[-500:]))
    if blocked:
        if "BLOCKED" not in p.stderr and "error" not in p.stdout:raise AssertionError(p.stderr)
        return p.stderr+p.stdout
    return json.loads(p.stdout)


def fixture_review(root,files=("Work/review.json","Wiki/index.html"),worker="fixture-reader"):
    a=agent.assign(root,"READ-1",worker,"test","query","Test fixture",[],"Test record")
    h=agent.move(root,"READ-1","received",worker,a["revision"])
    t=agent.move(root,"READ-1","returned",worker,h["hash"],files=files,notes="Synthetic test only")
    agent.move(root,"READ-1","reviewed","main",t["hash"],notes="Synthetic test only")


@contextmanager
def modified(root,rel,fn=lambda b:b+b"\n"):
    path=root/rel
    raw=path.read_bytes()
    try:
        path.write_bytes(fn(raw))
        yield
    finally:path.write_bytes(raw)


class Joined(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root=root=Path(tmp.name)/"port"
        subprocess.run([sys.executable,"-B","-X","utf8","scripts/example.py",str(root)],
                        cwd=ROOT,check=True,capture_output=True)
        invoke(root,FLOW,"bootstrap","exercise")
        fixture_review(root)
        invoke(root,FLOW,"seal",invoke(root,FLOW,"plan")["digest"])
        cls.passed=invoke(root,FLOW,"run")
        invoke(root,DELIVER,"package","Example.zip")

    def test_joint_receipt(self):
        v=invoke(self.root,FLOW,"ready")
        self.assertEqual([v[k] for k in ("bootstrap","review","verification","human","scope","delivery")],
                         ["bootstrap_ready","reviewed","verified","pending","exercise","eligible_local"])
        with zipfile.ZipFile(self.root/"Example.zip") as z:
            self.assertEqual(json.loads(z.read("delivery.json"))["joint"],self.passed["joint"])

    def test_original_tool_runs_and_replays(self):
        b=invoke(self.root,"bootstrap.py","--binding",".local/bootstrap-binding.json")
        self.assertEqual(b["event_head"],self.passed["joint"]["bootstrap"]["head"])
        self.assertEqual(invoke(self.root,FLOW,"bootstrap")["bootstrap"]["head"],b["event_head"])

    def test_seed_instruction_drift(self):
        with modified(self.root,"AGENTS.md"):
            invoke(self.root,FLOW,"inventory",blocked=True)
            invoke(self.root,DELIVER,"package","Bad.zip",blocked=True)
            self.assertFalse((self.root/"Bad.zip").exists())

    def test_missing_binding(self):
        with modified(self.root,".local/bootstrap-binding.json",lambda _:b'{}'):
            invoke(self.root,FLOW,"check",blocked=True)
            invoke(self.root,DELIVER,"check","Example.zip",blocked=True)

    def test_hidden_role_change(self):
        with modified(self.root,"docs/wiki/roles/local/index.html"):
            invoke(self.root,FLOW,"check",blocked=True)

    def test_owner_change(self):
        with modified(self.root,"Work/access.json",lambda b:b.replace(b"local",b"other")):
            invoke(self.root,FLOW,"bootstrap","exercise",blocked=True)
            invoke(self.root,FLOW,"check",blocked=True)

    def test_cannot_remove_all_jobs(self):
        def empty(data):return records.canonical(dict(json.loads(data),required_jobs=[]))
        with modified(self.root,"Work/project.json",empty):
            self.assertIn("Independent review",invoke(self.root,FLOW,"plan",blocked=True))

    def test_disallow_reusing_review_after_source_change(self):
        with modified(self.root,"Build/port.py"):
            self.assertIn("Review snapshot stale",invoke(self.root,FLOW,"plan",blocked=True))

    def test_unrelated_review_does_not_authorize(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"note").write_bytes(b"other")
            fixture_review(root,["note"])
            from readiness import reviewed
            with self.assertRaisesRegex(ValueError,"separate reader"):
                reviewed(agent.jobs(root)[0],{"required_jobs":["READ-1"]},{"review":"hash"})

    def test_missing_access_blocks_before_plan(self):
        with modified(self.root,"Work/access.json",lambda _:b'{}'):
            invoke(self.root,FLOW,"plan",blocked=True)

    def test_both_views_agree(self):
        obj=json.loads((self.root/"Work/project.json").read_bytes())["objects"]
        legacy=json.loads((self.root/".local/bootstrap-binding.json").read_bytes())
        self.assertEqual({o["id"] for o in obj},{o["id"] for o in legacy["object_views"]})
        self.assertEqual(len(legacy["categories"]),9)
        self.assertEqual(len(legacy["documents"]),11)
        self.assertEqual(len(legacy["relations"]),5)

    def test_profile_may_not_be_downgraded(self):
        with modified(self.root,"Work/project.json",lambda b:b.replace(b'"game"',b'"harness"')):
            invoke(self.root,FLOW,"plan",blocked=True)

    def test_owner_record_is_pinned_not_human_acceptance(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"isolated"
            subprocess.run([sys.executable,"-B","scripts/example.py",str(root)],
                           cwd=ROOT,check=True,capture_output=True)
            access=dict(mode="loopback_read_only",role="local")
            owner=root/"Work/owner.json"
            owner.write_bytes(records.canonical(dict(access,project="PORT",reference="synthetic test only")))
            (root/"Work/access.json").write_bytes(records.canonical(dict(access,source="owner:Work/owner.json")))
            original=invoke(root,FLOW,"bootstrap")
            self.assertEqual(original["bootstrap"]["scope"],"owner_recorded")
            invoke(root,FLOW,"bootstrap","exercise",blocked=True)
            with modified(root,"Work/owner.json"):
                invoke(root,FLOW,"plan",blocked=True)
            self.assertEqual(invoke(root,"bootstrap.py","--binding",".local/bootstrap-binding.json")["human_acceptance"],"human_pending")

    def test_writer_cannot_review_own_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            agent.assign(root,"BUILD","writer","development","change","Test change",["Build"],"Test record")
            (root/"Wiki").mkdir()
            (root/"Wiki/index.html").write_bytes(b"example")
            (root/"Work/review.json").write_bytes(b"test")
            fixture_review(root,worker="writer")
            from readiness import reviewed
            with self.assertRaisesRegex(ValueError,"separate reader"):
                reviewed(agent.jobs(root)[0],{"required_jobs":["READ-1"]},{"review":records.digest(b"test")})

    def test_distributor_refuses_changed_extension(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for folder in ("scripts","ops","seed","standards"):
                shutil.copytree(ROOT/folder,root/folder)
            for name in ("installation.json","seed-manifest.json"):
                shutil.copyfile(ROOT/name,root/name)
            invoke(root,"scripts/seed.py","check")
            with modified(root,"ops/node-map.css"):
                invoke(root,"scripts/seed.py","check",blocked=True)
                invoke(root,"scripts/seed.py","pack","--out","rejected.zip",blocked=True)
                self.assertFalse((root/"rejected.zip").exists())
