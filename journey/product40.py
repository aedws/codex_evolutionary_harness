"""Warehouse replenishment calculator and reproducible layout comparison.

py -B journey/product40.py --orders '[["A",4,3,2],["B",0,0,5]]'
Each row has a unique SKU, on-hand units, reserved units and safety stock.
The result retains every SKU in source order, including zero orders.
"""
import argparse
from array import array
from dataclasses import dataclass
import gc
import hashlib
import json
import platform
from statistics import median
from time import perf_counter_ns
import tracemalloc

# A local fixture's acceptance limit, independent of performance results.
# A missing order can cause a shortage, rounding up can produce overstock.
MAX_WRONG_ROWS = 0


def validate(rows):
    if not isinstance(rows, list):
        raise ValueError("expected a JSON array of stock records")
    seen = set()
    for row in rows:
        if (not isinstance(row, list) or len(row) != 4 or not isinstance(row[0], str)
                or not row[0].strip() or row[0] in seen
                or any(type(n) is not int or not 0 <= n <= 2**31-1 for n in row[1:])):
            raise ValueError("invalid stock row or duplicate SKU")
        seen.add(row[0])


@dataclass(slots=True)
class Stock:
    sku: str
    available: int
    reserved: int
    safety: int

    def reorder(self):
        return max(0, self.safety - (self.available - self.reserved))


def records(rows):
    stock = [Stock(*row) for row in rows]
    return [(item.sku, item.reorder()) for item in stock]


def columns(rows):
    # Separate arithmetic from SKU handling. Two maximal demands fit in uint32.
    have, holds, targets = (array("I", (r[i] for r in rows)) for i in (1, 2, 3))
    needed = array("I", (h+t-a if h+t>a else 0 for a,h,t in zip(have,holds,targets)))
    return [(r[0], n) for r,n in zip(rows,needed)]


def digest(data):
    return hashlib.sha256(json.dumps(data, separators=(",",":")).encode()).hexdigest()


def compare(expected, result):
    errors = abs(len(expected)-len(result)) + sum(a != b for a,b in zip(expected,result))
    return dict(wrong_rows=errors, accepted=errors <= MAX_WRONG_ROWS, sha256=digest(result))


def benchmark(count, repeats):
    rows = [[f"P{i}", (13*i)%101, (7*i)%41, (17*i)%59] for i in range(count)]
    validate(rows)
    expected = [(sku, max(0,reserved+safety-available)) for sku,available,reserved,safety in rows]
    counterexample = [(sku,(n//10)*10) for sku,n in expected]
    negative = compare(expected,counterexample)
    if negative["accepted"]:
        raise RuntimeError("rounded orders should not pass")
    implementations = [records,columns]
    for method in implementations:
        if not compare(expected,method(rows))["accepted"]:
            raise RuntimeError("warm-up failed")
    samples = []
    for index in range(repeats):
        for method in implementations[::1 if index%2==0 else -1]:
            gc.collect()
            start = perf_counter_ns()
            result = method(rows)
            elapsed = perf_counter_ns()-start
            value = compare(expected,result)
            del result
            gc.collect()
            tracemalloc.start()
            try:
                result = method(rows)
                peak = tracemalloc.get_traced_memory()[1]
            finally:
                tracemalloc.stop()
            if not value["accepted"] or result != expected:
                raise RuntimeError("output contract changed")
            del result
            samples.append(dict(round=index+1, method=method.__name__, elapsed_ns=elapsed,
                                peak_python_bytes=peak, **value))
    summary = {m.__name__:{field:median(s[field] for s in samples if s["method"]==m.__name__)
                           for field in ("elapsed_ns","peak_python_bytes")} for m in implementations}
    return dict(python=platform.python_version(), platform=platform.platform(), rows=count,
                max_wrong_rows=MAX_WRONG_ROWS, input_sha256=digest(rows), expected_sha256=digest(expected),
                scope="layout + calculation + ordered output, excluding input generation, validation and JSON",
                design="one warm-up each, alternating order, independent timing and tracemalloc runs",
                rounded_down_to_tens=negative, samples=samples, medians=summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--orders", type=json.loads, default=argparse.SUPPRESS)
    parser.add_argument("--layout", choices=["records","columns"], default="columns")
    parser.add_argument("--rows", type=int, default=10000)
    parser.add_argument("--repeats", type=int, default=10)
    args = parser.parse_args()
    if hasattr(args, "orders"):
        try:
            validate(args.orders)
        except ValueError as error:
            parser.error(str(error))
        output = {"columns":columns,"records":records}[args.layout](args.orders)
    else:
        if args.rows < 2 or args.repeats < 1:
            parser.error("need at least 2 rows and 1 repeat")
        output = benchmark(args.rows,args.repeats)
    print(json.dumps(output, indent=2))
