"""Fetch the pinned Windows Lean archive into the user's tool directory, without editing PATH."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
import argparse
import os
from wiki_lean import WIN_SHA, VERSION, COMMIT

NAME="lean-"+VERSION+"-windows"
PIN="2aef895431517fc2f19e8633d2905f4d406746ac96d77f7e6bf84fca292f0efb"
URL="https://github.com/leanprover/lean4/releases/download/v"+VERSION+"/"+NAME+".zip"

def check(path,pin):
    with path.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=pin:raise ValueError("Unexpected digest: "+str(path))

def install(folder,local):
    if os.name!="nt":raise ValueError("This bootstrap supports Windows x64")
    folder.mkdir(parents=True,exist_ok=True)
    target=folder/NAME
    if not target.exists():
        with tempfile.TemporaryDirectory(dir=folder) as d:
            tmp=Path(d)
            archive=local or tmp/"toolchain.zip"
            if not local:
                with urllib.request.urlopen(URL,timeout=180) as src,archive.open("xb") as out:
                    shutil.copyfileobj(src,out)
            check(archive,PIN)
            with zipfile.ZipFile(archive) as z:
                for n in z.namelist():
                    if n.startswith((NAME+"/bin/",NAME+"/lib/")) and not n.endswith((".a",".c",".ilean")):
                        z.extract(n,tmp)
            check(tmp/NAME/"bin/lean.exe",WIN_SHA)
            (tmp/NAME).rename(target)
    exe=target/"bin/lean.exe"
    check(exe,WIN_SHA)
    if COMMIT not in subprocess.check_output([exe,"--version"],text=True,timeout=30):raise ValueError("Wrong version")
    return exe

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive",type=Path,help="Offline copy of "+NAME+".zip")
    print(install(Path.home()/".toolchains",cli.parse_args().archive))
