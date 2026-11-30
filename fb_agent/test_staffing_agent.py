import unittest
from datetime import date, timedelta

import pandas as pd

import labor_data
import staffing_agent as sa


class RuleTest(unittest.TestCase):
    def test_직선_맞추기(self):
        days = [date(2025, 1, 1) + timedelta(days=i) for i in range(400)]
        sales = pd.Series([2e6 + (i % 7) * 1e6 for i in range(400)], index=days, dtype=float)
        hours = pd.DataFrame({"시간": [20 + 5 * s / 1e6 for s in sales], "인원": 5}, index=days)
        m = sa.fit(hours, sales, date(2026, 2, 1))
        a, b = m["평일"]
        self.assertAlmostEqual(a, 20, places=6)
        self.assertAlmostEqual(b, 5, places=6)

    def test_자료가_모자라면_맞추지_않는다(self):
        days = [date(2025, 1, 1) + timedelta(days=i) for i in range(30)]
        s = pd.Series(3e6, index=days)
        self.assertEqual(sa.fit(pd.DataFrame({"시간": 30.0, "인원": 4}, index=days), s, date(2025, 2, 1)), {})

    def test_범위와_판단(self):
        model = {"평일": (20.0, 5.0), "토": (60.0, 2.0), "일·공휴일": (60.0, 2.0)}
        mid, lo, hi = sa.need(model, date(2026, 11, 4), 4e6)          # 수요일
        self.assertAlmostEqual(mid, 40)
        self.assertAlmostEqual(lo, 40 * sa.BANDS["평일"][0])
        self.assertEqual(sa.judge(lo - 1, (mid, lo, hi)), "부족")
        self.assertEqual(sa.judge(hi + 1, (mid, lo, hi)), "여유")
        self.assertEqual(sa.judge(mid, (mid, lo, hi)), "적정")


@unittest.skipUnless(labor_data.available(), "스케줄 정제 파일 없음")
class RealDataTest(unittest.TestCase):
    def test_월_판단표(self):
        ym = sa.months()[-1]
        p = sa.month_plan(ym)
        self.assertEqual(p["날짜"].iloc[0], date(*map(int, ym.split("-")), 1))
        self.assertTrue(set(p["판단"]) <= {"부족", "적정", "여유", "휴점", "스케줄 없음", "판단 불가"})
        ok = p[p["판단"].isin(["부족", "적정", "여유"])]
        self.assertTrue((ok["필요_하한"] <= ok["필요_상한"]).all())

    def test_검증_기준선보다_나쁘지_않다(self):
        bt = sa.backtest(date(2026, 1, 1), date(2026, 6, 30))
        self.assertGreater(len(bt), 150)
        self.assertLessEqual(sa.wape(bt), sa.wape(bt, "habit") + 1.0)


if __name__ == "__main__":
    unittest.main()
