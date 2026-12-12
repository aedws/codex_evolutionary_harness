"""Actual Ed25519 keys in a disposable local test directory. No user credentials."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import unittest
import zipfile

import test_flow as fixture
sys.path.insert(0,str(fixture.ROOT/"standards"))
import delivery
import attest


class Attestation(unittest.TestCase):
    def setUp(self):
        fixture.Workflow.setUp(self)
        fixture.flow.execute(self.root)
        self.output=self.root/"Demo.zip"
        delivery.deliver(self.root,self.output.name,write=True)
        self.projection=self.root/"Work/projection.json"
        self.statement=attest.prepare(self.output,self.projection,"A1")
        self.folder=self.root/"proof"
        self.folder.mkdir()
        (self.folder/"statement.json").write_bytes(self.statement)
        self.public=self.root/"trusted.json"
        self.keys={}
        for role in attest.ROLES:
            path=self.root/role
            attest.run(["-q","-t","ed25519","-N","","-C","fixture","-f",path],b"")
            self.keys[role]=" ".join(Path(str(path)+".pub").read_text().split()[:2])
            (self.folder/(role+".sig")).write_bytes(attest.signature(role,path,self.statement))
        self.public.write_bytes(attest.encode(self.keys))
        self.pin=attest.sha(self.public.read_bytes())

    def verify(self,version="A1",project="TESTAPP"):
        return attest.verify(self.output,self.folder,self.public,self.pin,project,version)

    def test_distinct_signers_and_new_destination(self):
        proof,payload=self.verify()
        self.assertEqual(proof["human"],"pending")
        destination=self.root/"recover"
        attest.restore(payload,destination)
        self.assertEqual((destination/"Build/app.txt").read_bytes(),self.code.read_bytes())
        self.assertRaises(ValueError,attest.restore,payload,destination)

    def test_wrong_version_or_scope(self):
        self.assertRaises(ValueError,self.verify,"A2")
        self.assertRaises(ValueError,self.verify,"A1","OTHER")

    def test_untrusted_operator(self):
        path=self.root/"intruder"
        attest.run(["-q","-t","ed25519","-N","","-C","fixture","-f",path],b"")
        (self.folder/"reviewer.sig").write_bytes(attest.signature("reviewer",path,self.statement))
        self.assertRaises(ValueError,self.verify)

    def test_tampered_zip(self):
        with zipfile.ZipFile(self.output,"a") as z:z.writestr("Build/extra",b"late edit")
        self.assertRaises(ValueError,self.verify)
        self.assertRaises(ValueError,attest.prepare,self.output,self.projection,"A1")

    def test_wrong_signing_purpose(self):
        (self.folder/"reviewer.sig").write_bytes(attest.signature("builder",self.root/"reviewer",self.statement))
        self.assertRaises(ValueError,self.verify)

    def test_swapped_public_file(self):
        self.public.write_text("{}")
        self.assertRaisesRegex(ValueError,"fingerprint",self.verify)

    def test_same_key_two_roles(self):
        self.keys["reviewer"]=self.keys["builder"]
        self.public.write_bytes(attest.encode(self.keys))
        self.pin=attest.sha(self.public.read_bytes())
        self.assertRaisesRegex(ValueError,"Distinct",self.verify)

    def test_modified_observation(self):
        m=json.loads(self.statement)
        m["seq"]+=1
        (self.folder/"statement.json").write_bytes(attest.encode(m))
        self.assertRaises(ValueError,self.verify)

    def test_missing_signature(self):
        (self.folder/"builder.sig").unlink()
        self.assertRaises(ValueError,self.verify)

    def test_invalid_path(self):
        for name in ["../other","Build/../../other",r"Wiki\skip","Wiki/CON","Build/extra:ads"]:
            self.assertRaises(ValueError,attest.safe_entry,name)
