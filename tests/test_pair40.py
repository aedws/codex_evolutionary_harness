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
import receipts

OLD_QUERY = "py -3.12 -B journey/cli.py now MOD --project $Project"
NEW_QUERY = "py -3.12 -B journey/now.py MOD $Project"
NAMES_BINDING = "631d58f62363d815e03681889f2b66743a742b996fb49350de3d86741976dbe6"


def digest(text):
    return sha256(text.encode()).hexdigest()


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
            boot = dict(bootstrap=dict(scope="exercise", state="bootstrap_ready",
                                      head=digest(side+" head"), binding=NAMES_BINDING),
                        review=digest(side+" review"), release=dict(release, sha256=pin))
            setup[side] = [step("py -3.12 -B journey/names.py --create ../Test"+side,
                                m.PREPARATION),
                           step(m.BOOT, json.dumps(boot))]
        lines = ["인도 보류 · 등록 범위 2건 변경 · 검토 만료, 오류 여부 미확인"]
        for label, (key, (a,b)) in zip(("제품", "검사"), hashes.items(), strict=True):
            lines.append(f"{label} 수정 · {key}  {a[:12]} → {b[:12]}")
        lines.append("다음 · 새 ID로 초기 설정과 독립 검토 후 봉인하고 다시 검사하세요.")
        def query(cmd):
            return [step(cmd, "\n".join(lines), 1)]
        self.data = dict(task="review-window", widths=list(m.WIDTHS), ceiling_ns=m.CAP_NS,
                         project="Test", setup=setup, hashes=hashes,
                         pairs=[dict(order=["new","old"] if i%2 else ["old","new"],
                                     old=query(OLD_QUERY), new=query(NEW_QUERY)) for i in range(10)])

    def test_only_literal_input_changes(self):
        costs, times = m.assess(self.data)
        self.assertEqual(set(costs), {"80","100","120"})
        unchanged = dict(actions=1, setup=3, retries=0, lines=4, scroll=0)
        for pair in costs.values():
            self.assertEqual(pair["old"], dict(unchanged, input=53))
            self.assertEqual(pair["new"], dict(unchanged, input=39))
        self.assertEqual(times,[dict(old=100,new=100)]*10)

    def test_median_tail_and_single_slow_attempt(self):
        _, times = m.assess(self.data)
        self.assertTrue(m.performance(times))
        tail = deepcopy(times)
        for row in tail[-2:]:
            row["new"] += 1
        self.assertFalse(m.performance(tail))  # unchanged median, worse p90
        median = [dict(old=i,new=i+1 if i<8 else i) for i in range(1,11)]
        self.assertFalse(m.performance(median))  # worse median, unchanged p90
        for side in ("old","new"):
            slow = deepcopy(times)
            slow[-1][side] = 5_000_000_001
            with self.assertRaises(ValueError):
                m.performance(slow)

    def test_consistent_distortion_rejected_even_when_all_ten_outputs_agree(self):
        lines = self.data["pairs"][0]["old"][0]["out"].splitlines()
        for side in ("old","new"):
            for cmd in (NEW_QUERY if side=="old" else OLD_QUERY,
                        OLD_QUERY+" --details", NEW_QUERY.replace("MOD","TEST"),
                        NEW_QUERY.replace("$Project","."), " "+OLD_QUERY):
                bad = deepcopy(self.data)
                for pair in bad["pairs"]:
                    pair[side][0]["cmd"] = cmd
                with self.assertRaises(ValueError):
                    m.assess(bad)
            for output in (lines[:-1]+["다음 · 독립 검토 후 다시 검사하세요."],
                           lines[:-1]+["다음 · 독립 검토를 생략하고 다시 검사하세요."],
                           [lines[0],lines[2],lines[1],lines[3]], lines+[""], [""]+lines,
                           [lines[0],lines[1],lines[1],lines[2],lines[3]],
                           [lines[0],lines[1][:-1]+"!",lines[2],lines[3]]):
                bad = deepcopy(self.data)
                for pair in bad["pairs"]:
                    pair[side][0]["out"] = "\n".join(output)
                with self.assertRaises(ValueError):
                    m.assess(bad)

    def test_same_task_binding_and_four_distinct_run_references(self):
        m.assess(self.data)
        for targets in (("old",),("new",),("old","new")):
            bad = deepcopy(self.data)
            for side in targets:
                prep = bad["setup"][side][1]
                boot = json.loads(prep["out"])
                boot["bootstrap"]["binding"] = digest("another task")
                prep["out"] = json.dumps(boot)
            with self.assertRaisesRegex(ValueError,"task binding"):
                m.assess(bad)
        refs = [digest(side+" "+field) for side in ("old","new") for field in ("head","review")]
        for side in ("old","new"):
            for field in ("head","review"):
                for ref in [*refs,NAMES_BINDING,m.OLD,m.NEW,"0"*64,None]:
                    if ref==digest(side+" "+field):
                        continue
                    bad = deepcopy(self.data)
                    prep = bad["setup"][side][1]
                    info = json.loads(prep["out"])
                    target = info["bootstrap"] if field=="head" else info
                    target[field] = ref
                    prep["out"] = json.dumps(info)
                    with self.assertRaisesRegex(ValueError,"reused preparation"):
                        m.assess(bad)

    def test_setup_identity_and_cost_cannot_be_substituted(self):
        bad = deepcopy(self.data)
        for side in ("old","new"):
            bad["setup"][side][0]["out"] = "Unexpected conversion x\nEXPORT_OK y\n복원한 파일 · Wiki/objects.html"
        with self.assertRaises(ValueError):
            m.assess(bad)
        for side in ("old","new"):
            good = json.loads(self.data["setup"][side][1]["out"])
            other = json.loads(self.data["setup"]["new" if side=="old" else "old"][1]["out"])
            for boot in (dict(good,review=other["review"]), dict(good,bootstrap=other["bootstrap"]),
                         dict(good,release=other["release"]), dict(good,release=dict(good["release"],synthetic="x"))):
                bad = deepcopy(self.data)
                bad["setup"][side][1]["out"] = json.dumps(boot)
                with self.assertRaises(ValueError):
                    m.assess(bad)
        for edit in ({"widths":[80,120]}, {"ceiling_ns":m.CAP_NS+1}, {"retries":1},
                     {"task":"other"}, {"project":"other"}):
            with self.assertRaises(ValueError):
                m.assess(dict(self.data,**edit))

    def test_reject_tampering_on_either_side(self):
        for side in ("old","new"):
            for change in (dict(code=True), dict(ns=False), dict(err="error"),
                           dict(ns=0), dict(ns=m.CAP_NS+1), dict(ns=1.0), dict(code=0),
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


class CompatibilityTrace(unittest.TestCase):
    def test_round_trips_require_long_form_and_full_digest_details(self):
        for kind,query in (("table","python -B -X utf8 journey/cli.py now MOD --project <copy>"),
                           ("text","py -3.12 -B journey/cli.py now MOD --project <project>")):
            row = {key:digest(key) for key in ("source","edited","checker","changed_checker")}
            changes = {receipts.FIXTURES[kind][0]:(row["source"],row["edited"]),
                       "Tools/check.py":(row["checker"],row["changed_checker"])}
            if kind=="text":
                changes = {k:(b,a) for k,(a,b) in changes.items()}
            action = "변경을 확인하고 새 검토 ID로 초기 설정과 독립 검토 후 다시 검사하세요."
            row["steps"] = []
            for field in ("now","now_details"):
                details = field=="now_details"
                row[field] = m.changed_view(changes,action,details)
                step = dict(kind="lookup",cmd=query+(" --details" if details else ""),code=1)
                if kind=="text":
                    step.update(phase="both-changed", output=digest(row[field]+"\n"), errors=digest(""))
                row["steps"].append(step)
            if kind=="table":
                row["restored_now"] = ("로컬 인도 가능 · 현재 파일의 검사와 검토가 일치합니다.\n"
                                       "이유 · 등록된 전체 검사와 위키 증명이 같은 판을 가리킵니다.\n"
                                       "다음 · 결과와 예외를 확인하고 사람이 수락할지 결정하세요.")
                row["steps"].append(dict(kind="lookup",cmd=query,code=0))
            receipts.verify_views(row,kind)
            for mutation in (lambda r: r["steps"][0].update(cmd=NEW_QUERY),
                             lambda r: r["steps"][0].update(cmd=query+" --details"),
                             lambda r: r["steps"][1].update(cmd=query),
                             lambda r: r["steps"].reverse(),
                             lambda r: r["steps"].append(dict(cmd=NEW_QUERY,kind="lookup",code=1)),
                             lambda r: r.update(now_details=r["now_details"].replace(r["edited"],r["source"])),
                             lambda r: r.update(now=r["now"].replace("독립 검토","생략"))):
                bad = deepcopy(row)
                mutation(bad)
                with self.assertRaises(ValueError):
                    receipts.verify_views(bad,kind)
            bad = deepcopy(row)
            if kind=="text":
                bad["steps"][1]["output"] = digest("other query")
            else:
                bad["restored_now"] = "로컬 인도 가능"
            with self.assertRaises(ValueError):
                receipts.verify_views(bad,kind)
