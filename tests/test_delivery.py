import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

SEED = Path(__file__).resolve().parents[1] / "scripts/seed.py"


class Delivery(unittest.TestCase):
    def run_cli(self, *args, bad=False):
        result = subprocess.run([sys.executable, "-X", "utf8", "-B", *map(str,args)],
                                cwd=self.root, capture_output=True, encoding="utf8")
        self.assertEqual(result.returncode != 0, bad, result.stdout + result.stderr)
        if bad:
            self.assertTrue("BLOCKED" in result.stderr or '"outcome": "error"' in result.stdout,
                            result.stderr)
        return result.stdout

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.cli = self.root / ".delivery/delivery.py"
        self.run_cli(SEED, "init", "--target", self.root)
        self.run_cli(self.cli, "prepare")
        self.page = self.root / "Wiki/index.html"
        self.app = self.root / "Build/example.txt"
        self.app.parent.mkdir()
        self.app.write_bytes(b"sample")
        self.html = self.page.read_text("utf8").replace("REPLACE_BEFORE_DELIVERY", "Example product")
        self.page.write_text(self.html, encoding="utf8")
        (self.root/"sample.py").write_text("from pathlib import Path\nassert Path('Build/example.txt').read_bytes()==b'sample'\nprint('SAMPLE_OK')\n")
        self.run_cli(".ops/start.py","EXAMPLE","Sample","Sample inspection","sample.py","SAMPLE_OK","Build/example.txt")
        self.run_cli(".ops/flow.py","bootstrap","exercise")
        from test_joint import fixture_review
        fixture_review(self.root)
        rule=json.loads(self.run_cli(".ops/flow.py","plan"))
        self.run_cli(".ops/flow.py","seal",rule["digest"])
        self.run_cli(".ops/flow.py","run")

    def test_distinct_inventory(self):
        self.assertIn("unchanged", self.run_cli(SEED,"init","--target",self.root))
        receipt = json.loads((self.root/".harness-seed.json").read_bytes())
        self.assertEqual(len(receipt["files"]),39)
        self.run_cli(SEED,"pack","--out","seed.zip")
        with zipfile.ZipFile(self.root/"seed.zip") as z:
            self.assertIn(b"REPLACE_BEFORE_DELIVERY", z.read("Wiki/index.html"))
            self.assertEqual(z.read("Wiki/vstock.css"), (self.root/"Wiki/vstock.css").read_bytes())
            self.assertEqual(z.read(".delivery/delivery.py"),self.cli.read_bytes())
            self.assertEqual(z.read(".harness-seed.json"),(self.root/".harness-seed.json").read_bytes())

    def test_round_trip(self):
        out = self.run_cli(self.cli,"package")
        self.assertEqual(out,self.run_cli(self.cli,"check"))
        self.assertEqual(out,self.run_cli(self.cli,"package"))
        with zipfile.ZipFile(self.root/"Result.zip") as z:
            self.assertEqual(z.read("Wiki/index.html"),self.page.read_bytes())
            self.assertEqual(z.read("Build/example.txt"),b"sample")
            self.assertEqual(json.loads(z.read("delivery.json"))["human"],"pending")

    def test_debug_excluded(self):
        debug = self.app.parent / "Example_BurstDebugInformation_DoNotShip"
        debug.mkdir()
        (debug / "symbols").write_bytes(b"debug")
        self.run_cli(self.cli,"package")
        with zipfile.ZipFile(self.root/"Result.zip") as z:
            self.assertFalse(any("DoNotShip" in name for name in z.namelist()))

    def test_wiki_required(self):
        self.page.unlink()
        self.run_cli(self.cli,"package",bad=True)
        self.run_cli(self.cli,"prepare")
        self.run_cli(self.cli,"package",bad=True)

    def test_vstock_required(self):
        (self.root/"Wiki/vstock.css").write_text("body{}")
        self.run_cli(self.cli,"package",bad=True)

    def test_broken_reference(self):
        self.page.write_text(self.html+"<img SRC=lost.gif>",encoding="utf8")
        self.run_cli(self.cli,"package",bad=True)

    def test_product_drift(self):
        self.run_cli(self.cli,"package")
        self.app.write_bytes(b"changed")
        self.run_cli(self.cli,"check",bad=True)
        self.run_cli(self.cli,"package",bad=True)

    def test_tampered_zip(self):
        self.run_cli(self.cli,"package")
        with zipfile.ZipFile(self.root/"Result.zip","a") as z:
            z.writestr("extra","unexpected")
        self.run_cli(self.cli,"check",bad=True)

    def test_profile_edit(self):
        (self.root/".delivery/ui.json").write_bytes(b"{}")
        self.run_cli(self.cli,"package",bad=True)
        self.run_cli(SEED,"init","--target",self.root,bad=True)

    def test_path_boundary(self):
        self.run_cli(self.cli,"package","../bad.zip",bad=True)
