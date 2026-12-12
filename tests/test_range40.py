"""Registration only. Range declarations never stand in for an actual run."""
import unittest

from test_numeric40 import flow, pair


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
