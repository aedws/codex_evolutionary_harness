"""Offline companion to the frozen seed. Package or compare Build + Wiki as one unit."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit
import zipfile

BASE = Path(__file__).resolve().parent
PROJECT = BASE.parent
TEMPLATE = """<!doctype html><html lang="ko"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="vstock.css"><title>프로젝트 위키</title>
<header>프로젝트 안내</header><main><article><h1>사용법</h1>
<p>REPLACE_BEFORE_DELIVERY</p><a class="primary" href="objects.html#node-map">노드맵 열기</a>
<details id="proof"><summary>근거와 한계</summary><p data-claim="human">사람의 수락 여부는 별도로 확인합니다.</p><p data-claim="distribution">이 검사의 범위는 로컬 인도까지입니다.</p></details>
</article></main></html>"""


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def safe(p):
    need(not p.is_symlink() and not (getattr(p.lstat(), "st_file_attributes", 0) & 0x400),
         f"Linked path {p}")


class Index(HTMLParser):
    def __init__(self):
        super().__init__()
        self.style = self.details = False
        self.ids, self.targets = set(), []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "details":
            self.details = True
        if tag == "link" and a.get("rel") == "stylesheet" and a.get("href") == "vstock.css":
            self.style = True
        if "id" in a:
            need(a["id"] not in self.ids, "Duplicate anchor")
            self.ids.add(a["id"])
        for k, v in attrs:
            if k in ("href", "src"):
                need(v and len([1 for key, _ in attrs if key == k]) == 1, "Ambiguous link")
                url = urlsplit(v)
                if tag == "a" and url.scheme == "https" and url.netloc:
                    continue
                need(not url.scheme and not url.netloc, "Nonlocal resource")
                self.targets.append((unquote(url.path), unquote(url.fragment)))


def prepare(root):
    wiki = root / "Wiki"
    wiki.mkdir(exist_ok=True)
    safe(wiki)
    for name, data in (("vstock.css", (BASE / "vstock.css").read_bytes()), ("index.html", TEMPLATE.encode())):
        dest = wiki / name
        if dest.exists():
            safe(dest)
            if name == "vstock.css":
                need(dest.read_bytes() == data, "Existing CSS differs")
        else:
            with dest.open("xb") as f:
                f.write(data)


def collect(root):
    if BASE.name == ".delivery":
        pins = json.loads((BASE / "files.json").read_bytes())
        expected = {".delivery/" + n:sha((BASE / n).read_bytes())
                    for n in ("vstock.css", "ui.json", "README.md", "delivery.py")}
        need(pins == expected, "Changed UI contract")
        ops = root / ".ops"
        for name in ("records.py","agent.py","audit.py","start.py","flow.py","views.py","README.md","attest.py","wiki_lean.py","install_lean.py","Wiki.lean","manual.py","nodes.py","node-map.css","node-map.js","atlas.py","identity.py","readiness.py"):
            relative = ".ops/" + name
            safe(ops/name)
            need(json.loads((ops/"files.json").read_bytes()).get(relative)==sha((ops/name).read_bytes()),"Operational rule drift")
        import subprocess
        p = subprocess.run([sys.executable,"-X","utf8","-B",".ops/flow.py","check"], cwd=root,
                           capture_output=True, encoding="utf8", timeout=120)
        need(p.returncode==0, "Project verification needed · "+p.stderr[-300:])
        outcome=json.loads(p.stdout)
        joint=outcome.get("joint")
        need(outcome["status"]=="verified" and joint and joint["bootstrap"]["state"]=="bootstrap_ready"
             and joint["edition"]=="2.0" and outcome["agents"],"Joint verification required")
    files = {}
    for folder in ("Build", "Wiki"):
        directory = root / folder
        safe(directory)
        need(directory.is_dir(), "Missing " + folder)
        for path in sorted(directory.rglob("*")):
            safe(path)
            if path.is_file():
                if folder == "Build" and any(p.endswith("_BurstDebugInformation_DoNotShip")
                                               for p in path.relative_to(directory).parts[:-1]):
                    continue
                key = path.relative_to(root).as_posix()
                need(path.resolve().is_relative_to(directory.resolve()), "Outside artifact")
                files[key] = path.read_bytes()
    need(any(k.startswith("Build/") and v for k, v in files.items()), "Empty product")
    need(files.get("Wiki/vstock.css") == (BASE / "vstock.css").read_bytes(), "Vstock CSS drift")
    text = files.get("Wiki/index.html", b"").decode("utf8")
    need(text and "REPLACE_BEFORE_DELIVERY" not in text, "Missing or unfinished wiki")
    parser = Index()
    parser.feed(text)
    parser.close()
    need(parser.style and parser.details, "Missing stylesheet or details")
    for path, anchor in parser.targets:
        if path:
            need(files.get("Wiki/" + path), "Broken wiki link " + path)
        if not path or path == "index.html":
            need(not anchor or anchor in parser.ids, "Missing section " + anchor)
    need("Wiki/ui.json" not in files, "Reserved profile path")
    if BASE.name == ".delivery":
        binding=json.loads((root/"Work/projection.json").read_bytes())
        need(binding["joint"]==joint and binding["target"]==outcome["snapshot"],"Checked revision changed")
        need(sha(files["Wiki/objects.html"])==binding["output"], "Wrong object view")
        records=(root/"Work/runs.jsonl").read_bytes().splitlines()
        tested=json.loads(records[-2])["data"]["inputs"]
        current={k:sha(v) for k,v in files.items() if k!="Wiki/objects.html"}
        need(current=={k:v for k,v in tested.items() if k.startswith(("Wiki/","Build/"))},"Unverified payload")
    files["Wiki/ui.json"] = (BASE / "ui.json").read_bytes()
    manifest = dict(profile=json.loads(files["Wiki/ui.json"])["id"], human="pending",
                    files={k: sha(v) for k, v in files.items()})
    if BASE.name == ".delivery":manifest["joint"]=joint
    files["delivery.json"] = json.dumps(manifest, indent=2, sort_keys=True).encode()
    return files


def compare(path, files):
    with zipfile.ZipFile(path) as z:
        need(sorted(z.namelist()) == sorted(files), "Unexpected, missing or repeated entry")
        for name, data in files.items():
            need(z.read(name) == data, "Content mismatch " + name)


def deliver(root, name, write=False, replace=False):
    need(Path(name).name == name and name.endswith(".zip") and ":" not in name, "Use a local ZIP name")
    target = root / name
    files = collect(root)
    if target.exists():
        safe(target)
    if write and (replace or not target.exists()):
        with tempfile.NamedTemporaryFile(dir=root, suffix=".pending", delete=False) as temp:
            tmp = Path(temp.name)
        try:
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=5) as z:
                for key, data in sorted(files.items()):
                    info = zipfile.ZipInfo(key, (2026, 1, 1, 0, 0, 0))
                    z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)
            compare(tmp, files)
            need(collect(root) == files, "Changed while packaging")
            if replace:
                os.replace(tmp, target)
            else:
                os.link(tmp, target)
        finally:
            tmp.unlink(missing_ok=True)
    compare(target, files)
    return dict(archive=name, files=len(files), sha256=sha(target.read_bytes()), wiki="Wiki/index.html",
                human="pending")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["prepare", "package", "check"])
    cli.add_argument("name", nargs="?", default="Result.zip")
    args = cli.parse_args()
    try:
        if args.action == "prepare":
            prepare(PROJECT)
            print("Wiki/index.html")
        else:
            print(json.dumps(deliver(PROJECT, args.name, args.action == "package")))
    except (OSError, ValueError, zipfile.BadZipFile, KeyError) as error:
        sys.exit("BLOCKED · " + str(error))
