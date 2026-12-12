"""Produce and recheck the portable local harness with its evidence wiki."""
import argparse
import subprocess
import hashlib
import json
import zipfile
from pathlib import Path
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
from seed import ROOT, load_seed, with_delivery, no_links

sys.path.insert(0, str(ROOT / "standards"))
from delivery import deliver, need, compare, collect

WIKI = ROOT / "Wiki" if ROOT.name != "Build" or (ROOT / "Wiki").is_dir() else ROOT.parent / "Wiki"
TESTS = ("bootstrap", "contracts", "runtime_cli", "runtime", "seed", "wiki_core",
         "wiki_template", "delivery", "agents", "audit", "flow", "recovery", "attest", "wiki_lean", "manual", "nodes", "identity", "joint")


def run_flow(*argv):
    result=subprocess.run([sys.executable,"-X","utf8","-B","ops/flow.py",*argv],cwd=ROOT,
                          capture_output=True,encoding="utf8",timeout=90)
    need(result.returncode==0,result.stderr[-500:])
    return result.stdout


def ask(query):
    print(run_flow("ask",query).strip())


PUBLIC_FILES = (
    'tests/sealed40.json',
    'tests/frozen40.json',
    'tests/test_range40.py',
    'tests/test_pair40.py',
    'journey/host40.js',
    'tests/audit40.json',
    'tests/blind40.json',
    'tests/final40.json',
    'tests/hold40.json',
    'tests/rate40.py',
    'tests/test_agency40.py',
    'tests/test_host40.py',
    'tests/test_numeric40.py',
    '.gitattributes',
    'Work/suite.py',
    'installation.json',
    'ops/README.md',
    'ops/Wiki.lean',
    'ops/agent.py',
    'ops/atlas.py',
    'ops/attest.py',
    'ops/flow.py',
    'ops/context.py',
    'ops/identity.py',
    'ops/install_lean.py',
    'ops/manual.py',
    'ops/node-map.css',
    'ops/node-map.js',
    'ops/nodes.py',
    'ops/readiness.py',
    'ops/records.py',
    'ops/start.py',
    'ops/views.py',
    'ops/wiki_lean.py',
    'promotion/README.md',
    'promotion/Eligibility.lean',
    'promotion/decision.py',
    'promotion/agency.py',
    'promotion/legacy35.py',
    'promotion/independence.py',
    'promotion/regress.py',
    'promotion/studies.json',
    'promotion/studies35.json',
    'tests/test_session40.py',
    'promotion/receipts.py',
    'promotion/measure.py',
    'promotion/compare_cost.py',
    'promotion/channel.py',
    'promotion/probe.py',
    'promotion/variant.py',
    'scripts/check_contracts.py',
    'scripts/example.py',
    'scripts/kit.py',
    'scripts/seed.py',
    'seed-manifest.json',
    'standards/README.md',
    'standards/audit.py',
    'standards/manual.py',
    'standards/common.css',
    'standards/delivery.py',
    'standards/install.html',
    'standards/ui.json',
    'tests/test_agents.py',
    'tests/test_attest.py',
    'tests/test_audit.py',
    'tests/test_bootstrap.py',
    'tests/test_contracts.py',
    'tests/test_delivery.py',
    'tests/test_flow.py',
    'tests/test_identity.py',
    'tests/test_joint.py',
    'tests/test_manual.py',
    'tests/test_nodes.py',
    'tests/test_recovery.py',
    'tests/test_runtime.py',
    'tests/test_runtime_cli.py',
    'tests/test_seed.py',
    'tests/test_wiki_core.py',
    'tests/test_wiki_lean.py',
    'tests/test_wiki_template.py',
)

OPTIONAL = (
    "README.md", "AGENTS.md", "demo.py", "Work/project.json", "Work/policy.json",
    "Work/projection.json", "Work/runs.jsonl", "Work/agents.jsonl", "Work/field.py",
    "journey/evidence/2.5/verified.json", "journey/panel.html", "journey/reference.json",
)
WIKI_FILES = ("trial40.json", "index.html", "objects.html", "common.css", "summary.json", "observations.json", "change.json", "history.json", "names.json", "claims.json", "rounds.json", "scope.json", "agency.json", "studies35.json", "studies.json")
PUBLIC_TYPES = {".py", ".md", ".html", ".css", ".json", ".txt", ".js", ".svg",
                ".webp", ".png", ".jpg", ".jpeg", ".gif", ".ogg", ".wav", ".mp3", ".pdf"}


def optional_files():
    for name in OPTIONAL:
        src = ROOT / name
        no_links(src)
        if src.is_file():
            yield name
    directory = ROOT / "journey"
    no_links(directory)
    for src in sorted(directory.glob("*.py")):
        no_links(src)
        if src.is_file() and not src.name.startswith("."):
            yield src.relative_to(ROOT).as_posix()
    for name in ("Demo", "assets"):
        directory = ROOT / name
        no_links(directory)
        if not directory.is_dir():
            continue
        for src in sorted(directory.rglob("*")):
            rel = src.relative_to(ROOT)
            if any(part.startswith(".") or part == "__pycache__" for part in rel.parts):
                continue
            no_links(src)
            if src.is_file() and src.suffix.lower() in PUBLIC_TYPES:
                yield rel.as_posix()


def package(name, check):
    run_flow("check")
    _, seed_files, _ = load_seed()
    with_delivery(seed_files)
    names = [*PUBLIC_FILES, *optional_files(), *("seed/" + f for f in seed_files)]
    need(len(names) == len(set(names)), "Duplicate public paths")
    need(name == Path(name).name and name.endswith(".zip") and ":" not in name, "Choose a local ZIP name")
    dest = WIKI.parent / name
    no_links(dest)
    with tempfile.TemporaryDirectory(prefix="harness-kit-") as tmp:
        stage = Path(tmp)
        for rel in names:
            src = ROOT / rel
            no_links(src)
            dst = stage / "Build" / rel
            dst.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(src, dst)
        for rel in WIKI_FILES:
            src = WIKI / rel
            no_links(src)
            need(src.is_file(), "Missing public wiki page")
            inner = stage / "Build" / "Wiki" / rel
            inner.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src,inner)
            dst = stage / "Wiki" / rel
            dst.parent.mkdir(exist_ok=True)
            shutil.copyfile(src, dst)
        if dest.exists() or check:
            compare(dest, collect(stage))
        result = deliver(stage, name, write=True)
        if not check and not dest.exists():
            with dest.open("xb") as f:
                f.write((stage / name).read_bytes())
        compare(dest, collect(stage))
        result["sha256"] = hashlib.sha256(dest.read_bytes()).hexdigest()
        return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", nargs="?", default="Harness-Local-4.0.zip")
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--ask")
    args = cli.parse_args()
    try:
        if args.ask is not None:
            ask(args.ask)
        else:
            print(json.dumps(package(args.archive, args.check)))
    except (ValueError, OSError, zipfile.BadZipFile) as error:
        sys.exit("BLOCKED · " + str(error))
