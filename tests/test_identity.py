"""Installation identity and trust boundary regression tests for the 2.0 CLI."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "ops")]
import identity
import seed


class InstallationIdentity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        _, payload, self.receipt = seed.load_seed()
        self.combined = seed.with_delivery(payload)
        self.reviewed = identity.release(self.combined, self.receipt)
        self.anchor = self.root / ".harness-release.json"
        self.original = self.root / ".harness-seed.json"
        for name, data in self.combined.items():
            path = self.root / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(data)
        self.original.write_bytes(seed.encoded(self.receipt))
        self.anchor.write_bytes(seed.encoded(self.reviewed))

    def reject(self):
        self.assertRaises(ValueError, identity.inventory, self.root)

    def rewrite_layer(self, name):
        """Simulate a changed tool and a locally regenerated matching checksum list."""
        copy = dict(self.combined)
        copy[name] += b"\n# local change\n"
        index = name.split("/")[0] + "/files.json"
        pins = json.loads(copy[index])
        pins[name] = sha256(copy[name]).hexdigest()
        copy[index] = seed.encoded(pins)
        for key in (name, index):
            (self.root / key).write_bytes(copy[key])
        return copy

    def test_release_matches_full_installed_inventory_and_is_deterministic(self):
        self.assertEqual(identity.release(dict(reversed(self.combined.items())), self.receipt), self.reviewed)
        actual = identity.inventory(self.root)
        self.assertEqual(actual, self.reviewed)
        self.assertEqual((actual["edition"], actual["seed_version"]), ("2.0", "0.7.0"))
        self.assertEqual(actual["seed"]["files"], 39)
        for name in ("ops", "delivery"):
            layer = actual[name]
            self.assertEqual(layer["files"], sum(k.startswith("." + name + "/") for k in self.combined))
            self.assertRegex(layer["sha256"], "^[0-9a-f]{64}$")
        self.assertEqual(self.original.read_bytes(), seed.encoded(self.receipt))
        self.assertEqual(self.anchor.read_bytes(), seed.encoded(self.reviewed))

    def test_project_inputs_are_not_installation_guidance(self):
        for name in ("game.py", "Build/demo.bin", "Work/project.json", "Wiki/index.html", "README.md"):
            path = self.root / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(b"first")
        self.assertEqual(identity.inventory(self.root), self.reviewed)
        (self.root / "game.py").write_bytes(b"updated")
        self.assertEqual(identity.inventory(self.root), self.reviewed)

    def test_instructions_and_implementation_are_protected(self):
        guides = {"AGENTS.md", "BOOTSTRAP_PROMPT.md", ".ops/README.md", ".delivery/README.md"}
        self.assertEqual(set(self.reviewed["instructions"]), guides)
        for name in sorted(guides | {"harness.py", ".ops/flow.py", ".delivery/delivery.py"}):
            with self.subTest(name=name):
                path = self.root / name
                path.write_bytes(self.combined[name] + b"\n")
                self.reject()
                path.write_bytes(self.combined[name])
        self.assertEqual(identity.inventory(self.root), self.reviewed)

    def test_rewritten_seed_receipt_cannot_redefine_seed(self):
        key = "AGENTS.md"
        combined = dict(self.combined)
        combined[key] = b"different project permissions"
        forged = json.loads(self.original.read_bytes())
        forged["files"][key] = sha256(combined[key]).hexdigest()
        (self.root / key).write_bytes(combined[key])
        self.original.write_bytes(seed.encoded(forged))
        self.assertRaises(ValueError, identity.release, combined, forged)
        self.reject()
        self.original.write_bytes(seed.encoded(self.receipt))
        (self.root / key).write_bytes(self.combined[key])
        self.original.write_bytes(self.original.read_bytes() + b" ")
        self.reject()

    def test_exact_extension_trees_and_raw_indexes(self):
        for folder in (".ops", ".delivery"):
            with self.subTest(layer=folder):
                base = self.root / folder
                extra = base / "unlisted.py"
                extra.write_bytes(b"")
                self.reject()
                extra.unlink()
                for file in ("README.md", "files.json"):
                    path = base / file
                    path.unlink()
                    self.reject()
                    path.write_bytes(self.combined[folder + "/" + file])
                index = base / "files.json"
                original = index.read_bytes()
                for altered in (original + b" ", b"{}", b'{"../game.py":"test"}', b'{"a":1,"a":2}'):
                    index.write_bytes(altered)
                    self.reject()
                index.write_bytes(original)
        self.assertEqual(identity.inventory(self.root), self.reviewed)

    def test_rewritten_extension_self_hash_still_conflicts_with_release(self):
        for name in (".ops/flow.py", ".delivery/delivery.py"):
            with self.subTest(name=name):
                modified = self.rewrite_layer(name)
                self.assertNotEqual(identity.release(modified, self.receipt), self.reviewed)
                self.reject()
                for key in (name, name.split("/")[0] + "/files.json"):
                    (self.root / key).write_bytes(self.combined[key])

    def test_missing_or_ambiguous_release_and_pending_install_fail(self):
        original = self.anchor.read_bytes()
        self.anchor.unlink()
        self.reject()
        for changed in (b"[]", b"{}", original.replace(b'"2.0"', b'"9.0"', 1),
                        b'{"edition":"2.0",' + original[1:]):
            self.anchor.write_bytes(changed)
            self.reject()
        self.anchor.write_bytes(original)
        (self.root / ".harness-seed.pending.json").write_bytes(b"{}")
        self.reject()

    def test_rewritten_local_anchor_must_not_match_reviewed_policy(self):
        # A valid but different bundle is distinguishable only with the prior policy pin.
        updated = self.rewrite_layer(".ops/README.md")
        self.anchor.write_bytes(seed.encoded(identity.release(updated, self.receipt)))
        current = identity.inventory(self.root)
        self.assertEqual(current["seed"], self.reviewed["seed"])
        self.assertEqual(current["delivery"], self.reviewed["delivery"])
        self.assertNotEqual(current["ops"]["sha256"], self.reviewed["ops"]["sha256"])
        self.assertNotEqual(current["instructions"], self.reviewed["instructions"])
        self.assertNotEqual(current["sha256"], self.reviewed["sha256"])
