import testenv  # noqa: F401
import unittest

import pandas as pd

import fl_cost


@unittest.skipUnless(fl_cost.available(), "수불부 자료 없음")
class Monthly(unittest.TestCase):
    def setUp(self):
        self.m = fl_cost.monthly().set_index("월")

    def test_cost_rate_matches_ledger_cost_sheet(self):
        # 수불요약 COST비율 시트의 원재료 COST(%) 와 같은 값이어야 한다 (매출이 POS 와 같은 달)
        cost = pd.read_csv(fl_cost.LEDGER / "2026" / "2026-10" / "수불요약_COST비율_정제.csv", encoding="utf-8-sig").set_index("항목")
        self.assertAlmostEqual(self.m.loc["2026-10", "원가율"], cost.loc["COST(%)", "원재료"] * 100, delta=0.1)

    def test_fl_is_food_plus_labor(self):
        r = self.m.loc["2026-10"]
        self.assertEqual(r["FL"], r["식재료원가"] + r["인건비"])
        self.assertAlmostEqual(r["FL율"], r["원가율"] + r["인건비율"], delta=0.11)

    def test_rates_are_plausible(self):
        self.assertTrue(self.m["원가율"].between(15, 45).all())
        self.assertTrue(self.m["인건비율"].dropna().between(2, 30).all())
