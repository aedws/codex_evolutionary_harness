"""Boundary cases for a two-channel signal selector in an isolated project."""
import unittest

import test_flow as fixture

flow, records, start = fixture.flow, fixture.records, fixture.start


def signal(condition):
    return dict(inputs=["부호 있는 신호"], outputs=["선택한 위치"], conditions=[condition],
                effects=["순서 유지"], exceptions=["비수치 거절"], recovery=["원본 재검사"],
                unknown=["실제 잡음 분포"])


def pair(*conditions):
    objects = [dict(id=f"SIG{i}", title=f"신호 선택 {i}", tests=["CHECK"], type="Module")
               for i in range(len(conditions))]
    cards = {obj["id"]: signal(condition) for obj, condition in zip(objects, conditions)}
    plan = dict(objects=objects, features=cards)
    plan["feature_index"] = start.feature_index(plan, cards)
    return plan


class Thresholds(unittest.TestCase):
    def test_registration(self):
        a, b = "절댓값 >= 5 mV", "절댓값 >= 10 mV"
        for conditions in [(a,), (b,), (a,b), (a,"절댓값 > 5 mV"), ("절댓값 5 이상","절댓값 10 이상")]:
            with self.subTest(conditions=conditions):
                flow.validate_features(pair(*conditions))

    def test_aliases(self):
        for a,b in [("절댓값 5초 이상","절댓값 5000밀리초 이상"),
                    ("절댓값 >= 5 mV","절댓값 ≥ 0.005 V"),
                    ("절댓값 >= 5 mV","절댓값 5 mV 이상"),
                    ("조건 1","조건 2"), ("신호 선택 0","신호 선택 1"),
                    ("절댓값 5 이상","절댓값 5 이상")]:
            with self.subTest(a=a,b=b), self.assertRaises(ValueError):
                flow.validate_features(pair(a,b))

    def test_contract_integrity(self):
        for change in [lambda p: p.pop("features"), lambda p: p["features"].pop("SIG1"),
                       lambda p: p["features"]["SIG0"].update(inputs=[" "]),
                       lambda p: p["features"]["SIG0"].update(conditions=["절댓값 8 이상"])]:
            p = pair("절댓값 5 이상","절댓값 10 이상")
            change(p)
            self.assertRaises(ValueError, flow.validate_features, p)
        self.assertRaises(ValueError, flow.unique_fields, [("SIG1",{}),("SIG1",{})])

    def test_signal_execution(self):
        for template in ("절댓값 >= {} mV","전압이 {} mV 이상","대기 시간 {}초 이상"):
            with self.subTest(template=template):
                self.boundary(template)

    def boundary(self,template):
        app = fixture.Workflow()
        self.addCleanup(app.doCleanups)
        app.setUp()
        p = app.plan
        module = next(o for o in p["objects"] if o["id"]=="MOD")
        p["objects"].append(dict(module,id="HIGH",title="큰 신호"))
        p["relations"].append(["HIGH","compares","MOD","confirmed_by_test"])
        p["features"].update(MOD=signal(template.format(5)), HIGH=signal(template.format(10)))
        p["feature_index"] = start.feature_index(p,p["features"])
        app.write_plan()
        program = b"def select(x, limit): return abs(x) >= limit\n"
        if not template.startswith("절댓값"):program=program.replace(b"abs(x)",b"x")
        app.code.write_bytes(program)
        app.checker.write_text("""import json
from pathlib import Path
exec(Path("Build/app.txt").read_bytes())
cards = json.loads(Path("Work/project.json").read_bytes())["features"]
import re
limits = [int(re.search("[0-9]+",cards[k]["conditions"][0])[0]) for k in ("MOD","HIGH")]
actual = [[select(x,t) for t in limits] for x in (4,5,9,10)]
if actual != [[False,False],[True,False],[True,False],[True,True]]:
    raise ValueError(actual)
print("ACTUAL_OK", actual)
""")
        rule = flow.contract(app.root, flow.load_plan(app.root))
        (app.root/"Work/policy.json").write_bytes(records.canonical(rule))
        flow.execute(app.root)
        html = (app.root/"Wiki/objects.html").read_text(encoding="utf8")
        for token in ('id="HIGH"', 'id="MOD"', template.format(5).replace('>', '&gt;'), template.format(10).replace('>', '&gt;')):
            self.assertIn(token,html)
        app.code.write_bytes(program.replace(b">=",b">"))
        self.assertRaises(ValueError,flow.verify,app.root)
        self.assertRaises(ValueError,flow.execute,app.root)
        app.code.write_bytes(program)
        self.assertEqual(flow.execute(app.root),flow.verify(app.root))
