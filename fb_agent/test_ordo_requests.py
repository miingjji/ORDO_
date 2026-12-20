"""직원 신청 → 관리자 대기열 연동 (수용 기준 2)."""
import testenv  # noqa: F401
import os
import tempfile
import unittest
from datetime import date, timedelta
from unittest import mock

from streamlit.testing.v1 import AppTest

import accounts
import labor_data
import staffing_agent as sa
import store_db

D = date(2026, 11, 20)


class TempDB(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.environ.get("ORDO_DB")
        os.environ["ORDO_DB"] = os.path.join(self.tmp.name, "t.db")

    def tearDown(self):
        os.environ.pop("ORDO_DB") if self.old is None else os.environ.__setitem__("ORDO_DB", self.old)
        self.tmp.cleanup()


class StoreTest(TempDB):
    def test_신청은_대기로_들어오고_승인_전에는_근무시간이_안_바뀐다(self):
        self.assertTrue(store_db.add_request("가", D, "연차"))
        [r] = store_db.requests(store_db.PENDING)
        self.assertEqual((r["name"], r["day"], r["status"]), ("가", D, "대기"))
        self.assertEqual(store_db.adjustments(), {})

    def test_승인과_반려는_대기에만_한_번(self):
        store_db.add_request("가", D, "연차")
        store_db.add_request("나", D, "휴무")
        a, b = store_db.requests(store_db.PENDING)
        self.assertTrue(store_db.decide(a["id"], True, "점장", "대체 후 승인", "다", -3.0))
        self.assertFalse(store_db.decide(a["id"], False, "점장"))
        self.assertTrue(store_db.decide(b["id"], False, "점장", "보류", "다", -8.0))
        self.assertEqual(store_db.adjustments(), {D: -3.0})          # 반려는 근무시간을 바꾸지 않는다
        self.assertEqual(store_db.unavailable(D), {"가", "다"})

    def test_같은_날_중복_신청은_막고_취소하면_다시_된다(self):
        store_db.add_request("가", D, "연차")
        self.assertFalse(store_db.add_request("가", D, "휴무"))
        rid = store_db.requests()[0]["id"]
        self.assertFalse(store_db.cancel(rid, "나"))                  # 남의 신청은 못 지운다
        self.assertTrue(store_db.cancel(rid, "가"))
        self.assertTrue(store_db.add_request("가", D, "휴무"))

    def test_시연_계정_번호는_DB가_비어도_살아나고_발급한_번호를_덮지_않는다(self):
        from unittest.mock import patch
        with patch.dict(os.environ, {"DEMO_STAFF": "가", "DEMO_PIN": "2468"}):
            accounts.ensure_demo_pin()
            self.assertTrue(store_db.check_pin("가", "2468"))
            self.assertFalse(store_db.check_pin("가", ""))
            store_db.set_pin("가", "1357")
            accounts.ensure_demo_pin()
            self.assertTrue(store_db.check_pin("가", "1357"))
        with patch.dict(os.environ, {"DEMO_STAFF": "나", "DEMO_PIN": "12"}):
            accounts.ensure_demo_pin()
            self.assertFalse(store_db.check_pin("나", "12"))

    def test_접속_번호(self):
        store_db.set_pin("가", "1234")
        self.assertTrue(store_db.check_pin("가", "1234"))
        self.assertFalse(store_db.check_pin("가", "0000"))
        self.assertFalse(store_db.check_pin("나", "1234"))
        with self.assertRaises(ValueError):
            store_db.set_pin("가", "12")


APP = "app.py"
ADMIN = ("import streamlit as st\nfrom state import init_state\ninit_state()\nimport views\nfrom menu import get_leaf\n"
         "views.render(get_leaf('hr-swap'))\n")


@unittest.skipUnless(labor_data.available(), "스케줄 정제 파일 없음")
class AppFlowTest(TempDB):
    def _login_staff(self, name, pin):
        at = AppTest.from_file(APP, default_timeout=120)
        at.query_params["who"] = "staff"
        at.run()
        at.text_input(key="staff_login_name").input(name)
        at.text_input(key="staff_login_pin").input(pin)
        next(b for b in at.button if b.label == "로그인").click()
        return at.run()

    def test_시작_화면은_관리자와_직원이_다르다(self):
        keys = lambda at: {t.key for t in at.text_input}
        at = AppTest.from_file(APP, default_timeout=120).run()         # 컴퓨터로 열면 관리자
        self.assertNotIn("staff_login_pin", keys(at))
        at.button(key="to_staff").click().run()
        self.assertFalse(at.exception)
        self.assertEqual(keys(at), {"staff_login_name", "staff_login_pin"})
        at.button(key="to_admin").click().run()
        self.assertNotIn("staff_login_pin", keys(at))
        with mock.patch("viewport.ua_mobile", return_value=True), mock.patch("auth_ui.ua_mobile", return_value=True):
            phone = AppTest.from_file(APP, default_timeout=120).run()  # 휴대폰으로 열면 직원
        self.assertIn("staff_login_pin", keys(phone))

    def test_틀린_번호는_못_들어온다(self):
        name = accounts.staff_roster()[0]["name"]
        store_db.set_pin(name, "1234")
        at = self._login_staff(name, "9999")
        self.assertTrue(at.error)
        self.assertIsNone(at.session_state["user"])

    def test_직원_신청이_대기열에_뜨고_관리자_승인으로_확정(self):
        name = next(s["name"] for s in accounts.staff_roster() if s["dept"] == "FOH")
        store_db.set_pin(name, "1234")
        staff = self._login_staff(name, "1234")
        self.assertEqual(staff.session_state["user"]["role"], "staff")
        self.assertEqual(len(staff.sidebar.button), 0)               # 관리자 메뉴가 없다
        for tab in ("홈", "스케줄", "교육", "소식", "채팅"):                    # 아래 탭을 모두 열어 본다
            staff.session_state["staff_nav"] = tab
            staff.run()
            self.assertFalse(staff.exception, tab)
        staff.session_state["staff_nav"] = "스케줄"                  # 주 넘기기
        staff.run()
        staff.button(key="wk_prev").click().run()
        self.assertFalse(staff.exception)
        staff.session_state["staff_nav"] = "교육"                     # 교육 첫 화면 → 배우는 화면
        staff.run()
        staff.button(key="g_start").click().run()
        self.assertFalse(staff.exception)
        staff.button(key="g_close").click().run()
        self.assertFalse(staff.exception)
        staff.session_state["staff_nav"] = "신청"
        staff.run()
        staff.button(key="staff_send").click().run()
        self.assertFalse(staff.exception)
        [r] = store_db.requests(store_db.PENDING)
        self.assertEqual(r["name"], name)
        self.assertEqual(store_db.chat()[-1]["kind"], "request")        # 채팅방에 신청 알림이 올라간다
        staff.session_state["staff_nav"] = "채팅"
        staff.run()
        staff.chat_input(key="staff_chat").set_value("내일 대타 가능해요").run()
        self.assertEqual(store_db.chat()[-1]["body"], "내일 대타 가능해요")

        admin = AppTest.from_string(ADMIN, default_timeout=120).run()
        self.assertFalse(admin.exception)
        self.assertEqual(store_db.requests()[0]["status"], "대기")    # 화면을 연 것만으로는 확정되지 않는다
        admin.button(key=f"hr_req_승인_{r['id']}").click().run()
        self.assertEqual(store_db.requests()[0]["status"], "승인")
        self.assertEqual(store_db.chat()[-1]["kind"], "decision")       # 승인 결과도 채팅방에

    def test_대기_신청이_여러_건이어도_추천이_모두_뜬다(self):
        r = sa._foh_rows()
        on = r[(r["월"] == "2026-11") & (r["종류"] == "근무") & r["집계"]].head(3)
        for _, x in on.iterrows():
            store_db.add_request(x["이름"], x["date"], "연차")
        admin = AppTest.from_string(ADMIN, default_timeout=120).run()
        self.assertFalse(admin.exception)
        self.assertEqual(sum("에이전트 판단" in m.value for m in admin.markdown), 3)


if __name__ == "__main__":
    unittest.main()
