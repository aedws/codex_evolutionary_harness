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

WIKI = ROOT / "Wiki" if (ROOT / "Wiki/index.html").is_file() else ROOT.parent / "Wiki"
TESTS = ("bootstrap", "contracts", "runtime_cli", "runtime", "seed", "wiki_core",
         "wiki_template", "delivery", "agents", "audit", "flow", "recovery", "attest", "wiki_lean", "manual", "nodes", "identity", "joint")


def run_flow(*argv):
    result=subprocess.run([sys.executable,"-X","utf8","-B","ops/flow.py",*argv],cwd=ROOT,
                          capture_output=True,encoding="utf8",timeout=90)
    need(result.returncode==0,result.stderr[-500:])
    return result.stdout


def ask(query):
    print(run_flow("ask",query).strip())


def package(name, check):
    run_flow("check")
    _, seed_files, _ = load_seed()
    with_delivery(seed_files)
    names = ["README.md","installation.json","AGENTS.md","docs/REUSE.md","seed-manifest.json", "scripts/seed.py", "scripts/example.py", "scripts/check_contracts.py", "scripts/kit.py",
             "promotion/channel.py", "promotion/probe.py", "promotion/variant.py", "promotion/README.md",
             "standards/README.md", "standards/vstock.css", "standards/ui.json",
             "standards/delivery.py", "standards/install.html","standards/audit.py"]
    names += ["ops/"+n for n in ("agent.py","flow.py","views.py","records.py","start.py","README.md","attest.py","wiki_lean.py","install_lean.py","Wiki.lean","manual.py","nodes.py","node-map.css","node-map.js","atlas.py","identity.py","readiness.py")]
    names += ["Work/"+n for n in ("project.json","policy.json","projection.json","runs.jsonl",
              "agents.jsonl","suite.py","samples.py")]
    names += ["examples/Harbor/"+n for n in ("baseline.json","README.md","project.py","harbor.py","rescue.py","check.py","charts.json")]
    names += ["tests/test_" + t + ".py" for t in TESTS]
    names += ["seed/" + f for f in seed_files]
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
        for rel in ("index.html","objects.html","REPORT.ko.md","vstock.css","wire.gif","poses.gif","lantern.gif","validation.json",
                    "skyline.gif","storm.gif","recovery.json","trials.json","comparison.json"):
            src = WIKI / rel
            no_links(src)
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
    cli.add_argument("archive", nargs="?", default="Harness-Local-2.0.zip")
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
