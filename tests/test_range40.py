"""Registration only. Range declarations never stand in for an actual run."""
import unittest

from test_numeric40 import flow, pair, start


def single_card(*conditions):
    plan=pair(conditions[0])
    plan["features"]["SIG0"]["conditions"]=list(conditions)
    plan["feature_index"]=start.feature_index(plan,plan["features"])
    return plan


class ConditionRows(unittest.TestCase):
    def test_distinct_bounds(self):
        for rows in [("온도 > -5","온도 < 5"),
                     ("온도 >= 1.5","온도 < 15"),
                     ("출력 < 5 mV","출력 > -5 mV","측정 가능할 때"),
                     ("속력 >= 10","속력 <= 10"),
                     ("거리 < 1 m","거리 < 1 mm"),
                     ("전압 >= 5 mV","전압 <= 5 MV")]:
            with self.subTest(rows=rows):
                flow.validate_features(single_card(*rows))

    def test_repeated_rows(self):
        for rows in [("온도 > -5","온도 > −5.0"),
                     ("전압 >= 5 mV","전압이 0.005 V 이상"),
                     ("거리 > 0.5 m","거리 > 50 cm","측정 가능할 때"),
                     ("길이는 3 cm부터 5 cm까지다","길이는 30 mm부터 50 mm까지다"),
                     ("수량 5개 초과","수량 6개 이상"),
                     ("잠금이 있으면 중지","잠금이 있으면 중지!"),
                     ("전압 >= 5 mV","전압 >= 5 mV!"),
                     ("신호 선택 0: 온도 > 5","온도 > 5")]:
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError,"Repeated entry"):
                flow.validate_features(single_card(*rows))

    def test_only_own_heading_is_metadata(self):
        def titled(left,right):
            plan=pair(left,right)
            for obj,title in zip(plan["objects"],["규칙 A","규칙 B"]):
                obj["title"]=title
            return plan
        for left,right in [("규칙 A: 전압이 5 mV 이상","규칙 B: 전압이 5 mV 이상"),
                           ("규칙 A：전압이 5 mV 이상","규칙 B : 전압 ≥ 0.005 V"),
                           ("SIG0: 전압이 5 mV 이상","SIG1: 전압이 5 mV 이상")]:
            with self.subTest(left=left,right=right), self.assertRaisesRegex(ValueError,"Copied|Repeated"):
                flow.validate_features(titled(left,right))
        for left,right in [("규칙 A: 전압이 5 mV 이상","규칙 B: 전압이 10 mV 이상"),
                           ("규칙 A: 전압이 5 mV 이상","규칙 B: 출력이 5 mV 이상"),
                           ("입력 A: 전압이 5 mV 이상","입력 B: 전압이 5 mV 이상"),
                           ("규칙 A의 전압이 5 mV 이상","규칙 B의 전압이 5 mV 이상")]:
            with self.subTest(left=left,right=right):
                flow.validate_features(titled(left,right))

    def test_heading_never_replaces_content_or_binding(self):
        with self.assertRaisesRegex(ValueError,"Empty feature"):
            flow.validate_features(single_card("신호 선택 0: "))
        plan=single_card("신호 선택 0: 온도 > -5","온도 < 5")
        flow.validate_features(plan)
        plan["features"]["SIG0"]["conditions"][0]="온도 > -5"
        with self.assertRaisesRegex(ValueError,"Feature binding differs"):
            flow.validate_features(plan)

    def test_equivalent_bounds_across_cards(self):
        plan=pair("전압 > -5 mV","전압 < 0.005 V")
        plan["features"]["SIG0"]["conditions"].append("전압 < 5 mV")
        plan["features"]["SIG1"]["conditions"].append("전압 > -0.005 V")
        plan["feature_index"]=start.feature_index(plan,plan["features"])
        with self.assertRaisesRegex(ValueError,"Copied|Repeated"):
            flow.validate_features(plan)
        plan["features"]["SIG1"]["conditions"][1]="전압 >= -0.005 V"
        plan["feature_index"]=start.feature_index(plan,plan["features"])
        flow.validate_features(plan)


class Intervals(unittest.TestCase):
    def test_qualitative_boundary(self):
        for a,b in [("빠르게 이동한 대상","천천히 이동한 대상"),
                    ("기준에 맞는 구역","중요한 구역"),
                    ("세로 줄을 선택한다","가로 줄을 선택한다")]:
            with self.assertRaises(flow.PendingContract):
                flow.validate_features(pair(a,b))
        flow.validate_features(pair("잠금이 있으면 중지","잠금이 없으면 중지"))
        flow.validate_features(pair("선착순 3조에 한해 허용","선착순 6조에 한해 허용"))
        self.duplicate("정책 3번은 5kg 미만이면 적용","정책 4번은 5kg 미만이면 적용")
        self.duplicate("‘갑’이라 이름 붙인 정책은 5kg 미만이면 적용",
                       "‘을’이라 이름 붙인 정책은 5kg 미만이면 적용")

    def duplicate(self, left, right):
        with self.assertRaisesRegex(ValueError, "Copied|Repeated"):
            flow.validate_features(pair(left, right))

    def test_both_ends(self):
        original="저장할 행 번호는 12부터 19까지다"
        for other in ("저장할 행 번호는 12부터 20까지다",
                      "저장할 행 번호는 13부터 19까지다",
                      "12행부터 19행까지 삭제한다"):
            flow.validate_features(pair(original,other))
        self.duplicate(original,"12행부터 19행까지 저장한다")

    def test_dimensions(self):
        original="길이는 3 cm부터 5 cm까지다"
        self.duplicate(original,"길이는 30 mm부터 50 mm까지다")
        for other in ("길이는 3 cm부터 5 s까지다","길이는 3 cm부터 상한까지다",
                      "길이는 6 cm부터 5 cm까지다","길이는 3부터 5 cm까지다"):
            with self.assertRaises(flow.PendingContract):
                flow.validate_features(pair(original,other))

    def test_quantity(self):
        self.duplicate("상자가 7개이면 발송한다","상자가 일곱 개이면 발송한다")
        flow.validate_features(pair("상자가 7개이면 발송한다","상자가 여덟 개이면 발송한다"))
        self.duplicate("표의 너비가 20 px 미만이면 제외한다",
                       "20 px보다 표의 너비가 작으면 제외한다")
        flow.validate_features(pair("표의 너비가 20 px 미만이면 제외한다",
                                    "20 px보다 표의 너비가 크면 제외한다"))
