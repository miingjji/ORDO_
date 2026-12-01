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


class CandidateTest(unittest.TestCase):
    def _rows(self):
        day = date(2026, 11, 18)
        mon = day - timedelta(days=day.weekday())
        recs = []
        def add(name, kind, d, k, h):
            recs.append({"이름": name, "구분": kind, "date": d, "날짜": f"{d}", "월": f"{d:%Y-%m}", "종류": k, "근무시간": h, "집계": True})
        add("가", "PT", day, "휴무", 0.0)          # 그 주 10시간 → 9.5 더하면 주휴 생김
        add("가", "PT", mon, "근무", 10.0)
        add("나", "PT", day, "휴무", 0.0)          # 그 주 20시간 → 이미 주휴 있음
        add("나", "PT", mon, "근무", 20.0)
        add("다", "직원", day, "휴무", 0.0)        # 이번 달 170시간 → OT
        add("다", "직원", date(2026, 11, 2), "근무", 170.0)
        add("라", "PT", day, "연차", 0.0)          # 휴무가 아니면 후보 아님
        return pd.DataFrame(recs), day

    def test_문제_적은_순(self):
        rows, day = self._rows()
        cs = sa.candidates(day, 9.5, exclude="X", rows=rows)
        self.assertEqual([c.name for c in cs], ["나", "가", "다"])
        self.assertEqual(cs[1].flags, ["주휴 새로 생김"])
        self.assertTrue(cs[2].flags[0].startswith("월 174시간 초과"))
        self.assertIsNone(cs[2].extra_cost)
        # 나: 20h → 29.5h, 주휴 4 → 5.9h
        self.assertAlmostEqual(cs[0].extra_cost, 9.5 * 10400 + (29.5 / 40 * 8 - 20 / 40 * 8) * 10400)


@unittest.skipUnless(labor_data.available(), "스케줄 정제 파일 없음")
class RequestTest(unittest.TestCase):
    def test_근무_없는_날은_변경_없음(self):
        rows = sa._foh_rows()
        off = rows[(rows["종류"] == "휴무") & rows["집계"]].iloc[-1]
        self.assertEqual(sa.evaluate_request(off["이름"], off["date"], "휴무").action, "변경 없음")

    def test_판단은_다섯_가지_중_하나(self):
        rows = sa._foh_rows()
        on = rows[(rows["종류"] == "근무") & rows["집계"] & (rows["월"] == sa.months()[-1])].head(6)
        for _, r in on.iterrows():
            d = sa.evaluate_request(r["이름"], r["date"], "연차")
            self.assertIn(d.action, {"승인", "승인+연장", "대체 후 승인", "보류"})
            self.assertAlmostEqual(d.after, d.before - d.lost_hours)


class GoalTest(unittest.TestCase):
    def _plan(self):
        d = [date(2026, 11, 2), date(2026, 11, 3), date(2026, 11, 4)]
        return pd.DataFrame({"날짜": d, "스케줄시간": [40.0, 30.0, None], "필요_중앙": [40.0, 40.0, 40.0],
                             "필요_하한": [32.0, 32.0, 32.0], "필요_상한": [50.0, 50.0, 50.0], "판단": ["적정", "부족", "스케줄 없음"]})

    def test_처리한_신청을_반영해_다시_판단(self):
        p = sa.apply_adjust(self._plan(), {date(2026, 11, 2): -9.5, date(2026, 11, 3): +4.0, date(2026, 11, 4): -5.0})
        self.assertEqual(list(p["판단"]), ["부족", "적정", "스케줄 없음"])
        g = sa.goal_status(p)
        self.assertEqual((g["부족"], g["판단"], g["달성"]), (1, 2, False))

    def test_추천대로_vs_그냥_승인(self):
        dec = sa.Decision("대체 후 승인", "", "가", date(2026, 11, 2), "연차", lost_hours=9.5, before=40.0, after=30.5, rng=(40, 32, 50))
        self.assertEqual((sa.delta_if(dec), sa.delta_if(dec, follow=False)), (0.0, -9.5))
        dec.action = "승인+연장"
        self.assertAlmostEqual(dec.before + sa.delta_if(dec), 32.0)      # 하한까지 연장
        dec.action = "보류"
        self.assertEqual(sa.delta_if(dec), 0.0)
