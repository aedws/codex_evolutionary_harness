"""Black-box replay of the shipped Python console program. Standard library only."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "Build"
CASES = ROOT / "Tools/cases.json"
RESULT = ROOT / "Wiki/results.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def launch(keys, machine=True):
    command = [sys.executable, "-B", "-X", "utf8", "harbor.py"]
    if machine:
        command.append("--json")
    run = subprocess.run(command, input=keys + "\nQ\n", cwd=BUILD, text=True,
                         encoding="utf-8", capture_output=True, timeout=8)
    require(run.returncode == 0 and not run.stderr, "Harbor process failed " + run.stderr[-300:])
    if not machine:
        return run.stdout
    events = [json.loads(s) for s in run.stdout.splitlines()]
    require(len(events) == len(keys) + 1, "Missing or extra observation")
    return events


def state(row):
    return {k: row[k] for k in ("port", "pos", "buoys", "fuel", "state")}


def observation():
    cases = json.loads(CASES.read_bytes())
    routes = cases["routes"]
    require(len(routes) == (3 if cases["edition"] == 1 else 5), "Unknown route set")
    campaign = "N".join(row["keys"] for row in routes)
    screen = launch(campaign, machine=False)
    require("모든 항구를 밝혔습니다." in screen and screen.count("입항 성공!") == len(routes),
            "No complete run in the interactive display")
    trace = launch(campaign)
    cursor = 0
    arrivals = []
    for index, row in enumerate(routes, 1):
        first = trace[cursor]
        require(first["state"] == "sail" and first["port"] == index and first["fuel"] == row["fuel"],
                "Initial state changed")
        require(len(first["buoys"]) == row["lights"], "Unexpected buoy count")
        for step in row["keys"]:
            cursor += 1
            before, after = trace[cursor - 1], trace[cursor]
            require(before["state"] == "sail" and after["fuel"] == before["fuel"] - 1,
                    "Fuel loss or ineffective route " + step)
            require(before["pos"] != after["pos"] and after["port"] == index, "Movement mismatch")
        end = trace[cursor]
        require(end["state"] == "safe" and not end["buoys"] and end["pos"] == row["dock"],
                "Invalid arrival")
        arrivals.append(dict(port=index, lights=len(first["buoys"]), moves=len(row["keys"]),
                             fuel_left=end["fuel"]))
        cursor += 1
    require(cursor == len(trace), "Extra actions after arrival")
    invalid = launch("AX")
    require(all(state(row) == state(invalid[0]) for row in invalid), "Blocked command cost fuel")
    empty = launch("DADADR")
    require(empty[4]["fuel"] == 0 and empty[4]["state"] == "empty", "Missing empty state")
    require(state(empty[4]) == state(empty[5]), "Moved after running out of fuel")
    require(state(empty[6]) == state(empty[0]), "Reset failed")
    observed = dict(edition=cases["edition"], arrivals=arrivals,
                    failed_voyages=sum(prev["state"] != "empty" and nxt["state"] == "empty"
                                       for prev, nxt in zip(empty, empty[1:])),
                    blocked_inputs=len(invalid)-1, fuel_spent=empty[0]["fuel"]-empty[4]["fuel"],
                    trace_sha256=hashlib.sha256(json.dumps(trace, sort_keys=True).encode()).hexdigest())
    if cases["edition"] == 2:
        restore = launch("DADAZ")
        require(state(restore[-1]) == state(restore[-3]) and restore[-1]["state"] == "sail",
                "Rescue did not restore the previous sailing state")
        lights = launch("DZ")
        require(state(lights[0]) == state(lights[2]) and len(lights[1]["buoys"]) < len(lights[0]["buoys"]),
                "Undo lost buoy state")
        recommendations = launch("?")
        require(state(recommendations[0]) == state(recommendations[1]) and
                "추천 D" in recommendations[1]["message"] and "최소 3회" in recommendations[1]["message"],
                "Preview spent a move or returned an incorrect route")
        after_win = launch("DWAZ")
        require(state(after_win[-1]) == state(after_win[-2]), "Undid a completed route")
        observed.update(undo_replays=["empty", "buoy"],
                        preview_moves=int(recommendations[1]["message"].split("최소 ")[1].split("회")[0]))
    observed["product"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in sorted(BUILD.iterdir()) if p.is_file()}
    return observed


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--observe", action="store_true", help="Print observations for a new draft")
    args = cli.parse_args()
    result = observation()
    if args.observe:
        print(json.dumps(result, ensure_ascii=False))
        return
    require(result == json.loads(RESULT.read_bytes()), "Current observations differ from the wiki")
    print("HARBOR_OK", "edition", result["edition"], "arrivals", len(result["arrivals"]))


if __name__ == "__main__":
    main()
