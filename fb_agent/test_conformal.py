import unittest

import numpy as np
import pandas as pd

import conformal as C


class BoundsTest(unittest.TestCase):
    def test_finite_sample_rank(self):
        s = np.arange(1, 100)                      # n = 99, (n+1)·0.9 = 90 → 90 번째, (n+1)·0.1 = 10 → 10 번째
        self.assertEqual(C.bounds(s, 0.8), (10.0, 90.0))

    def test_too_few_scores(self):
        self.assertIsNone(C.bounds(range(C.MIN_CAL - 1)))

    def test_ignores_nan(self):
        s = list(np.arange(1, 100)) + [np.nan, np.inf]
        self.assertEqual(C.bounds(s, 0.8), (10.0, 90.0))

    def test_coverage_on_exchangeable_data(self):
        rng = np.random.default_rng(0)
        hits = []
        for _ in range(300):
            cal, new = rng.lognormal(0, 0.3, 200), rng.lognormal(0, 0.3)
            lo, hi = C.bounds(cal, 0.8)
            hits.append(lo <= new <= hi)
        self.assertGreater(np.mean(hits), 0.74)
        self.assertLess(np.mean(hits), 0.88)


class RollingTest(unittest.TestCase):
    def _df(self):
        rng = np.random.default_rng(1)
        days = pd.date_range("2025-01-01", "2025-12-31")
        return pd.DataFrame({"date": days, "group": "평일", "pred": 100.0, "actual": 100 * rng.lognormal(0, 0.2, len(days))})

    def test_uses_only_past_periods(self):
        d = self._df()
        r = C.rolling(d, "ratio", window=3)
        self.assertEqual(pd.Timestamp(r["date"].min()), pd.Timestamp("2025-04-01"))
        # 4월 구간은 1~3월 점수만으로 정해진다 — 4월 이후 값을 바꿔도 4월 구간은 같다
        d2 = d.copy(); d2.loc[d2["date"] >= "2025-04-01", "actual"] *= 10
        r2 = C.rolling(d2, "ratio", window=3)
        apr = lambda x: x[x["date"].dt.month == 4][["lo", "hi"]].to_numpy()
        np.testing.assert_allclose(apr(r), apr(r2))

    def test_coverage_near_target(self):
        r = C.rolling(self._df(), "ratio", window=3)
        self.assertAlmostEqual(r["inside"].mean(), 0.8, delta=0.07)

    def test_scaled_interval_not_negative(self):
        d = self._df().assign(scale=50.0)
        d.loc[d.index[::2], "pred"] = 0.0
        r = C.rolling(d, "scaled", window=3)
        self.assertTrue((r["lo"] >= 0).all())


class SavedTest(unittest.TestCase):
    def test_saved_file_meets_target(self):
        res = C.load()
        if res is None:
            self.skipTest("예측구간.json 없음 — python conformal.py")
        for k in ("매출", "근무시간"):
            self.assertGreaterEqual(res[k]["포함률"], 75, k)
            self.assertLessEqual(res[k]["포함률"], 90, k)


if __name__ == "__main__":
    unittest.main()
