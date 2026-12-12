"""In-memory, synthetic paired traces. No trial or permission is generated."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "promotion"))
import measure as m


class PairedTrace(unittest.TestCase):
    def setUp(self):
        hashes = m.expected_hashes()
        setup = {}
        def step(cmd, out, code=0):
            return dict(cmd=cmd, out=out, err="", ns=100, code=code, retry=False)
        for side in ("old", "new"):
            release = dict(synthetic=side)
            pin = sha256(json.dumps(release, separators=(",", ":")).encode()).hexdigest()
            self.enterContext(patch.object(m, side.upper(), pin))
            boot = dict(bootstrap=dict(scope="exercise", state="bootstrap_ready"),
                        release=dict(release, sha256=pin))
            setup[side] = [step("py -3.12 -B journey/names.py --create ../Test"+side,
                                "Unexpected conversion x\nEXPORT_OK y\n복원한 파일 · Wiki/objects.html"),
                           step(m.BOOT, json.dumps(boot))]
        lines = ["인도 보류 · 등록 범위 2건 변경 · 검토 만료, 오류 여부 미확인"]
        for label, (key, (a,b)) in zip(("제품", "검사"), hashes.items(), strict=True):
            lines.append(f"{label} 수정 · {key}  {a[:12]} → {b[:12]}")
        lines.append("다음 · 독립 검토 후 다시 검사하세요.")
        def query():
            return [step(m.COMMAND, "\n".join(lines), 1)]
        self.data = dict(task="review-window", widths=list(m.WIDTHS), ceiling_ns=m.CAP_NS,
                         project="Test", setup=setup, hashes=hashes,
                         pairs=[dict(order=["new","old"] if i%2 else ["old","new"],
                                     old=query(), new=query()) for i in range(10)])

    def test_equal_work_and_tail_regression(self):
        costs, times = m.assess(self.data)
        for pair in costs.values():
            self.assertEqual(pair["old"], pair["new"])
            self.assertEqual(pair["old"], dict(actions=1, setup=3, retries=0, lines=4,
                                                input=len(m.COMMAND), scroll=0))
        self.assertTrue(m.performance(times))
        for row in times[-2:]:
            row["new"] += 1
        self.assertFalse(m.performance(times))  # unchanged median, worse p90

    def test_reject_tampering_on_either_side(self):
        for side in ("old","new"):
            for change in (dict(code=True), dict(ns=False), dict(err="error"),
                           dict(cmd="fallback"), dict(out="인도 보류"), dict(retry=True)):
                bad = deepcopy(self.data)
                bad["pairs"][4][side][0].update(change)
                with self.assertRaises(ValueError):
                    m.assess(bad)
            for mutate in (lambda d: d["setup"][side].pop(), lambda d: d["pairs"].pop(),
                           lambda d: d["pairs"][0][side].append({}),
                           lambda d: d["pairs"][1]["order"].reverse(),
                           lambda d: d["hashes"][m.SOURCE].reverse()):
                bad = deepcopy(self.data)
                mutate(bad)
                with self.assertRaises(ValueError):
                    m.assess(bad)
