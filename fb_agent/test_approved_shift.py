"""승인한 신청이 직원·관리자 스케줄에 보이는지."""
import testenv  # noqa: F401
import os
import tempfile
import unittest
from datetime import date

import approved_shift
import staffing_agent as sa
import store_db
import team_plan


class Applied(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        old = os.environ.get("ORDO_DB")
        self.addCleanup(lambda: os.environ.pop("ORDO_DB") if old is None else os.environ.__setitem__("ORDO_DB", old))
        os.environ["ORDO_DB"] = os.path.join(d.name, "t.db")
        self.rows = sa._foh_rows()
        day = self.rows[self.rows["초안"].astype(bool)]
        for d_, g in day.groupby("date"):
            on, off = g[g["종류"] == "근무"], g[g["종류"] == "휴무"]
            if len(on) and len(off):
                self.day, self.who, self.sub = d_, on.iloc[0], off.iloc[0]["이름"]
                return
        self.fail("근무와 휴무가 함께 있는 날이 없음")

    def approve(self, name, kind, sub="", cut=0.0, ok=True):
        store_db.add_request(name, self.day, kind, cut)
        r = store_db.requests(store_db.PENDING)[-1]
        self.assertTrue(store_db.decide(r["id"], ok, "점장", "", sub, 0.0))

    def at(self, rows, name):
        g = rows[(rows["date"] == self.day) & (rows["이름"] == name)]
        self.assertEqual(len(g), 1)
        return g.iloc[0]

    def test_휴무_승인이면_쉬는_날이_되고_원본은_그대로(self):
        self.approve(self.who["이름"], "휴무")
        x = self.at(approved_shift.apply(self.rows), self.who["이름"])
        self.assertEqual((x["종류"], x["근무시간"], x["변경"]), ("휴무", 0.0, "휴무 승인"))
        self.assertEqual(self.at(sa._foh_rows(), self.who["이름"])["종류"], "근무")     # 필요 인원 판단은 adjustments 로 따로 더한다

    def test_대체_근무자는_같은_코드로_들어간다(self):
        self.approve(self.who["이름"], "연차", self.sub)
        rows = approved_shift.apply(self.rows)
        self.assertEqual(self.at(rows, self.who["이름"])["종류"], "연차")
        x = self.at(rows, self.sub)
        self.assertEqual((x["원문"], x["종류"], x["근무시간"]), (self.who["원문"], "근무", self.who["근무시간"]))
        self.assertIn(self.who["이름"], x["변경"])

    def test_그날_칸이_없던_대체자도_들어간다(self):
        self.approve(self.who["이름"], "휴무", self.sub)
        rows = self.rows[~((self.rows["date"] == self.day) & (self.rows["이름"] == self.sub))]
        self.assertEqual(self.at(approved_shift.apply(rows), self.sub)["원문"], self.who["원문"])

    def test_단축은_시간만_줄인다(self):
        self.approve(self.who["이름"], "단축", cut=2.0)
        x = self.at(approved_shift.apply(self.rows), self.who["이름"])
        self.assertEqual((x["종류"], x["근무시간"]), ("근무", self.who["근무시간"] - 2))

    def test_대기와_반려는_바꾸지_않는다(self):
        self.approve(self.who["이름"], "휴무", ok=False)
        store_db.add_request(self.sub, self.day, "연차")
        self.assertFalse((approved_shift.apply(self.rows)["변경"] != "").any())

    def test_관리자_배치안_표에도_보인다(self):
        from views.team import roster_rows
        self.approve(self.who["이름"], "휴무", self.sub)
        import pandas as pd
        _, out = roster_rows(team_plan.current())
        cell = {r["이름"]: r["cells"][pd.Timestamp(self.day)] for r in out}
        self.assertEqual(cell[self.who["이름"]][1], "휴무")
        self.assertEqual(cell[self.sub][0], self.who["원문"])


if __name__ == "__main__":
    unittest.main()
