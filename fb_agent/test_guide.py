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
        self.assertEqual((s["진행"], s["완료"], s["통과 단계"]), ("수료", True, len(self.b.stages)))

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

    def test_picture_questions_are_tapped_not_numbered(self):
        """그림 문항은 번호 맞히기가 아니라 그림에서 자리를 누르고, 같은 장면을 학습 카드에서 먼저 눌러 본다."""
        b = G.bank()
        taps = [(c, q) for c in b.concepts.values() for q in c.questions if q.scene]
        self.assertGreaterEqual(len(taps), 12)
        for c, q in taps:
            self.assertEqual(c.scene, q.scene, q.qid)
            self.assertNotRegex(q.text, r"\d번", q.qid)
            self.assertTrue(G.scenes()[q.scene].text_of(q.answer), q.qid)
            for w in q.wrong:
                self.assertTrue(G.scenes()[q.scene].text_of(w), q.qid)

    def test_hidden_spot_names_are_not_sent_to_the_browser(self):
        """문제 화면에는 가린 자리의 이름·설명을 보내지 않는다. 힌트로 남긴 자리만 이름이 있다."""
        import tap_scene
        from unittest import mock
        for c in G.bank().concepts.values():
            for q in c.questions:
                sc = G.scenes().get(q.scene)
                if sc is None or sc.captions:
                    continue
                with mock.patch.object(tap_scene, "_COMPONENT") as comp:
                    comp.return_value.pick = None
                    self.assertIsNone(tap_scene.ask(q.scene, "k", q.show))
                spots = comp.call_args.kwargs["data"]["spots"]
                labels = {s["label"] for s in spots}
                self.assertNotIn(q.answer, labels, q.qid)
                self.assertFalse(any("name" in s or "text" in s for s in spots), q.qid)
                self.assertTrue(any(sc.spots[s["id"]].name == q.answer for s in spots), q.qid)

    def test_answers_do_not_stand_out(self):
        """글자 문항은 길이만 보고 맞힐 수 없어야 한다: 정답이 혼자 가장 긴 문항이 네 문항에 하나(우연 수준)를 넘지 않는다."""
        qs = [q for c in G.bank().concepts.values() for q in c.questions if not q.scene and not q.label]
        longest = [q.qid for q in qs if len(q.answer) > max(map(len, q.wrong))]
        self.assertLessEqual(len(longest) / len(qs), 0.25, longest)

    def test_same_flavor_is_picked_together(self):
        """샘플러의 같은 맛 두 알은 한 묶음이라 한 번에 골라진다."""
        import tap_scene
        from unittest import mock
        with mock.patch.object(tap_scene, "_COMPONENT") as comp:
            comp.return_value.pick = None
            tap_scene.ask("sampler", "k")
        spots = comp.call_args.kwargs["data"]["spots"]
        groups = [s["group"] for s in spots]
        self.assertEqual((len(spots), len(set(groups))), (10, 5))
        self.assertTrue(all(groups.count(g) == 2 for g in groups))

    def test_label_dates_follow_the_store_rules(self):
        import label_rules as L
        self.assertEqual(len(L.items()), 15)
        t = lambda item, day, **k: L.task({"품목": item, "날짜": day, **k}).answer
        self.assertEqual(t("로즈마리", "2025-11-19"), {"kind": "소분", "inner": "25.11.19 ~ 25.11.25", "legal": L.BLANK})      # 매장 라벨 작성 예시
        self.assertEqual(t("무순", "2026-12-30")["inner"], "26.12.30 ~ 27.01.01")
        self.assertEqual(t("배합초", "2026-12-01")["inner"], "26.12.01 ~ 26.12.30")
        self.assertEqual(t("라웨이황과", "2026-12-19", 시각="10:00")["inner"], "12/19 10:00 ~ 12/19 22:00")                  # 매뉴얼 제조법과 같음
        self.assertEqual(t("절인 오이", "2026-12-19", 시각="20:00")["inner"], "12/19 20:00 ~ 12/20 20:00")
        pack = t("포장 3종", "2026-12-19", 유통기한={"짜사이": "2027-02-03", "생강채": "2027-01-20", "배합초": "2027-01-09"})
        self.assertEqual((pack["inner"], pack["legal"]), ("26.12.19", "짜사이 27.02.03 · 생강채 27.01.20 · 배합초 27.01.09"))

    def test_label_answer_is_not_sent_to_the_browser(self):
        import label_card
        from unittest import mock
        for q in (q for c in G.bank().concepts.values() for q in c.questions if q.label):
            with mock.patch.object(label_card, "_COMPONENT") as comp:
                comp.return_value.done = None
                self.assertIsNone(label_card.write(q.label, "k"))
            self.assertFalse({"right", "picks", "notes"} & set(comp.call_args.kwargs["data"]), q.qid)
            self.assertEqual(q.label.text(q.label.picks(q.answer)), q.answer)
            self.assertNotIn(q.answer, q.wrong)

    def test_saved_mock_restarts_when_a_stage_is_added(self):
        """라벨 단계가 생기기 전에 모의고사를 보던 직원은 라벨 단계부터 배운다."""
        b, st = G.bank(), G.new_state(G.bank())
        st["passed_stages"] = [s.sid for s in b.stages[:-1]]
        st.update(mode="mock", mock={"items": [[c, 0] for s in b.stages[:-1] for c in s.concepts], "pos": 3, "answers": {}})
        self.assertTrue(G.sync(b, st))
        self.assertEqual(G.current(b, st)["stage"].sid, b.stages[-1].sid)
        self.assertFalse(G.sync(b, st))

    def test_sentences_keep_quotes_together(self):
        self.assertEqual(G.sentences('먼저 "반갑습니다. 딘타이펑입니다." 라고 합니다. 다른 직원이 따라 합니다.'),
                         ['먼저 "반갑습니다. 딘타이펑입니다." 라고 합니다.', "다른 직원이 따라 합니다."])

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
