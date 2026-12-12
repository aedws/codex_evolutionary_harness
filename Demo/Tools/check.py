"""Replay immutable input sequences and inspect the real stack in a separate process."""
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TRACE = ROOT / "Wiki/trace.json"
# Reference states are explicit observations, independent of the movement code.
TOP, LOW = (0, 3), (4, 2)
BOTH = (TOP, LOW)
STATES = {
    "a": (1, "sail", (4, 0), BOTH, 4),
    "b": (1, "sail", (4, 6), (TOP,), 3),
    "c": (1, "sail", (4, 0), (TOP,), 2),
    "d": (1, "sail", (4, 6), (TOP,), 1),
    "e": (1, "empty", (4, 0), (TOP,), 0),
    "f": (1, "sail", (0, 6), (TOP,), 2),
    "g": (1, "safe", (0, 0), (), 1),
    "h": (2, "sail", (4, 0), ((0, 2), (1, 4), (2, 3)), 8),
    "i": (1, "sail", (0, 0), BOTH, 3),
    "j": (1, "sail", (4, 0), BOTH, 2),
    "k": (1, "sail", (0, 0), BOTH, 1),
    "l": (1, "empty", (0, 6), (LOW,), 0),
    "m": (1, "sail", (0, 6), (LOW,), 2),
    "n": (1, "sail", (0, 0), (LOW,), 1),
}
# The first letter describes the initial state. Each following letter is one key.
ORDERS = {
    "Z": "aa", "DZ": "aba", "DADAZ": "abcded", "DWAZ": "abfgg",
    "ZZ": "aaa", "DZZ": "abaa", "DAZZ": "abcba", "AZ": "aaa",
    "DDZ": "abba", "DRZ": "abaa", "DADARZ": "abcdeaa", "DWA?ZNZ": "abfggghh",
    "WSDZ": "aijdj", "DWSZ": "abfdf", "WSDZ?": "aijdjj", "DWSZ?": "abfdff",
    "DWSZ?A": "abfdffg", "WSWDZ": "aijklk", "WDADZ": "aimnln",
    "DADAD?Z?Z?Z?WA": "abcdeeeddccbbfg", "DADAZZ": "abcdedc", "DWSAZZ": "abfdedf",
}


def need(value, explanation):
    if not value:
        raise ValueError(explanation)


def digest(data):
    return sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def state(frame):
    return (frame["port"], frame["state"], tuple(frame["pos"]), tuple(map(tuple, frame["buoys"])), frame["fuel"])


def run(keys, *extras):
    command = [sys.executable, "-X", "utf8", "-B", "Build/game.py", "--json", *extras]
    proc = subprocess.run(command, input=(keys+"\n").encode(), cwd=ROOT,
                          timeout=10, capture_output=True, check=True)
    # Normalize the transport line ending so a Windows copy can be checked on Linux.
    raw = proc.stdout.replace(b"\r\n", b"\n")
    frames = [json.loads(row) for row in raw.splitlines()]
    need(len(frames) == 1 + len(keys), keys+" frame count")
    return frames, digest(raw)


def inspect_order(keys, codes, rows, histories):
    need(len(codes) == len(rows), keys+" reference length")
    stack = []
    for i, (row, code) in enumerate(zip(rows, codes)):
        if i:
            key = keys[i-1]
            prior = STATES[codes[i-1]]
            if key in "RN":
                stack.clear()
            elif key in "WASD" and code != codes[i-1]:
                stack.append(dict(pos=prior[2], buoys=prior[3], fuel=prior[4]))
            elif key == "Z" and stack and prior[1] != "safe":
                stack.pop()
        if state(row) != STATES[code]:
            return dict(step=i, reason="state", expected=STATES[code], actual=state(row))
        if canonical(histories[i]) != canonical(stack):
            return dict(step=i, reason="history", expected=list(stack), actual=histories[i])
        if row["state"] == "empty" and not all(k in row["message"] for k in ("Z", "R")):
            return dict(step=i, reason="empty notice")
    return None


def product():
    return {p:digest((ROOT/"Build"/p).read_bytes()) for p in ("game.py", "rescue.py", "routes.json")}


def observe():
    build = product()
    samples, histories, traces, failures = {}, {}, {}, {}
    versions = set()
    for keys, codes in ORDERS.items():
        rows, traces[keys] = run(keys)
        inspected, _ = run(keys, "--audit")
        versions.update(frame.pop("edition") for frame in inspected)
        history = [frame.pop("history") for frame in inspected]
        need(inspected == rows, keys+" audit changed the run")
        samples[keys], histories[keys] = rows, history
        violation = inspect_order(keys, codes, rows, history)
        if violation:
            failures[keys] = violation
    need(product() == build and len(versions) == 1, "Changed product")
    pairs = []
    for a, b in (("WSDZ","DWSZ"), ("WSWDZ","WDADZ")):
        need(samples[a][-2] == samples[b][-2], "Probe starts differ")
        need(histories[a][-2] != histories[b][-2], "Expected different histories")
        if state(samples[a][-1]) != state(samples[b][-1]):
            pairs.append([a, b])
    data = dict(project="개인 개발 프로젝트", edition=versions.pop(), product=build, traces=traces,
                samples=samples, histories=histories, failures=failures, pairs=pairs, cases=len(samples),
                events=sum(len(rows)-1 for rows in samples.values()), passed=len(samples)-len(failures),
                failed=len(failures),
                emergency=samples["DADAZ"][-1]["fuel"], repeated=samples["DADAZZ"][-1]["fuel"])
    data["sha256"] = digest(canonical(data))
    return data


if __name__ == "__main__":
    observed = observe()
    if sys.argv[1:] == ["--observe"]:
        print(json.dumps(observed, ensure_ascii=False))
    else:
        need(len(sys.argv)==1, "Unexpected argument")
        need(canonical(json.loads(TRACE.read_bytes())) == canonical(observed), "Replayed trace differs")
        if observed["failures"]:
            sys.exit("DEMO_FAILED "+", ".join(observed["failures"])+" "+observed["sha256"])
        print("DEMO_OK", observed["cases"], observed["sha256"])
