"""Guide 분기 규칙 시나리오 (응답 시나리오 10개) + 문항 파일 점검."""
import os
import tempfile
import unittest

import guide as G


def ans(b, st, right: bool):
    v = G.current(b, st)
    if v["kind"] == "card":
        G.read_card(st)
        v = G.current(b, st)
    assert v["kind"] == "question", v["kind"]
    q = v["question"]
    return G.answer(b, st, q.answer if right else q.wrong[0])


def pass_stage(b, st):
    """현재 단계의 모든 개념을 첫 시도에 맞힌다."""
    while G.current(b, st)["kind"] in ("card", "question"):
        ans(b, st, True)


class Scenarios(unittest.TestCase):
    def setUp(self):
        self.b = G.bank()
        self.st = G.new_state(self.b)
        self.n1 = len(self.b.stages[0].concepts)

    # 1
    def test_01_all_correct_unlocks_next_stage(self):
        pass_stage(self.b, self.st)
        r = G.current(self.b, self.st)
        self.assertEqual((r["kind"], r["score"], r["passed"], r["first_rate"]), ("stage_result", 1.0, True, 1.0))
        G.continue_after_result(self.b, self.st)
        self.assertEqual(self.st["stage"], 1)
        self.assertEqual(G.current(self.b, self.st)["kind"], "card")

    # 2
    def test_02_first_wrong_gives_explanation_then_similar_question(self):
        first = G.current(self.b, self.st)["concept"]
        fb = ans(self.b, self.st, False)
        self.assertEqual(fb["next"], "유사 문제")
        self.assertTrue(G.explanation(fb["concept"], fb["chosen"], fb["정답"])[0])
        v = G.current(self.b, self.st)
        self.assertTrue(v["similar"])
        self.assertEqual(v["concept"].cid, first.cid)
        self.assertEqual(v["question"].qid, f"{first.cid}#1")

    # 3
    def test_03_similar_correct_counts_as_second_try(self):
        cid = G.current(self.b, self.st)["concept"].cid
        ans(self.b, self.st, False)
        ans(self.b, self.st, True)
        self.assertEqual(self.st["status"][cid], G.SECOND)
        self.assertFalse(self.st["first_try"][cid])

    # 4
    def test_04_two_wrong_marks_review_and_reasks_at_stage_end(self):
        cid = G.current(self.b, self.st)["concept"].cid
        ans(self.b, self.st, False)
        fb = ans(self.b, self.st, False)
        self.assertEqual((fb["next"], self.st["status"][cid]), ("복습으로", G.NEEDS_REVIEW))
        for _ in range(self.n1 - 1):
            ans(self.b, self.st, True)
        v = G.current(self.b, self.st)
        self.assertEqual((v["kind"], v["concept"].cid, v["review"]), ("card", cid, True))
        ans(self.b, self.st, True)
        self.assertEqual(self.st["status"][cid], G.REVIEWED)
        self.assertTrue(G.current(self.b, self.st)["passed"])

    # 5
    def test_05_three_wrong_is_failed(self):
        cid = G.current(self.b, self.st)["concept"].cid
        ans(self.b, self.st, False)
        ans(self.b, self.st, False)
        for _ in range(self.n1 - 1):
            ans(self.b, self.st, True)
        fb = ans(self.b, self.st, False)
        self.assertEqual((fb["next"], self.st["status"][cid]), ("미통과", G.FAILED))
        r = G.current(self.b, self.st)
        self.assertAlmostEqual(r["score"], (self.n1 - 1) / self.n1)
        self.assertEqual(r["failed"], [cid])

    # 6
    def test_06_below_80_percent_retries_only_failed_concepts(self):
        fail = set()
        while G.current(self.b, self.st)["kind"] in ("card", "question"):
            v = G.current(self.b, self.st)
            cid = v["concept"].cid
            bad = len(fail) < 3 or cid in fail                    # 앞의 3개 개념은 끝까지 틀린다 (9/12 = 75%)
            if bad:
                fail.add(cid)
            ans(self.b, self.st, not bad)
        r = G.current(self.b, self.st)
        self.assertFalse(r["passed"])
        self.assertEqual(set(r["failed"]), fail)
        G.continue_after_result(self.b, self.st)
        self.assertEqual(self.st["stage"], 0)                     # 다음 단계는 잠김
        seen = []
        while G.current(self.b, self.st)["kind"] in ("card", "question"):
            seen.append(G.current(self.b, self.st)["concept"].cid)
            ans(self.b, self.st, True)
        self.assertEqual(set(seen), fail)
        self.assertTrue(G.current(self.b, self.st)["passed"])     # 7) 다시 맞히면 통과

    # 7
    def test_07_three_stages_lead_to_mock_without_feedback(self):
        for _ in self.b.stages:
            pass_stage(self.b, self.st)
            G.continue_after_result(self.b, self.st)
        v = G.current(self.b, self.st)
        self.assertTrue(v["mock"])
        self.assertEqual(v["total"], len(self.b.concepts))
        self.assertEqual(v["question"].qid.split("#")[1], "1")    # 학습 때 안 본 유사 문항부터
        fb = G.answer(self.b, self.st, v["question"].wrong[0])
        self.assertNotIn("정답", fb)                              # 모의고사 중에는 정답을 알려 주지 않는다

    def _mock(self, n_wrong, wrong_stage=1):
        for _ in self.b.stages:
            pass_stage(self.b, self.st)
            G.continue_after_result(self.b, self.st)
        wrong = list(self.b.stages[wrong_stage].concepts)[:n_wrong]
        while G.current(self.b, self.st)["kind"] == "question":
            v = G.current(self.b, self.st)
            q = v["question"]
            G.answer(self.b, self.st, q.wrong[0] if v["concept"].cid in wrong else q.answer)
        return wrong

    # 8
    def test_08_mock_below_70_sends_weakest_stage_back(self):
        n = len(self.b.concepts)
        k = n - int(0.69 * n)                                     # 69% 이하가 되도록
        wrong = self._mock(min(k, len(self.b.stages[1].concepts)), wrong_stage=1)
        r = G.current(self.b, self.st)
        self.assertEqual(r["kind"], "mock_result")
        self.assertFalse(r["passed"])
        self.assertLess(r["score"], 0.7)
        self.assertEqual(r["weak_stage"], 1)
        G.continue_after_result(self.b, self.st)
        self.assertEqual((self.st["mode"], self.st["stage"]), ("learn", 1))
        seen = []
        while G.current(self.b, self.st)["kind"] in ("card", "question"):
            seen.append(G.current(self.b, self.st)["concept"].cid)
            ans(self.b, self.st, True)
        self.assertEqual(seen, wrong)
        G.continue_after_result(self.b, self.st)
        self.assertEqual(self.st["mode"], "mock")                 # 복습 뒤 모의고사 재응시
        self.assertFalse(G.completed(self.st))

    # 9
    def test_09_mock_70_or_more_completes(self):
        self._mock(3)
        r = G.current(self.b, self.st)
        self.assertTrue(r["passed"])
        G.continue_after_result(self.b, self.st)
        self.assertTrue(G.completed(self.st))
        s = G.summary(self.b, self.st)
        self.assertEqual((s["진행"], s["완료"], s["통과 단계"]), ("수료", True, 3))

    # 10
    def test_10_progress_saved_and_resumed_from_db(self):
        import store_db
        with tempfile.TemporaryDirectory() as d:
            old = os.environ.get("ORDO_DB")
            os.environ["ORDO_DB"] = os.path.join(d, "t.db")
            try:
                ans(self.b, self.st, True)
                ans(self.b, self.st, False)                       # 두 번째 개념에서 유사 문제로 넘어간 상태
                store_db.save_guide("직원A", self.st)
                back = store_db.load_guide("직원A")
                self.assertEqual(G.current(self.b, back)["question"].qid, G.current(self.b, self.st)["question"].qid)
                self.assertEqual(G.summary(self.b, back)["진행"], "1단계 기본 (인사·기물·매장)")
                self.assertIn("직원A", store_db.guide_all())
                self.assertIsNone(store_db.load_guide("직원B"))
            finally:
                if old is None:
                    os.environ.pop("ORDO_DB")
                else:
                    os.environ["ORDO_DB"] = old


class Bank(unittest.TestCase):
    def test_every_question_has_a_source_and_valid_options(self):
        b = G.bank()
        self.assertEqual(b.problems, [])
        self.assertGreaterEqual(len(b.concepts), 30)
        for c in b.concepts.values():
            self.assertTrue(c.source, c.cid)

    def test_picture_questions_hide_the_answer(self):
        """그림 문항은 정답 글자를 지운 문제용 그림(q_*)을 쓰고, 정답이 적힌 학습 그림은 카드·오답 설명에만 쓴다."""
        b = G.bank()
        pics = [q for c in b.concepts.values() for q in c.questions if q.image]
        self.assertGreaterEqual(len(pics), 8)
        for q in pics:
            self.assertTrue(q.image.startswith("q_"), q.qid)
            self.assertTrue((G.IMG_DIR / q.image).exists(), q.qid)

    def test_store_corrections_are_applied(self):
        """매장 확정 정답: 뚜껑 하나만 오픈, 화장실은 입구 나가서 왼쪽, 판매하지 않는 메뉴 제외."""
        b = G.bank()
        self.assertIn("뚜껑 하나만", b.concepts["s-lid"].questions[0].answer)
        self.assertIn("왼쪽", b.concepts["b-restroom"].questions[0].answer)
        not_sold = ("따바오", "군만두", "산라탕", "게살송이스프", "비타민볶음", "굴튀김", "새우고기볶음밥")
        for c in b.concepts.values():
            for q in c.questions:
                for text in (q.text, q.answer, *q.wrong):
                    for m in not_sold:
                        self.assertNotIn(m, text, q.qid)

    def test_llm_explanation_falls_back(self):
        c = G.bank().concepts["b-greet"]
        q = c.questions[0]
        self.assertEqual(G.explanation(c, q.wrong[0], q.answer, rephrase=lambda p: 1 / 0), (c.explain, False))
        self.assertEqual(G.explanation(c, q.wrong[0], q.answer, rephrase=lambda p: "아무 말"), (c.explain, False))
        good = "입점 인사는 \"반갑습니다. 딘타이펑입니다.\" 입니다."
        self.assertEqual(G.explanation(c, q.wrong[0], q.answer, rephrase=lambda p: good), (good, True))


if __name__ == "__main__":
    unittest.main()
