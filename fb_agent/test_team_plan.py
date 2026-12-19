"""ORDO Team 다음 달 배치안 (수용 기준 2: 배치안·예산·인원 경고·교육 미완료자 단독 배치 금지)."""
import testenv  # noqa: F401
import os
import tempfile
import unittest
from datetime import date

import labor_data
import staffing_agent as sa
import store_calendar as sc
import store_db
import team_plan as tp


@unittest.skipUnless(labor_data.available(), "스케줄 정제 파일 없음")
class DraftTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ym = tp.draft_month()
        cls.base = tp.build(cls.ym)

    def _day(self, d, ym_rows=None):
        r = (ym_rows if ym_rows is not None else self.base.rows)
        return r[r["date"] == d]

    def test_실제_자료가_끝난_다음_달을_모든_날_모든_사람으로_짠다(self):
        end = tp.data_end()
        self.assertEqual(self.ym, f"{(date(end.year, end.month, 28) + __import__('datetime').timedelta(days=7)):%Y-%m}")
        days = tp._days(self.ym)
        people = self.base.rows["이름"].nunique()
        self.assertEqual(len(self.base.rows), len(days) * people)
        for d in days:
            if sc.is_closed(d):
                self.assertTrue((self._day(d)["종류"] == "휴무").all())

    def test_영업일마다_필요_범위_안이거나_경고(self):
        plan = sa.month_plan(self.ym)
        warned = {(w["날짜"], w["종류"]) for w in self.base.warnings}
        for _, r in plan.iterrows():
            if r["판단"] in ("휴점",):
                continue
            if r["판단"] == "부족":
                self.assertIn((r["날짜"], "인원 부족"), warned)
            self.assertNotEqual(r["판단"], "스케줄 없음")

    def test_영업일마다_정직원이_한_명_이상(self):
        warned = {w["날짜"] for w in self.base.warnings if w["종류"] == "책임자 없음"}
        for d in tp._days(self.ym):
            if sc.is_closed(d) or d in warned:
                continue
            x = self._day(d)
            self.assertTrue(((x["구분"] == "직원") & x["종류"].isin(tp.WORK)).any(), d)

    def _working_pt(self):
        r = self.base.rows
        w = r[r["종류"].isin(tp.WORK) & (r["구분"] == "PT")]
        return w.iloc[0]["이름"], w.iloc[0]["date"]

    def test_못_나오는_날은_빼고_이유를_남긴다(self):
        name, d = self._working_pt()
        dr = tp.build(self.ym, availability={name: {d: tp.UNABLE}})
        me = dr.rows[(dr.rows["이름"] == name) & (dr.rows["date"] == d)].iloc[0]
        self.assertEqual(me["종류"], "휴무")
        self.assertTrue(any(c["이름"] == name and c["날짜"] == d and c["변경"] == "뺌" for c in dr.changes))

    def test_모자라면_더_나올_수_있다고_낸_사람부터_넣는다(self):
        name, d = self._working_pt()
        x = self._day(d)
        working = x[x["종류"].isin(tp.WORK) & (x["구분"] == "PT")]["이름"].tolist()
        off = x[(x["종류"] == "휴무") & (x["구분"] == "PT")]["이름"].tolist()
        self.assertTrue(off, "그날 쉬는 PT가 있어야 하는 시험")
        av = {n: {d: tp.UNABLE} for n in working}
        av[off[-1]] = {d: tp.EXTRA}
        dr = tp.build(self.ym, availability=av)
        added = [c["이름"] for c in dr.changes if c["날짜"] == d and c["변경"].startswith("추가")]
        self.assertTrue(added, "PT가 모두 빠지면 채워야 한다")
        self.assertEqual(added[0], off[-1])

    def test_교육_미완료_신입은_동반_근무로만_필요_시간에_안_센다(self):
        d = next(x for x in tp._days(self.ym) if not sc.is_closed(x))
        days = {x: tp.EXTRA for x in tp._days(self.ym) if not sc.is_closed(x)}
        trainee = tp.build(self.ym, availability={"신입": days}, new_hires=(("신입", "PT"),), trainees=frozenset({"신입"}))
        me = trainee.rows[trainee.rows["이름"] == "신입"]
        self.assertTrue((me[me["date"] == d]["종류"] == tp.TRAINING).all())
        self.assertFalse(me["종류"].isin(tp.WORK).any())
        h = lambda dr: dr.rows[dr.rows["종류"].isin(tp.WORK) & (dr.rows["이름"] != "신입")].groupby("date")["근무시간"].sum()
        self.assertTrue((h(trainee) == h(self.base)).all(), "교육 근무가 다른 사람 배치를 바꾸면 안 된다")
        # 수료하면 일반 근무자로 채우기 후보가 된다
        done = tp.build(self.ym, availability={"신입": days}, new_hires=(("신입", "PT"),), trainees=frozenset())
        self.assertFalse((done.rows[done.rows["이름"] == "신입"]["종류"] == tp.TRAINING).any())

    def test_복귀자는_본인의_마지막_근무_패턴으로_넣는다(self):
        a = sa._actual_rows()
        last = a[a["종류"].isin(tp.WORK)].groupby("이름")["월"].max()
        name = last[last < a["월"].max()].index[0]          # 예전에 일했고 지난달엔 없던 사람
        own, per_week = tp._own_pattern(a, name)
        back = tp.build(self.ym, new_hires=((name, "PT"),))
        me = back.rows[back.rows["이름"] == name]
        if own:
            self.assertTrue(me["종류"].isin(tp.WORK).any())
            self.assertTrue(set(me[me["종류"].isin(tp.WORK)]["원문"]) <= {c for c, _h, _n in own.values()} | set(a["원문"]))
        h = lambda dr: dr.rows[dr.rows["종류"].isin(tp.WORK)].groupby("date")["근무시간"].sum()
        self.assertTrue((h(back) >= 0).all())
        # Guide 를 마치지 않았으면 같은 날들에 교육 동반 근무로만 들어간다
        tr = tp.build(self.ym, new_hires=((name, "PT"),), trainees=frozenset({name}))
        mt = tr.rows[tr.rows["이름"] == name]
        self.assertFalse(mt["종류"].isin(tp.WORK).any())
        if own:
            self.assertTrue((mt["종류"] == tp.TRAINING).any())

    def test_교육_동반_근무_휴무_신청은_인원_영향_없이_승인(self):
        d = next(x for x in tp._days(self.ym) if not sc.is_closed(x))
        tr = tp.build(self.ym, availability={"신입": {d: tp.EXTRA}}, new_hires=(("신입", "PT"),), trainees=frozenset({"신입"}))
        import unittest.mock as um
        with um.patch.object(sa, "_foh_rows", return_value=sa._actual_rows().pipe(lambda a: __import__("pandas").concat([a, tr.rows.assign(초안=True)]))):
            dec = sa.evaluate_request("신입", d, "휴무")
        self.assertEqual(dec.action, "승인")
        self.assertIn("교육", dec.reason)

    def test_신청_판단은_배치안_기준(self):
        r = self.base.rows
        on = r[r["종류"].isin(tp.WORK)].iloc[0]
        dec = sa.evaluate_request(on["이름"], on["date"], "연차")
        day_hours = float(r[(r["date"] == on["date"]) & r["종류"].isin(tp.WORK)]["근무시간"].sum())
        self.assertAlmostEqual(dec.before, day_hours)
        self.assertIn(dec.action, {"승인", "승인+연장", "대체 후 승인", "보류"})

    def test_예산을_넘으면_경고(self):
        b = tp.budget(self.ym)
        self.assertIsNotNone(b)
        self.assertFalse(tp.budget_warnings(self.ym, self.base.rows.iloc[0:0]))
        import pandas as pd
        big = pd.concat([self.base.rows] * 3, ignore_index=True)
        self.assertGreater(tp.pt_cost(big), b["기준"])
        self.assertEqual(tp.budget_warnings(self.ym, big)[0]["종류"], "예산 초과")

    def test_평소보다_많이_넣으면_근무_과다_경고(self):
        import pandas as pd
        hist = sa._actual_rows()
        r = self.base.rows
        who = r[r["종류"].isin(tp.WORK)]["이름"].iloc[0]
        big = pd.concat([r, r[r["이름"] == who]], ignore_index=True)       # 근무가 있는 한 사람의 근무를 두 배로
        names = [w["내용"].split("님")[0] for w in tp.overwork_warnings(big, hist)]
        self.assertIn(who, names)

    def test_주당_근무일은_평소를_넘지_않는다(self):
        hist = sa._actual_rows()
        weekly = tp._weekly_days(hist, date.fromisoformat(f"{self.ym}-01"))
        w = self.base.rows[self.base.rows["비고"] == "평소 패턴"]
        for (name, mon), g in w.groupby(["이름", [d - __import__("datetime").timedelta(days=d.weekday()) for d in w["date"]]]):
            self.assertLessEqual(len(g), round(weekly[name]), (name, mon))


@unittest.skipUnless(labor_data.available(), "스케줄 정제 파일 없음")
class RollingTest(unittest.TestCase):
    def test_배치안_날짜는_가장_최근_매출까지_쓴다(self):
        from unittest import mock
        sales_end, sched_end = sa.sales_history().index.max(), sa.daily_hours().index.max()
        d = sched_end + __import__("datetime").timedelta(days=3)
        with mock.patch.object(sa._sf(), "forecast", wraps=sa._sf().forecast) as f:
            sa.forecast_for(d)
            self.assertEqual(f.call_args.kwargs["horizon"], max(1, (d - sales_end).days))
            sa.forecast_for(sched_end)
            self.assertEqual(f.call_args.kwargs["horizon"], sa.HORIZON)       # 이미 짠 스케줄은 2주 전 기준 그대로

    def test_필요_인원은_범위_안(self):
        p = sa.month_plan(tp.draft_month())
        p = p[p["필요인원"].notna()]
        self.assertTrue(len(p) > 20)
        self.assertTrue(((p["필요인원_하한"] <= p["필요인원"]) & (p["필요인원"] <= p["필요인원_상한"])).all())

    def test_정제_파일이_바뀌면_다시_계산(self):
        from unittest import mock
        sa.refresh()
        sa.sales_history()
        with mock.patch.object(sa, "data_version", return_value=(("새 파일", 1),)):
            self.assertTrue(sa.refresh())
            self.assertEqual(sa.sales_history.cache_info().currsize, 0)
            self.assertFalse(sa.refresh())
        sa.refresh()


@unittest.skipUnless(labor_data.available(), "스케줄 정제 파일 없음")
class BacktestTest(unittest.TestCase):
    def test_지난달_자료로_짠_배치안이_실제와_크게_다르지_않다(self):
        r = tp.backtest("2026-11")
        self.assertLess(r["근무시간 오차(%)"], 20)
        self.assertGreaterEqual(r["사람-날 일치(%)"], 55)


class AvailabilityStoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.environ.get("ORDO_DB")
        os.environ["ORDO_DB"] = os.path.join(self.tmp.name, "t.db")

    def tearDown(self):
        os.environ.pop("ORDO_DB") if self.old is None else os.environ.__setitem__("ORDO_DB", self.old)
        self.tmp.cleanup()

    def test_제출은_달_단위로_바뀐다(self):
        a, b = date(2026, 12, 3), date(2026, 12, 4)
        store_db.set_availability("가", "2026-12", [a], [b])
        self.assertEqual(store_db.availability("2026-12"), {"가": {a: "불가", b: "가능"}})
        store_db.set_availability("가", "2026-12", [], [a])
        self.assertEqual(store_db.availability("2026-12", "가"), {"가": {a: "가능"}})
        self.assertEqual(list(store_db.availability_updated("2026-12")), ["가"])


if __name__ == "__main__":
    unittest.main()
