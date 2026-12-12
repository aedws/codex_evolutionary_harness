"""Installation identity for the local CLI.

Project source, product and work records belong to the project's input snapshot.
The seed's AGENTS.md, its other 38 files and both extension trees belong to the
reviewed installation. A local release declaration is not a signature. Compare
the returned identity to a previously reviewed policy before trusting a run.
"""
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import stat
import unicodedata

EDITION = "2.0"
ANCHOR = ".harness-release.json"
RECEIPT = ".harness-seed.json"
# Digest of scripts/seed.py encoded(load_seed()[2]) for the unmodified 0.7.0 seed.
SEED_RECEIPT_SHA256 = "f007b18f4976ba0a10c109ad3cd43ade3bdf7f245b4c8d4164104b602ec37772"
LAYERS = (".ops", ".delivery")
GUIDES = ("AGENTS.md", "BOOTSTRAP_PROMPT.md", ".ops/README.md", ".delivery/README.md")


def _need(ok, message):
    if not ok:
        raise ValueError(message)


def _hash(data):
    return sha256(data).hexdigest()


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf8")


def _parse(data, name):
    def unique(pairs):
        obj = dict(pairs)
        _need(len(obj) == len(pairs), f"Repeated key in {name}")
        return obj
    obj = json.loads(data.decode("utf8"), object_pairs_hook=unique)
    _need(isinstance(obj, dict), f"Expected an object in {name}")
    return obj


def _verify_files(label, pins, observed):
    for key in sorted(set(pins) | set(observed)):
        _need(key in observed and observed[key] == pins.get(key), f"{label} file mismatch: {key}")


def _check_names(names):
    aliases = set()
    for name in names:
        path = PurePosixPath(name)
        alias = unicodedata.normalize("NFC", name).casefold()
        _need(path.parts and not path.is_absolute() and path.as_posix() == name
              and all(part != ".." and not re.search(r'[\\:*?"<>|\x00-\x1f]|[ .]$', part)
                      for part in path.parts)
              and alias not in aliases, f"Ambiguous installation path: {name}")
        aliases.add(alias)


def release(combined: dict[str, bytes], receipt: dict) -> dict:
    """Derive the release declaration from the distributor's pre-anchor payload."""
    seed_bytes = (json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf8")
    _need(_hash(seed_bytes) == SEED_RECEIPT_SHA256, f"Unrecognized {RECEIPT}")
    _need(all(isinstance(k, str) and isinstance(v, bytes) for k, v in combined.items()),
          "Expected path to bytes inventory")
    _check_names(combined)
    hashes = {name: _hash(blob) for name, blob in combined.items()}
    seed_files = {name: h for name, h in hashes.items() if name.split("/")[0] not in LAYERS}
    _verify_files("Seed", receipt["files"], seed_files)
    result = {
        "edition": EDITION,
        "seed_version": receipt["distribution_version"],
        "seed": dict(version=receipt["distribution_version"], contract=receipt["contract_version"],
                     files=len(seed_files), sha256=_hash(_canonical(seed_files)),
                     manifest_sha256=receipt["manifest_sha256"], receipt_sha256=SEED_RECEIPT_SHA256),
    }
    for folder in LAYERS:
        index = folder + "/files.json"
        _need(index in combined, f"Missing {index}")
        group = {name: h for name, h in hashes.items() if name.startswith(folder + "/")}
        pins = _parse(combined[index], index)
        _verify_files(index, pins, {k: v for k, v in group.items() if k != index})
        result[folder[1:]] = dict(version=EDITION, files=len(group), sha256=_hash(_canonical(group)),
                                  index_sha256=hashes[index])
    for name in (*GUIDES, ".ops/flow.py", ".delivery/delivery.py", ".delivery/ui.json"):
        _need(combined.get(name), f"Missing mandatory source: {name}")
    profile = _parse(combined[".delivery/ui.json"], ".delivery/ui.json").get("id")
    _need(isinstance(profile, str) and profile.strip(), "Missing UI profile")
    result["delivery"]["profile"] = profile
    result["instructions"] = {name: hashes[name] for name in GUIDES}
    result["sha256"] = _hash(_canonical(result))
    return result


def _mode(path):
    info = path.lstat()
    _need(not stat.S_ISLNK(info.st_mode) and not getattr(info, "st_file_attributes", 0) & 0x400,
          f"Linked installation path: {path}")
    return info.st_mode


def _file(path):
    _need(stat.S_ISREG(_mode(path)), f"Expected a regular file: {path}")
    return path.read_bytes()


def _tree(root, folder):
    _need(stat.S_ISDIR(_mode(folder)), f"Expected a directory: {folder}")
    for entry in sorted(folder.iterdir()):
        if stat.S_ISDIR(_mode(entry)):
            yield from _tree(root, entry)
        else:
            yield entry.relative_to(root).as_posix(), _file(entry)


def inventory(root: Path) -> dict:
    """Recompute the full protected installation, excluding all user-owned paths."""
    root = Path(root).absolute()
    try:
        for parent in (*reversed(root.parents), root):
            _need(stat.S_ISDIR(_mode(parent)), f"Expected a directory: {parent}")
        _need(not (root / ".harness-seed.pending.json").exists(), "Incomplete installation")
        raw = _file(root / RECEIPT)
        # Authenticate the allowlist before resolving any path from it.
        _need(_hash(raw) == SEED_RECEIPT_SHA256, f"Changed {RECEIPT}")
        receipt = _parse(raw, RECEIPT)
        combined = {}
        for name in receipt["files"]:
            path = root
            for part in name.split("/")[:-1]:
                path = path / part
                _need(stat.S_ISDIR(_mode(path)), f"Expected seed directory: {path}")
            combined[name] = _file(root / name)
        for folder in LAYERS:
            combined.update(_tree(root, root / folder))
        actual = release(combined, receipt)
        expected = _parse(_file(root / ANCHOR), ANCHOR)
        _need(_canonical(actual) == _canonical(expected), f"Release identity differs from {ANCHOR}")
        return actual
    except OSError as error:
        raise ValueError(f"Cannot read installed harness: {error}") from error
