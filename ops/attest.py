"""Local release attestations. A verifier supplies its own pinned list of public keys.
The signatures prove which keys signed this archive and observed ledger head, not UX acceptance.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unicodedata
import zipfile

ROLES=("builder","reviewer")
SCHEMA="local-cli-artifact-v1"


def need(ok,msg):
    if not ok:raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()


def run(args,data):
    exe=Path(os.environ.get("SystemRoot","C:/Windows"))/"System32/OpenSSH/ssh-keygen.exe"
    cmd=str(exe) if os.name=="nt" and exe.is_file() else shutil.which("ssh-keygen")
    need(cmd,"OpenSSH ssh-keygen is required")
    p=subprocess.run([cmd,*map(str,args)],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20)
    need(p.returncode==0,"Signature operation denied or invalid")
    return p.stdout


def safe_entry(name):
    p=PurePosixPath(name)
    need(p.as_posix()==name and len(p.parts)>=2 and p.parts[0] in {"Build","Wiki"} and
         all(s not in {".",".."} and not re.search(r'[\\:*?"<>|\x00-\x1f]|[. ]$',s)
             and not re.fullmatch(r"(CON|AUX|PRN|NUL|COM[1-9]|LPT[1-9])(\..*)?",s,re.I)
             for s in p.parts),"Unsafe archive member")


def inspect(blob,stage=None):
    import io
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        names,files=set(),{}
        total=0
        for item in z.infolist():
            n=item.filename
            if n!="delivery.json":safe_entry(n)
            key=unicodedata.normalize("NFC",n).casefold()
            total+=item.file_size
            need(total<=4*1024**3 and key not in names and not item.is_dir() and
                 not stat.S_ISLNK(item.external_attr>>16),"Invalid archive inventory")
            names.add(key)
            body=z.read(item)
            if n!="delivery.json":files[n]=sha(body)
            if stage is not None:
                path=stage/n
                path.parent.mkdir(parents=True,exist_ok=True)
                with path.open("xb") as fp:fp.write(body)
                need(sha(path.read_bytes())==sha(body),"Restore mismatch")
        need("delivery.json" in names and any(f.startswith("Build/") for f in files),"Missing product")
        manifest=json.loads(z.read("delivery.json"))
        need(manifest["files"]==files and manifest["human"]=="pending","Archive manifest mismatch")
        need(all("Wiki/"+f in files for f in ("index.html","objects.html","vstock.css")),"Missing wiki")
        return files


def prepare(archive,projection,release):
    blob=archive.read_bytes()
    entries=inspect(blob)
    receipt=json.loads(projection.read_bytes())
    need(entries["Wiki/objects.html"]==receipt["output"],"Projection does not match supplied archive")
    need(receipt["claims"] and all(c["state"]=="verified" and c["acceptance"]=="pending"
         for c in receipt["claims"].values()),"Ineligible claims")
    need(re.fullmatch(r"[A-Za-z0-9._-]+",release),"Invalid release")
    return encode(dict(schema=SCHEMA,release=release,project=receipt["project"],sha256=sha(blob),
        head=receipt["head"],seq=receipt["seq"],target=receipt["target"],policy=receipt["policy"],
        projection=sha(projection.read_bytes()),human="pending",purpose="offline-local-only"))


def signature(role,private_file,statement):
    need(role in ROLES,"Unknown role")
    return run(["-Y","sign","-q","-n",SCHEMA+"-"+role,"-f",private_file],statement)


def trusted_keys(public,pin):
    data=public.read_bytes()
    need(sha(data)==pin,"External trust fingerprint mismatch")
    keys=json.loads(data)
    need(set(keys)==set(ROLES),"Exactly two public keys required")
    decoded=[]
    for role in ROLES:
        m=re.fullmatch(r"ssh-ed25519 ([A-Za-z0-9+/]+={0,2})",keys[role])
        need(m,"Unsupported key format")
        decoded.append(base64.b64decode(m[1],validate=True))
    need(len(set(decoded))==2,"Distinct keys required")
    return keys


def verify(archive,folder,public,pin,project,release):
    keys=trusted_keys(public,pin)
    raw=(folder/"statement.json").read_bytes()
    with tempfile.TemporaryDirectory(prefix="local-proof-") as d:
        signers=Path(d)/"principals"
        signers.write_bytes("".join(r+" "+keys[r]+"\n" for r in ROLES).encode("ascii"))
        for role in ROLES:
            run(["-Y","verify","-q","-n",SCHEMA+"-"+role,"-I",role,"-f",signers,
                 "-s",folder/(role+".sig")],raw)
    record=json.loads(raw)
    need(encode(record)==raw and record["schema"]==SCHEMA and record["release"]==release
         and record["project"]==project and record["human"]=="pending"
         and record["purpose"]=="offline-local-only","Wrong signed scope or revision")
    blob=archive.read_bytes()
    need(sha(blob)==record["sha256"],"Archive was changed")
    inspect(blob)
    return record,blob


def restore(blob,destination):
    # Publish only into a new sibling. Never merge or overwrite a working project.
    need(not destination.exists() and not destination.is_symlink(),"Choose a new recovery folder")
    parent=destination.parent.resolve(strict=True)
    with tempfile.TemporaryDirectory(dir=parent,prefix=".recover-") as t:
        stage=Path(t)/"payload"
        stage.mkdir()
        inspect(blob,stage)
        need(not destination.exists(),"Recovery target appeared")
        stage.rename(destination)


def cli():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="cmd",required=True)
    a=sub.add_parser("prepare")
    for key in ("archive","projection","folder"):a.add_argument(key,type=Path)
    a.add_argument("release")
    b=sub.add_parser("sign")
    b.add_argument("folder",type=Path)
    b.add_argument("role",choices=ROLES)
    b.add_argument("key",type=Path)
    for cmd in ("verify","restore"):
        c=sub.add_parser(cmd)
        for key in ("archive","folder","public"):c.add_argument(key,type=Path)
        for key in ("pin","project","release"):c.add_argument(key)
        if cmd=="restore":c.add_argument("destination",type=Path)
    a=parser.parse_args()
    if a.cmd=="prepare":
        raw=prepare(a.archive,a.projection,a.release)
        a.folder.mkdir(parents=True,exist_ok=False)
        (a.folder/"statement.json").write_bytes(raw)
        print(raw.decode())
    elif a.cmd=="sign":
        sig=signature(a.role,a.key,(a.folder/"statement.json").read_bytes())
        with (a.folder/(a.role+".sig")).open("xb") as f:f.write(sig)
    else:
        record,blob=verify(a.archive,a.folder,a.public,a.pin,a.project,a.release)
        if a.cmd=="restore":restore(blob,a.destination)
        print(json.dumps(record))


if __name__=="__main__":
    try:cli()
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError,zipfile.BadZipFile) as e:
        sys.exit("BLOCKED · "+str(e))
