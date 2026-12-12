"""Compare validate_features only, sharing a fixed pair factory and helper imports."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

from test_numeric40 import pair

HERE = Path(__file__).resolve().parent
PIN = "a7916e9e5f50bb6a4f74c3c6e419d01d0ef2744c95076f10995d8b0142f22a78"
LABELS = ("distinct", "duplicate", "unknown")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def rate(path, cases, number):
    raw = path.read_bytes()
    name = "_contract_version_" + str(number)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    matrix = {k:dict.fromkeys(LABELS, 0) for k in LABELS}
    rows = []
    for i, (a, b, expected) in enumerate(cases, 1):
        plan = pair(a, b)
        reason = ""
        try:
            module.validate_features(plan)
        except getattr(module, "PendingContract", ()) as error:
            actual, reason = "unknown", str(error)
        except ValueError as error:
            actual, reason = "duplicate", str(error)
        else:
            actual = "distinct"
        matrix[expected][actual] += 1
        rows.append(dict(id=i, expected=expected, actual=actual, reason=reason))
    return dict(path=str(path), sha256=sha(raw), confusion_expected_actual=matrix,
                correct=sum(matrix[k][k] for k in LABELS), total=len(cases),
                false_reject=matrix["distinct"]["duplicate"],
                false_allow=matrix["duplicate"]["distinct"],
                unsafe_allow=matrix["unknown"]["distinct"],
                pending=sum(row["unknown"] for row in matrix.values()), rows=rows)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("usage: rate40.py baseline.py prior.py candidate.py")
    raw = (HERE/"blind40.json").read_bytes()
    if sha(raw) != PIN:
        raise ValueError("Blind set changed")
    result = dict(cases_sha256=PIN, scorer_sha256=sha(Path(__file__).read_bytes()),
                  factory_sha256=sha((HERE/"test_numeric40.py").read_bytes()),
                  scope="validate_features only; shared helpers; rejection counted as duplicate",
                  versions=[rate(Path(p), json.loads(raw), i) for i,p in enumerate(sys.argv[1:])])
    print(json.dumps(result, sort_keys=True))
