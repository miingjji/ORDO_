"""교육 화면을 모든 개념·문항으로 실제로 그려 본다 (학습 카드 · 문제 · 맞음/틀림 결과 · 직원 홈)."""
import testenv  # noqa: F401  (FB_MASTER_DIR=testdata/master 고정)
import os
import tempfile
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

import guide as G


def _every(stage):
    import streamlit as st
    import guide as G
    import story_card
    from views import guide as V
    b = G.bank()
    for c in (c for c in b.concepts.values() if c.stage == stage):
        st.session_state.now = c.cid
        with st.container(key=f"c_{c.cid}"):
            story_card.show(c, key=f"card_{c.cid}", end="문제 풀기")
        for q in c.questions:
            st.session_state.now = q.qid
            V._head(q, c)
            if q.label or q.scene:
                V._ask(q, f"t{q.qid}")
            else:
                assert V._shape(q) in "tsl"


def _answered(qid, right):
    import guide as G
    from views import guide as V
    b = G.bank()
    c, q = next((c, q) for c in b.concepts.values() for q in c.questions if q.qid == qid)
    chosen = q.answer if right else q.wrong[0]
    V._answered(b, {"cid": c.cid, "qid": qid, "chosen": chosen, "correct": right, "text": c.explain, "llm": False, "next": "다음", "bar": (1, 10, "1/10")})


class Screens(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = patch.dict(os.environ, {"ORDO_DB": os.path.join(d.name, "t.db")})
        p.start()
        self.addCleanup(p.stop)

    def ok(self, at, what):
        self.assertFalse(at.exception, f"{what}: {[e.message for e in at.exception]}")

    def test_every_card_and_question_opens(self):
        for s in G.bank().stages:
            at = AppTest.from_function(_every, args=(s.sid,), default_timeout=60).run()
            self.ok(at, at.session_state["now"])

    def test_every_result_opens(self):
        for c in G.bank().concepts.values():
            for q in c.questions:
                for right in (True, False):
                    with self.subTest(q=q.qid, right=right):
                        self.ok(AppTest.from_function(_answered, args=(q.qid, right), default_timeout=60).run(), q.qid)


if __name__ == "__main__":
    unittest.main()
