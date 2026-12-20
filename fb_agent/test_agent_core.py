"""운영 에이전트 · 답변 도구 · 1:1 채팅 · 오늘의 3문제 · 시험지 인쇄."""
import testenv  # noqa: F401  (FB_MASTER_DIR=testdata/master 고정)
import os
import json
import re
import tempfile
import unittest
from datetime import date, datetime, timedelta
from types import SimpleNamespace as NS
from unittest.mock import patch

import pandas as pd

import ai_chat
import assistant
import daily_quiz as DQ
import exam_sheet as X
import guide as G
import notice_text as N
import ops_agent as oa
import store_db
import story_card
from agent import AgentContext
from text_ko import josa

TODAY = date(2026, 12, 19)


class TempStore(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = patch.dict(os.environ, {"ORDO_DB": os.path.join(d.name, "t.db")})
        p.start()
        self.addCleanup(p.stop)


def rec(item, sup, status, left, arrive):
    return NS(item=item, supplier=sup, status=status, days_left=left, stockout_date=TODAY + timedelta(days=left), arrival_date=TODAY + timedelta(days=arrive), order_packs=3)


class StockGoal(unittest.TestCase):
    def test_거래처별로_묶고_늦으면_긴급배송을_고른다(self):
        ps = oa.plan_stock(TODAY, [rec("짜사이_5kg", "가", "URGENT", 0, 3), rec("오이", "가", "ORDER_NOW", 4, 3), rec("만두", "나", "ORDER_NOW", 3, 1), rec("쌀", "나", "OK", 20, 1)], [], [])
        self.assertEqual([(p.payload["supplier"], len(p.payload["items"]), p.urgent) for p in ps], [("가", 2, True), ("나", 1, False)])
        self.assertIn("긴급배송", next(o.name for o in ps[0].options if o.picked))
        self.assertEqual(next(o.name for o in ps[1].options if o.picked), "오늘 발주")
        self.assertIn("짜사이가", ps[0].why)
        self.assertIn("미리 채울", ps[1].why)

    def test_이미_청구한_품목은_다시_올리지_않는다(self):
        req = [{"품목": "만두", "상태": "청구"}]
        self.assertEqual(oa.plan_stock(TODAY, [rec("만두", "나", "ORDER_NOW", 3, 1)], req, []), [])


class CoverGoal(TempStore):
    def start(self):
        day = TODAY + timedelta(days=5)
        store_db.add_request("직원A", day, "휴무")
        [r] = store_db.requests()
        p = oa.Plan("req", "staff", "t", "w", payload={"request": r["id"], "mode": "ask", "ask": ["직원B", "직원C"], "shift": "C20.5", "day": day.isoformat(), "who": "직원A"})
        oa.approve_staff(p, store_db.MANAGER)
        return r["id"]

    def test_거절하면_다음_사람에게_묻고_수락해도_관리자가_확정해야_끝난다(self):
        rid = self.start()
        self.assertEqual(store_db.chat(room="직원B")[-1]["kind"], "ask")
        self.assertEqual(store_db.chat(room="직원C"), [])
        store_db.post("직원B", "죄송하지만 어려워요")
        oa.follow_up()
        self.assertEqual(store_db.chat(room="직원C")[-1]["kind"], "ask")
        store_db.post("직원C", "네, 가능해요")
        oa.follow_up()
        self.assertEqual(store_db.requests()[0]["status"], store_db.PENDING)          # 수락만으로는 확정되지 않는다
        [p] = [p for p in oa.plan_covers() if p.action]
        oa.approve_staff(p, store_db.MANAGER)
        r = next(r for r in store_db.requests() if r["id"] == rid)
        self.assertEqual((r["status"], r["substitute"]), (store_db.APPROVED, "직원C"))
        self.assertEqual(oa.plan_covers(), [])

    def test_답이_없으면_세_시간_뒤_다음_사람(self):
        self.start()
        oa.follow_up()
        self.assertEqual(store_db.chat(room="직원C"), [])
        oa.follow_up(datetime.now(store_db.KST) + timedelta(hours=4))
        self.assertEqual(store_db.chat(room="직원C")[-1]["kind"], "ask")

    def test_모두_거절하면_조정_요청을_제안한다(self):
        self.start()
        for n in ("직원B", "직원C"):
            store_db.post(n, "안 돼요")
            oa.follow_up()
        [p] = oa.plan_covers()
        self.assertEqual(p.payload["mode"], "reject")


class Rooms(TempStore):
    def test_방마다_따로이고_안_읽은_수가_맞다(self):
        store_db.post("직원A", "첫 글")
        store_db.post("직원B", "둘째 글")
        store_db.post("직원B", "셋째 글")
        self.assertEqual({r["room"]: r["unread"] for r in store_db.rooms()}, {"직원A": 1, "직원B": 2})
        store_db.mark_read("직원B", store_db.ADMIN)
        store_db.post(store_db.MANAGER, "답", room="직원B", side=store_db.ADMIN)
        self.assertEqual([m["room"] for m in store_db.unread(store_db.ADMIN)], ["직원A"])
        self.assertEqual(len(store_db.unread(store_db.STAFF, "직원B")), 1)
        self.assertEqual([m["body"] for m in store_db.chat(room="직원A")], ["첫 글"])

    def test_시연_대화만_지워진다(self):
        import demo_chat
        store_db.post("직원A", "진짜 글")
        self.assertGreater(demo_chat.add(), 0)
        self.assertEqual(demo_chat.add(), 0)                  # 두 번 눌러도 겹치지 않는다
        store_db.delete_demo_chat()
        self.assertEqual([r["room"] for r in store_db.rooms()], ["직원A"])

    def test_시연_이름은_실제_명단에_없다(self):
        import accounts
        import demo_chat
        self.assertFalse(set(demo_chat.ROOMS) & {s["name"] for s in accounts.staff_roster()})

    def test_대답만_한_글은_답을_기다리는_일로_올리지_않는다(self):
        store_db.post("직원A", "네, 가능해요")
        store_db.post("직원B", "근처에 주차할 곳이 있을까요?")
        self.assertEqual([p.payload["room"] for p in oa.plan_talk(lambda n, t: ("", ""))], ["직원B"])

    def test_답장은_승인_전에는_나가지_않는다(self):
        store_db.post("직원A", "첫 출근 날 뭐 챙겨가야 하나요?")
        [p] = oa.plan_talk(assistant.staff_reply)
        self.assertIn("머리망", p.payload["reply"])
        self.assertEqual(len(store_db.chat(room="직원A")), 1)


class Answers(unittest.TestCase):
    def test_답장_초안(self):
        for q, want in (("CS면 몇 시 출근이에요?", "11시 30분"), ("보건증은 언제까지 내면 되나요?", "보건증"), ("샘플러 먹는 순서가 헷갈려요", "새우"), ("샘플러 먹는 순서가 자꾸 헷갈려요ㅠㅠ 순서가 어떻게 되죠?", "새우"), ("24일에 쉬고 싶은데 될까요", "신청")):
            self.assertIn(want, assistant.staff_reply("직원A", q)[0], q)
        for q in ("네, 가능해요", "ㅋㅋㅋ", "오늘 힘들었어요"):
            self.assertEqual(assistant.staff_reply("직원A", q)[0], "", q)

    def test_안내문에_없는_코드는_답하지_않는다(self):
        self.assertIsNone(N.code_answer("G면 몇 시 출근이에요?"))

    def test_날짜와_기간(self):
        self.assertEqual(assistant.read_day("내일 누가 나와", TODAY), date(2026, 12, 20))
        self.assertEqual(assistant.read_day("다음 주 수요일", TODAY), date(2026, 12, 23))
        self.assertEqual(assistant.read_day("1/3에 쉬어도 돼", TODAY), date(2027, 1, 3))
        self.assertEqual(assistant.read_period("지난달 매출", date(2026, 11, 30), TODAY)[:2], (date(2026, 11, 1), date(2026, 11, 30)))
        self.assertEqual(assistant.read_period("지난달 매출", date(2026, 11, 12), TODAY)[:2], (date(2026, 10, 1), date(2026, 10, 31)))      # 11월 자료가 덜 들어왔으면 10월

    def test_AI는_도구로_찾은_자료로_답하고_이름은_가린다(self):
        sent, seen = [], []
        answers = [{"tool_calls": [{"id": "a", "function": {"name": "schedule", "arguments": '{"query": "직원001 12/25"}'}}, {"id": "b", "function": {"name": "없는도구", "arguments": "{"}}]},
                   {"content": "<think>음</think># 결론\n직원001님은 나와요."}]

        def post(url, headers, body):
            sent.append(json.dumps(body["messages"], ensure_ascii=False))
            return 200, {"choices": [{"message": answers[len(sent) - 1]}]}
        with patch.object(assistant, "_staff_names", return_value=["홍길동"]), patch.object(assistant, "choose", return_value=[]), \
                patch.dict(assistant.TOOLS, {"schedule": (lambda q, c, a: seen.append(q) or assistant.Reply("홍길동 B20.5", ["근무 스케줄"]), "근무")}):
            r = ai_chat.ask("홍길동 나와?", AgentContext(today=TODAY), "k", "m", post=post)
        self.assertEqual(seen, ["홍길동 12/25"])                       # 도구에는 실제 이름으로
        self.assertNotIn("홍길동", "".join(sent))                      # 모델에는 가린 이름으로
        self.assertEqual((r.text, r.used), ("**결론**\n홍길동님은 나와요.", ["근무 스케줄"]))

    def test_AI가_막히면_오류로_알린다(self):
        with patch.object(assistant, "_staff_names", return_value=[]), self.assertRaises(ai_chat.AiError):
            ai_chat.ask("안녕", AgentContext(today=TODAY), "k", "m", post=lambda *a: (429, {"error": {}}))

    def test_쉬는_시간은_휴무_신청과_섞이지_않는다(self):
        ask = "점장님 저 쉬는시간 30분 더 다녀와도 될까요?"
        sun, mon, xmas = (assistant.staff_reply("직원A", ask, d)[0] for d in (date(2026, 12, 20), date(2026, 12, 21), date(2026, 12, 25)))
        self.assertIn("주말이라 쉬는 시간이 1시간", sun)
        self.assertIn("2시간", mon)
        self.assertIn("1시간", xmas)
        self.assertNotIn("신청", sun + mon + xmas)
        self.assertIn("신청", assistant.staff_reply("직원A", "내일 일정이 생겨서 출근이 어려울 것 같습니다")[0])

    def test_이름_있는_날(self):
        self.assertEqual(assistant.read_day("크리스마스 인원 어떻게 짜지", TODAY), date(2026, 12, 25))
        self.assertEqual(assistant.read_day("2026-12-31 매출", TODAY), date(2026, 12, 31))
        self.assertEqual(assistant.choose("크리스마스 인원 어떻게 짜지..?", AgentContext(today=TODAY)), ["plan_day"])

    def test_매출_원인은_두_몫의_합이_차이와_같다(self):
        mk = lambda s, c, d: pd.DataFrame({"date": pd.to_datetime([d]), "sales": [s], "customers": [c]})
        [p] = oa.plan_sales(mk(900, 80, "2026-11-30"), mk(1000, 100, "2026-11-23"), "주")
        self.assertIn("객수", p.why)

    def test_조사(self):
        self.assertEqual([josa("짜사이(2개월)", "이가"), josa("객단가", "이가"), josa("손님 수", "을를"), josa("면", "은는")], ["짜사이(2개월)가", "객단가가", "손님 수를", "면은"])


class Daily(TempStore):
    def test_세_문제를_풀면_끝나고_연속이_쌓인다(self):
        b, day = G.bank(), DQ.now_day()
        seen = []
        for _ in range(3):
            c, q, _r = DQ.next_question(b, "직원A", None, store_db.answers("직원A"), day)
            seen.append(c.cid)
            DQ.record("직원A", q, True)
        self.assertEqual(len(set(seen)), 3)
        self.assertIsNone(DQ.next_question(b, "직원A", None, store_db.answers("직원A"), day))
        self.assertEqual(DQ.streak(store_db.answers("직원A"), day), 1)
        old = [{"mode": "daily", "at": f"{day - timedelta(days=k):%Y-%m-%d} 10:00", "qid": "x#0", "correct": 1} for k in (1, 2, 4) for _ in range(3)]
        self.assertEqual(DQ.streak(old, day), 2)

    def test_에이전트가_보낸_복습이_먼저_나온다(self):
        b = G.bank()
        store_db.assign("직원A", ["m-drink"], "복습")
        c, q, review = DQ.next_question(b, "직원A", None, [], DQ.now_day())
        self.assertEqual((c.cid, review), ("m-drink", True))
        DQ.record("직원A", q, True)
        self.assertEqual(store_db.assignments("직원A", open_only=True), [])


class Learn(unittest.TestCase):
    def test_학습_카드는_설명을_빠뜨리지_않는다(self):
        flat = lambda s: re.sub(r"\s", "", s)
        for c in G.bank().concepts.values():
            ps = story_card.pages(c)
            self.assertEqual(flat("".join(p["pre"] + p["word"] + p["post"] for p in ps)), flat(c.explain), c.cid)


class Exam(unittest.TestCase):
    def setUp(self):
        self.b = G.bank()

    def test_모의고사는_문항_수가_맞고_모든_단계가_들어간다(self):
        for n in (10, 20, 50):
            items = X.pick(self.b, X.MOCK, n, 1)
            self.assertEqual(len(items), n)
            self.assertEqual({c.stage for c, _ in items}, {s.sid for s in self.b.stages})
            self.assertEqual(len({q.qid for _, q in items}), n)
        self.assertNotEqual([q.qid for _, q in X.pick(self.b, X.MOCK, 20, 1)], [q.qid for _, q in X.pick(self.b, X.MOCK, 20, 2)])

    def test_문제지에_정답이_새지_않고_답안지에_근거가_있다(self):
        for s in self.b.stages:
            items = X.pick(self.b, s.sid, 50, 3)
            sheet = X.body(self.b, items, "시험", "수원점", with_key=False)
            self.assertNotIn("답안지", sheet)
            full = X.body(self.b, items, "시험", "수원점")
            self.assertEqual(full.count("<tr><td>"), len(items))
            for i, (c, q) in enumerate(items, 1):
                if q.scene and not G.scenes()[q.scene].captions:
                    html = X._question(i, q)[0]
                    self.assertNotIn(f">{q.answer}<", html, q.qid)

    def test_약한_내용만(self):
        items = X.pick(self.b, X.WEAK, 4, 1, ["s-lid", "m-drink"])
        self.assertEqual({c.cid for c, _ in items}, {"s-lid", "m-drink"})


if __name__ == "__main__":
    unittest.main()
