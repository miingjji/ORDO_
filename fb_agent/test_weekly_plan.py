"""weekly_plan: 저장된 모델 설정으로 다음 주 예상 발주를 만드는 규칙 (합성 자료, 실제 자료·매출 예측에 의존하지 않는다)."""
import unittest
from datetime import date

import numpy as np
import pandas as pd

import weekly_plan as WP


def cfg(model="SES", params=None, group="농산물", react=(0.0, 0.0)):
    return {"학습끝": "2025-12-31", "범위": [0.5, 2.0], "매출반응": {group: list(react)},
            "품목": [dict(코드="A", 품목="대파", 단위="팩", 군=group, 시작="2025-01-06", 모델=model, 이유="시험", 모수=params or dict(alpha=0.5, l0=10.0))]}


def weeks(values, start="2025-01-06"):
    return pd.DataFrame({"A": values}, index=pd.date_range(start, periods=len(values), freq="7D"))


class Plan(unittest.TestCase):
    def test_uses_only_weeks_before_the_target(self):
        wk = weeks([10.0] * 20 + [999.0] * 5)
        p = WP.plan(date(2025, 5, 26), cfg(), wk, signal=(0.0, 0.0))     # 21번째 주(5/26) 예측 → 999 는 아직 모른다
        self.assertAlmostEqual(p.iloc[0]["예상발주"], 10.0)

    def test_sales_reaction_moves_the_forecast(self):
        wk = weeks([10.0] * 20)
        up = WP.plan(date(2025, 5, 26), cfg(react=(0.0, 0.5)), wk, signal=(0.0, 0.4))   # 다음 주 매출 +40% 예상, 반응 0.5
        self.assertAlmostEqual(up.iloc[0]["매출보정"], float(np.exp(0.2)))
        self.assertAlmostEqual(up.iloc[0]["예상발주"], 10.0 * float(np.exp(0.2)))

    def test_sales_reaction_is_capped(self):
        wk = weeks([10.0] * 20)
        p = WP.plan(date(2025, 5, 26), cfg(react=(3.0, 0.0)), wk, signal=(1.0, 0.0))
        self.assertAlmostEqual(p.iloc[0]["매출보정"], float(np.exp(WP.ADJ_CAP)))

    def test_runaway_trend_is_clipped_to_twice_the_recent_mean(self):
        wk = weeks([10.0] * 20)
        p = WP.plan(date(2025, 5, 26), cfg("Holt", dict(alpha=0.5, beta=0.0, phi=1.0, l0=10.0, b0=50.0)), wk, signal=(0.0, 0.0))
        self.assertAlmostEqual(p.iloc[0]["예상발주"], 20.0)
        self.assertTrue(p.iloc[0]["범위적용"])

    def test_needs_eight_weeks_of_history(self):
        wk = weeks([10.0] * 7)
        self.assertTrue(WP.plan(date(2025, 2, 24), cfg(), wk, signal=(0.0, 0.0)).empty)

    def test_weekly_keeps_only_full_weeks(self):
        t = pd.DataFrame({"A": 1.0}, index=pd.date_range("2025-01-01", "2025-01-19"))   # 수요일 시작, 일요일 끝
        w = WP.weekly(t)
        self.assertEqual(list(w.index), [pd.Timestamp("2025-01-06"), pd.Timestamp("2025-01-13")])
        self.assertEqual(list(w["A"]), [7.0, 7.0])


if __name__ == "__main__":
    unittest.main()
