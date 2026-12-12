"""Small append-only, single-writer project journals. No persisted mutable status fields."""
import contextlib
import datetime
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import tempfile


def require(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def identity(obj):
    return digest(canonical(obj))


def sha(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def key(value):
    require(isinstance(value, str) and re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,80}", value), "Invalid ID")
    return value


def safe(root, relative):
    p = PurePosixPath(relative)
    require(p.parts and p.as_posix() == relative and not p.is_absolute() and
            not any(v in ("..", ".") or v.rstrip(". ") != v or re.search(r'[\\:*?"<>|\x00-\x1f]', v)
                    for v in p.parts), "Invalid relative path " + str(relative))
    path = root
    for name in p.parts:
        path = path / name
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        require(not stat.S_ISLNK(info.st_mode) and not getattr(info, "st_file_attributes", 0) & 0x400,
                "Link not allowed " + relative)
    require(path.resolve().is_relative_to(root.resolve()), "Outside workspace")
    return path


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())
    try:
        os.replace(out.name, path)
    finally:
        Path(out.name).unlink(missing_ok=True)


@contextlib.contextmanager
def exclusive(root, name):
    # A file's existence never implies a live holder. Kernel locks die with the process.
    guard = safe(root, "Work/" + key(name) + ".lck")
    guard.parent.mkdir(parents=True, exist_ok=True)
    with guard.open("a+b") as handle:
        if handle.tell()==0:
            handle.write(b".")
            handle.flush()
        handle.seek(0)
        try:
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as exc:
            raise FileExistsError("Operation in progress: "+name) from exc
        # Closing the descriptor unlocks it. Do not delete or recreate a locked inode.
        yield


def read(root, stream):
    path = safe(root, "Work/" + key(stream) + ".jsonl")
    events = []
    if path.exists():
        buf = path.read_bytes()
        require(not buf or buf.endswith(b"\n"), "Incomplete journal")
        for row in buf.splitlines():
            event = json.loads(row)
            h = event.pop("hash")
            require(h == identity(event) and event["previous"] == (events[-1]["hash"] if events else None)
                    and event["seq"] == len(events)+1 and event["stream"] == stream, "Journal conflict")
            event["hash"] = h
            require(canonical(event) == row, "Noncanonical event")
            events.append(event)
    return events


def append(root, stream, kind, body, expected):
    with exclusive(root, stream + "-writer"):
        events = read(root, stream)
        require(len(events) == expected, "Concurrent revision changed. Read the journal again.")
        event = dict(stream=stream, seq=len(events)+1, previous=events[-1]["hash"] if events else None,
                     time=datetime.datetime.now(datetime.timezone.utc).isoformat(), kind=kind, data=body)
        event["hash"] = identity(event)
        # Publish the exact prior prefix plus one event together, never a partial JSON line.
        path=safe(root, "Work/" + stream + ".jsonl")
        prefix=path.read_bytes() if path.exists() else b""
        require(prefix==b"".join(canonical(item)+b"\n" for item in events),"Journal changed while appending")
        atomic(path,prefix+canonical(event)+b"\n")
        return event
