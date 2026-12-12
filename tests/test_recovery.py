"""Exercise durable failure semantics and deterministic restoration in real subprocesses."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
import test_flow as fixture

flow,records=fixture.flow,fixture.records


class Recovery(unittest.TestCase):
    def setUp(self):
        fixture.Workflow.setUp(self)
        self.state=flow.execute(self.root)
        self.page=self.root/"Wiki/objects.html"
        self.receipt=self.root/"Work/projection.json"
        self.head=self.state["head"]

    def test_interrupted_runner_releases_real_lock(self):
        # Use a real process death exactly after the start was durably written, before the verifier starts.
        script="""import sys,os,pathlib
sys.path.insert(0,sys.argv[1])
import flow
def stop(*args,**kwargs):os._exit(71)
flow.subprocess.run=stop
flow.execute(pathlib.Path.cwd())
"""
        result=subprocess.run([sys.executable,"-B","-c",script,str(flow.HERE)],cwd=self.root,timeout=15)
        self.assertEqual(result.returncode,71)
        events=records.read(self.root,"runs")
        self.assertEqual(events[-1]["kind"],"started")
        self.assertRaisesRegex(ValueError,"running",flow.verify,self.root)
        self.assertRaises(ValueError,flow.close_interrupted,self.root,self.head)
        flow.close_interrupted(self.root,events[-1]["hash"])
        self.assertRaisesRegex(ValueError,"failed",flow.verify,self.root)
        self.assertRaises(ValueError,flow.close_interrupted,self.root,events[-1]["hash"])
        retried=flow.execute(self.root)
        self.assertEqual(retried["status"],"verified")
        self.assertEqual(records.read(self.root,"runs")[:3],events)

    def test_active_writer_is_never_recovered(self):
        with records.exclusive(self.root,"execution"):
            self.assertRaises(FileExistsError,flow.close_interrupted,self.root,self.head)
            self.assertRaises(FileExistsError,flow.repair,self.root,self.head)

    def test_preserve_both_damaged_files(self):
        originals=[p.read_bytes() for p in [self.page,self.receipt]]
        self.page.write_bytes(b"hand edit")
        self.receipt.write_bytes(b"broken receipt")
        self.assertRaises(ValueError,flow.verify,self.root)
        result=flow.repair(self.root,self.head)
        self.assertEqual([p.read_bytes() for p in [self.page,self.receipt]],originals)
        self.assertEqual(len(result["preserved"]),2)
        self.assertEqual({p.read_bytes() for p in (self.root/"Work/recovery").iterdir()},
                         {b"hand edit",b"broken receipt"})
        self.assertEqual(flow.repair(self.root,self.head)["preserved"],{})
        self.assertEqual(len(records.read(self.root,"repairs")),1)

    def test_stale_target_refuses_repair(self):
        self.code.write_bytes(b"changed")
        self.page.write_bytes(b"guard")
        self.assertRaises(ValueError,flow.repair,self.root,self.head)
        self.assertEqual(self.page.read_bytes(),b"guard")

    def test_receipt_missing(self):
        self.receipt.unlink()
        self.assertRaises(ValueError,flow.repair,self.root,"0"*64)
        self.assertEqual(flow.repair(self.root,self.head)["preserved"],{"projection.json":"missing"})

    def test_marker_substring_never_counts(self):
        self.assertFalse(flow.matched("OK","NOT_OK"))
        self.assertFalse(flow.matched("OK","OKAY"))
        self.assertTrue(flow.matched("OK","OK 123"))

    def test_concurrent_optimistic_append(self):
        self.assertRaises(ValueError,records.append,self.root,"runs","started",{},0)

    def test_rehashed_inventory_fails_target_binding(self):
        path=self.root/"Work/runs.jsonl"
        events=records.read(self.root,"runs")
        events[0]["data"]["inputs"]={}
        previous=None
        for e in events:
            e["previous"]=previous
            del e["hash"]
            previous=e["hash"]=records.identity(e)
        path.write_bytes(b"".join(records.canonical(e)+b"\n" for e in events))
        self.assertRaisesRegex(ValueError,"target record mismatch",flow.verify,self.root)

    def test_incomplete_event_blocks_recovery(self):
        with (self.root/"Work/runs.jsonl").open("ab") as stream:
            stream.write(b'{"unfinished"')
        self.assertRaisesRegex(ValueError,"Incomplete journal",flow.repair,self.root,self.head)

    def test_invalid_anchor_in_plan(self):
        self.plan["guides"]={"MOD":"https://external.test"}
        self.file.write_text(json.dumps(self.plan))
        self.assertRaisesRegex(ValueError,"anchor",flow.load_plan,self.root)
