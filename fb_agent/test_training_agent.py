import json
import unittest
from datetime import date
from types import SimpleNamespace

import training_agent as ta
import training_sheet as sheet


def _plan(req, **kw):
    return ta.plan(req, **kw)


class ManualTest(unittest.TestCase):
    def test_매뉴얼을_쪽_단위로_나누고_앞부분은_뺀다(self):
        cs = ta.manual_chunks()
        self.assertGreater(len(cs), 90)
        titles = " ".join(c.title for c in cs)
        for skip in ("개정 리스트", "Contents", "서명부"):
            self.assertNotIn(skip, titles)
        self.assertEqual(len({c.id for c in cs}), len(cs))

    def test_역할_연결(self):
        cases = {"Ⅰ. 딘타이펑 운영 — STEP 1. 안내 / 3. 시팅 멘트": {"캐셔", "서버"},
                 "Ⅰ. 딘타이펑 운영 — STEP 2. 주문 / SERVER 업무": {"서버"},
                 "Ⅰ. 딘타이펑 운영 — STEP 3. 메뉴 제공 / RUNNER 업무": {"러너"},
                 "Ⅰ. 딘타이펑 운영 — BAR / 2) ICE TEA 제조법": {"러너"},
                 "Ⅰ. 딘타이펑 운영 — STEP 4. 중간 서비스 / 3) 테이블 세팅": {"공통"},
                 "Ⅰ. 딘타이펑 운영 — STEP 5. 결제 / 2. 멤버십 확인": {"캐셔"},
                 "Ⅰ. 딘타이펑 운영 — SPG / 캐셔 업무 — 1. 전화응대": {"캐셔"},
                 "Ⅰ. 딘타이펑 운영 — 클리닝 / 4. 커피 머신": {"공통"},
                 "Ⅱ. 딘타이펑 서비스 — 인사 / 3-1. 태도_인사": {"공통"}}
        for t, roles in cases.items():
            self.assertEqual(set(ta.roles_for(t)), roles, t)

    def test_쪽번호(self):
        c = next(c for c in ta.manual_chunks() if "STEP 2. 주문 / 1. 스탠바이" in c.title)
        self.assertEqual(c.page, "8쪽")

    def test_역할로_거르면_다른_역할_쪽은_안_나온다(self):
        for c, _, _ in ta.manual_index().search("멤버십 확인 결제", {"러너"}):
            self.assertTrue(c.roles & {"러너", "공통"}, c.title)


class PlanTest(unittest.TestCase):
    def test_생성_역할_형식(self):
        p = _plan("김민수 알바생, 서버인데 스탠바이 때 짜사이 생강채 위치를 자주 틀려. 보완 교육자료 만들어 줘")
        self.assertEqual((p.action, p.name, p.role, p.fmt), ("generate", "김민수", "서버", "체크리스트"))
        self.assertIn("스탠바이", p.hits[0][0].title)

    def test_형식은_부족한_점으로_고른다(self):
        self.assertEqual(_plan("이OO 캐셔인데 전화응대 멘트가 어색해").fmt, "멘트 연습")
        self.assertEqual(_plan("박OO 러너, 샤오롱바오 구분을 헷갈려").fmt, "퀴즈")

    def test_막연하면_되묻는다(self):
        for req in ("최OO 알바생 좀 부족해. 교육자료 만들어줘", ""):
            self.assertEqual(_plan(req).action, "ask")

    def test_매뉴얼에_없으면_만들지_않는다(self):
        for req in ("정OO 서버인데 엑셀 함수를 잘 못해", "김OO 알바생 주차 정산 방법을 몰라",
                    "홍OO 캐셔 법인카드 세금계산서 발행을 몰라", "유OO 서버인데 주식 투자를 몰라"):
            self.assertEqual(_plan(req).action, "refuse", req)

    def test_역할이_없으면_찾은_쪽으로_추정(self):
        p = _plan("서OO 알바생 쟈스민차 ICE TEA 제조법을 몰라")
        self.assertEqual((p.action, p.role), ("generate", "러너"))
        self.assertIn("추정", p.role_note)

    def test_캐셔_서버_공통_쪽이면_역할_없이(self):
        p = _plan("조OO 알바생 시팅 멘트를 빠뜨려")
        self.assertEqual((p.action, p.role), ("generate", None))
        self.assertIn("공통 업무", p.role_note)

    def test_같은_사람_같은_부분이면_형식을_바꾼다(self):
        req = "김민수 서버인데 스탠바이 때 짜사이 위치를 자주 틀려"
        first = _plan(req)
        hist = [{"name": "김민수", "chunk_ids": [c.id for c in first.chunks], "fmt": first.fmt}]
        again = _plan(req, history=hist)
        self.assertNotEqual(again.fmt, first.fmt)
        self.assertIn("이미", again.fmt_reason)

    def test_스케줄_관찰(self):
        staff = {"김민수": ta.StaffInfo(work_days=5, next_shift=date(2026, 12, 2), last_day=date(2026, 12, 31))}
        p = _plan("김민수 서버인데 스탠바이 때 짜사이 위치를 자주 틀려", roster=["김민수"], staff=staff)
        self.assertEqual((p.level, p.next_shift), ("신입", date(2026, 12, 2)))
        p2 = _plan("이영희 서버인데 스탠바이 때 짜사이 위치를 자주 틀려", roster=["김민수"])
        self.assertTrue(any("명단에 없어요" in n for n in p2.notes))


class TopicTest(unittest.TestCase):
    def _id(self, word):
        return next(c.id for c in ta.manual_chunks() if word in c.title)

    def test_역할_업무가_먼저_공통이_뒤(self):
        self.assertEqual(list(ta.topics("서버"))[:2], ["안내", "주문"])
        self.assertNotIn("결제", ta.topics("서버"))
        self.assertTrue(all(ta.COMMON in c.roles for cs in ta.topics(None).values() for c in cs))

    def test_항목_이름은_비지_않고_업무_안에서_겹치지_않는다(self):
        for role in (*ta.ROLES, None):
            for area, cs in ta.topics(role).items():
                names = [ta.topic_label(c.title) for c in cs]
                self.assertTrue(all(names), area)
                self.assertEqual(len(set(names)), len(names), (area, names))

    def test_고른_부분이_근거의_맨_앞(self):
        sid = self._id("3. 시팅 멘트")
        p = ta.plan_topics("서버", [sid], issue="멘트·말투가 어색해요")
        self.assertEqual((p.action, p.role, p.fmt, p.chunks[0].id), ("generate", "서버", "멘트 연습", sid))

    def test_추가_내용으로_매뉴얼을_더_찾는다(self):
        p = ta.plan_topics("서버", [self._id("3. 시팅 멘트")], note="테이블 세팅 순서도 틀려")
        self.assertTrue(any("테이블 세팅" in c.title for c in p.chunks[1:]))

    def test_매뉴얼에_없는_추가_내용은_관리자_글로만_싣는다(self):
        sid = self._id("3. 시팅 멘트")
        p = ta.plan_topics("서버", [sid], note="주식 투자를 몰라")
        self.assertEqual([c.id for c in p.chunks], [sid])
        self.assertTrue(any("찾지 못했어요" in n for n in p.notes))
        self.assertIn("## 관리자 추가 내용\n주식 투자를 몰라", ta.to_markdown(ta.excerpt_material(p), p))

    def test_글만_적으면_검색하고_없으면_거절(self):
        self.assertEqual(ta.plan_topics("캐셔", [], note="전화응대 멘트가 어색해").action, "generate")
        self.assertEqual(ta.plan_topics("서버", [], note="주식 투자를 몰라").action, "refuse")
        self.assertEqual(ta.plan_topics("서버", []).action, "ask")

    def test_추가_내용의_이름은_LLM에_보내지_않는다(self):
        p = ta.plan_topics("서버", [self._id("3. 시팅 멘트")], note="민수가 이영희보다 느려요", name="김민수", roster=["김민수", "이영희"])
        prompt = ta.build_prompt(p)
        for n in ("민수", "이영희"):
            self.assertNotIn(n, prompt)
        self.assertIn("대상 직원", prompt)


def _fake_post(payload, status=200, finish="stop"):
    sent = {}

    def post(url, headers, body):
        sent.update(url=url, headers=headers, body=body)
        return status, {"choices": [{"finish_reason": finish, "message": {"content": json.dumps(payload, ensure_ascii=False)}}]}
    return post, sent


class GenerateTest(unittest.TestCase):
    def setUp(self):
        self.p = _plan("김민수 알바생, 서버인데 스탠바이 때 짜사이 생강채 위치를 자주 틀려")
        self.sid = self.p.chunks[0].id

    def _payload(self, **over):
        d = {"covered": True, "title": "스탠바이 보완", "goals": ["a", "b", "c"],
             "key_points": [{"text": "짜사이는 우측 상단", "source": self.sid}, {"text": "지어낸 내용", "source": "S999"}],
             "practice": [{"situation": "착석", "text": "확인", "source": self.sid}],
             "quiz": [{"question": "어디?", "answer": "우측 상단", "source": self.sid}], "coach_tip": "직접 보여 주기"}
        d.update(over)
        return d

    def test_근거_없는_항목은_버리고_이름은_보내지_않는다(self):
        post, sent = _fake_post(self._payload())
        m, dropped = ta.generate(self.p, "sk-or-test", post=post)
        self.assertEqual(dropped, 1)
        self.assertEqual([k["text"] for k in m["key_points"]], ["짜사이는 우측 상단"])
        prompt = json.dumps(sent["body"]["messages"], ensure_ascii=False)
        self.assertNotIn("김민수", prompt)
        self.assertEqual(sent["url"], ta.OPENROUTER_URL)
        self.assertEqual(sent["headers"]["Authorization"], "Bearer sk-or-test")
        self.assertEqual(sent["body"]["model"], ta.MODEL)
        self.assertEqual(sent["body"]["response_format"]["json_schema"]["schema"], ta.SCHEMA)

    def test_covered_false_면_실패(self):
        post, _ = _fake_post(self._payload(covered=False, key_points=[]))
        with self.assertRaises(ta.GenerationError):
            ta.generate(self.p, "k", post=post)

    def test_끊김과_HTTP_오류(self):
        for post, _ in (_fake_post(self._payload(), finish="length"), _fake_post({}, status=401), _fake_post({}, status=402)):
            with self.assertRaises(ta.GenerationError):
                ta.generate(self.p, "k", post=post)

    def test_마크다운에_쪽번호와_서명란(self):
        m, _ = ta.validate(self._payload(), self.p.chunks)
        md = ta.to_markdown(m, self.p)
        self.assertIn(f"({self.p.chunks[0].page})", md)
        self.assertIn("서명", md)
        self.assertIn("정답", md)

    def test_문장에_섞인_조각_번호는_지운다(self):
        m, _ = ta.validate(self._payload(goals=[f"목적을 안다. ({self.sid})"]), self.p.chunks)
        md = ta.to_markdown(m, self.p)
        self.assertIn("1. 목적을 안다.\n", md)
        self.assertNotIn(self.sid, md)

    def test_모델이_붙인_찌꺼기를_뗀다(self):
        m, _ = ta.validate(self._payload(goals=["> 버스탑 80%가 차면 비운다."],
                                         key_points=[{"text": "팬에 담는다. type: checklist", "source": self.sid}]), self.p.chunks)
        self.assertEqual((m["goals"][0], m["key_points"][0]["text"]), ("버스탑 80%가 차면 비운다.", "팬에 담는다."))

    def test_울타리_친_JSON도_읽는다(self):
        self.assertEqual(ta.parse_json('설명\n```json\n{"a": 1}\n```'), {"a": 1})
        self.assertEqual(ta.parse_json('앞말 {"a": 2} 뒷말'), {"a": 2})
        self.assertIsNone(ta.parse_json("JSON 없음"))

    def test_키_없으면_원문_발췌(self):
        md = ta.to_markdown(ta.excerpt_material(self.p), self.p)
        self.assertIn(self.p.chunks[0].text[:20], md)


class SheetTest(unittest.TestCase):
    def _plan(self, word):
        return ta.plan_topics(None, [next(c.id for c in ta.manual_chunks() if word in c.title)], note="<b>창가</b> 주의")

    def _material(self, p, **over):
        sid = p.chunks[0].id
        return {"title": "보완 <교육>", "goals": ["a"], "key_points": [{"text": f"소스 20g 담는다 ({sid})", "source": sid}],
                "practice": [{"situation": "s", "text": "t", "source": sid}],
                "quiz": [{"question": "q", "answer": "정답글", "source": sid}], "coach_tip": "c", **over}

    def test_그림_연결은_모두_실제_쪽과_파일에_닿는다(self):
        for word, file, _, _ in sheet.PICTURES:
            hit = [c for c in ta.manual_chunks() if word in c.title]
            self.assertEqual(len(hit), 1, word)
            self.assertEqual(sheet.picture_for(hit[0])[0], file)

    def test_근거로_쓴_쪽의_그림만_넣는다(self):
        p = self._plan("3) 테이블 세팅")
        self.assertEqual([x[0] for x in sheet.pictures(self._material(p), p)], ["01_테이블_기본세팅.png"])
        self.assertIn("data:image/jpeg", sheet.print_html(self._material(p), p))
        p = self._plan("4. 커피 머신")
        self.assertNotIn("<img", sheet.print_html(self._material(p), p))

    def test_글자는_안전하게_바꾸고_수량은_굵게(self):
        p = self._plan("3) 테이블 세팅")
        h = sheet.body(self._material(p), p)
        self.assertIn("보완 &lt;교육&gt;", h)
        self.assertIn("&lt;b&gt;창가", h)
        self.assertIn("<b class='q'>20g</b>", h)
        self.assertNotIn(p.chunks[0].id, h)

    def test_인쇄본은_정답을_교육자용_칸에만(self):
        p = self._plan("3) 테이블 세팅")
        h = sheet.print_html(self._material(p), p)
        self.assertNotIn("<details>", h)
        self.assertGreater(h.index("정답글"), h.index("교육자용"))


class Garbage(unittest.TestCase):
    """무료 모델이 남기는 깨진 글자를 자료에 싣지 않는다."""

    def test_trailing_bar_is_removed_and_broken_words_are_dropped(self):
        c = ta.manual_chunks()[0]

        def it(t):
            return {"text": t, "source": c.id}
        out, dropped = ta.validate({"covered": True, "goals": ["순서대로 한다. |", "FK 롱zut 제공"], "key_points": [it("정확히 한다. ||"), it("롱zut 을 낸다")],
                                    "practice": [], "quiz": [], "coach_tip": ""}, [c])
        self.assertEqual((out["goals"], [k["text"] for k in out["key_points"]], dropped), (["순서대로 한다."], ["정확히 한다."], 2))
        self.assertFalse(ta.broken("RUNNER 업무, 500ml를 담는다", ""))

    def test_manual_tables_keep_their_separator(self):
        self.assertTrue(any("---|" in c.text for c in ta.manual_chunks()))
