"""ts_models: 고정 모수 한 걸음 앞 예측이 손으로 계산한 값과 같은지 (statsmodels 없이 돈다)."""
import unittest

import numpy as np

import ts_models as TM


class OneStep(unittest.TestCase):
    def test_paths_are_one_longer_and_use_only_the_past(self):
        y = np.array([3.0, 5.0, 4.0, 6.0, 2.0, 7.0, 5.0, 4.0, 6.0])
        for name, p in [("SES", dict(alpha=0.3, l0=4.0)), ("ARMA11", dict(c=1.0, phi=0.5, theta=0.2)), ("Croston", dict(alpha=0.2)), ("TSB", dict(alpha=0.2, beta=0.1))]:
            path = TM.run(name, p, y)
            self.assertEqual(len(path), len(y) + 1)
            changed = y.copy(); changed[5:] = 100.0                         # 뒤쪽 값을 바꿔도 앞쪽 예측은 그대로
            np.testing.assert_allclose(TM.run(name, p, changed)[:6], path[:6])

    def test_ses_by_hand(self):
        path = TM.ses([10.0, 20.0], alpha=0.5, l0=10.0)
        np.testing.assert_allclose(path, [10.0, 10.0, 15.0])

    def test_damped_holt_follows_a_trend_but_flattens(self):
        y = np.arange(1.0, 21.0)
        path = TM.holt(y, alpha=0.8, beta=0.3, phi=0.9, l0=1.0, b0=1.0)
        self.assertGreater(path[-1], y[-1] - 1)                            # 추세를 따라간다
        self.assertLess(path[-1], y[-1] + 1)                               # 감쇠라 크게 넘지 않는다

    def test_weekly_season_is_reproduced(self):
        y = np.tile([1.0, 1.0, 1.0, 1.0, 1.0, 5.0, 5.0], 8)
        path = TM.hw7(y, alpha=0.1, gamma=0.3, l0=2.0, s0=[-1, -1, -1, -1, -1, 3, 3])
        np.testing.assert_allclose(path[-8:-1], y[-7:], atol=0.2)           # 마지막 주의 요일 모양을 맞힌다

    def test_croston_is_the_size_when_an_order_happens(self):
        path = TM.croston([0, 0, 4, 0, 0, 4, 0, 8], alpha=0.5)
        self.assertTrue(np.isnan(path[2]))                                 # 첫 발주 전에는 값이 없다
        np.testing.assert_allclose(path[[3, 6, 8]], [4.0, 4.0, 6.0])        # 0 인 날은 크기를 바꾸지 않는다

    def test_tsb_decays_when_orders_stop(self):
        path = TM.tsb([5, 5, 5, 0, 0, 0, 0, 0, 0, 0], alpha=0.2, beta=0.3)
        self.assertAlmostEqual(path[3], 5.0)
        self.assertLess(path[-1], 1.0)                                     # 발주가 끊기면 예측도 줄어든다 (Croston 은 5 그대로)

    def test_ar1_year_uses_the_next_time_point(self):
        t = np.arange(5) / 52.0
        path = TM.ar1_year([1.0, 1.0, 1.0, 1.0], c=1.0, phi=0.0, beta=[0, 0, 0, 0], t_years=t)
        np.testing.assert_allclose(path, 1.0)

    def test_unknown_model(self):
        with self.assertRaises(ValueError):
            TM.run("없는모델", {}, [1.0])


class SameAsStatsmodels(unittest.TestCase):
    """qty_fit 이 statsmodels 로 학습한 모수를 넣으면 statsmodels 의 한 걸음 앞 예측과 같은 값이 나와야 한다 (statsmodels 가 있을 때만)."""

    def test_parity(self):
        try:
            from statsmodels.tsa.holtwinters import ExponentialSmoothing
            from statsmodels.tsa.statespace.sarimax import SARIMAX
            import qty_fit as QF
        except ImportError:
            self.skipTest("statsmodels 없음 (requirements-fit.txt)")
        rng = np.random.default_rng(0)
        t = np.arange(300)
        y = np.maximum(0, 10 + 0.01 * t + 3 * np.sin(2 * np.pi * t / 7) + rng.normal(0, 1.5, len(t)))
        ref = {"SES": ExponentialSmoothing(y, initialization_method="estimated").fit().fittedvalues,
               "Holt": ExponentialSmoothing(y, trend="add", damped_trend=True, initialization_method="estimated").fit().fittedvalues,
               "HW7": ExponentialSmoothing(y, seasonal="add", seasonal_periods=7, initialization_method="estimated").fit().fittedvalues,
               "ARMA11": SARIMAX(y, order=(1, 0, 1), trend="c").fit(disp=False).fittedvalues}
        for name, sm in ref.items():
            burn = 30 if name == "ARMA11" else 0                           # ARMA 는 앞 오차 0 에서 출발해 처음 몇 칸만 칼만 필터 값과 다르다
            np.testing.assert_allclose(TM.run(name, QF.fit_params(name, y), y)[burn:-1], np.asarray(sm)[burn:], atol=1e-3, err_msg=name)


if __name__ == "__main__":
    unittest.main()
