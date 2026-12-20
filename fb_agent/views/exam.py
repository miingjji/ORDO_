"""시험지 인쇄: 휴대폰 교육과 같은 문항으로 종이 모의고사를 뽑는다."""
import streamlit as st

import exam_sheet as X
import guide as G
import ops_agent
import store_db
from menu import Leaf
from state import get_store
from views import register

ss = st.session_state


@register("hr.exam")
def exam(leaf: Leaf):
    b, rows = G.bank(), store_db.guide_all()
    weak = {n: w for n, (s, _) in rows.items() if (w := ops_agent.weak_concepts(b, s, store_db.answers(n)))}
    stages = {s.sid: s.name for s in b.stages}
    with st.container(key="desk-exam"):
        left, right = st.columns([5, 9], gap="medium")
    form = left.container(key="panel-exform")
    with form:
        with st.container(key="head-exform"):
            st.html("<h4>어떤 시험지를 뽑을까요?</h4>")
        scope = st.radio("범위", [X.MOCK, *stages, *([X.WEAK] if weak else [])], key="ex_scope", format_func=lambda k: stages.get(k, k))
        who, cids = "", []
        if scope == X.WEAK:
            who = st.selectbox("누구에게 줄까요?", list(weak), key="ex_weak_who")
            cids = weak[who]
            st.caption("틀렸던 내용: " + ", ".join(b.concepts[c].title for c in cids[:6]))
            most = sum(len(b.concepts[c].questions) for c in cids)
        else:
            who = st.text_input("이름 (비워 두면 빈칸으로 나와요)", key="ex_name", max_chars=20)
            most = len(b.concepts) if scope == X.MOCK else sum(len(b.concepts[c].questions) for s in b.stages if s.sid == scope for c in s.concepts)
        sizes = [k for k in (5, 10, 15, 20, 30, 50) if k < most] + ([most] if most <= 50 else [50] if most > 50 else [])
        sizes = sorted(set(sizes))
        n = st.select_slider("문항 수", sizes, value=min(sizes, key=lambda k: abs(k - 20)), key=f"ex_n_{scope}_{most}") if len(sizes) > 1 else sizes[0]
        with_key = st.checkbox("답안지도 함께 (맨 뒷장)", value=True, key="ex_key")
        ss.setdefault("ex_seed", 1)
        st.button("다른 문제로 바꾸기", icon=":material/shuffle:", key="ex_shuffle", width="stretch", on_click=lambda: ss.update(ex_seed=ss.ex_seed + 1))
    items = X.pick(b, scope, n, ss.ex_seed, cids)
    title = {X.MOCK: "신입 교육 모의고사", X.WEAK: "맞춤 복습 시험지"}.get(scope, f"{stages.get(scope, '')} 확인 시험지") + f" {ss.ex_seed}회"
    sheet = X.body(b, items, title, get_store(), who or "", with_key)
    with form:
        st.download_button("시험지 파일 내려받기", X.print_html(sheet, title), file_name=f"{title}.html", mime="text/html", icon=":material/download:", on_click="ignore", width="stretch")
    with right, st.container(key="panel-expreview"):
        with st.container(key="head-expreview", horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
            st.html(f"<h4>미리보기<span class='head-count'>{n}문항</span></h4>")
            go = st.button("인쇄 · PDF 저장", icon=":material/print:", type="primary", key="ex_print")
        st.iframe(X.print_html(sheet, title, bar=False), height=760)
        if go:      # 미리보기 종이만 인쇄한다. 번호를 바꿔야 같은 버튼을 다시 눌러도 실행된다
            ss.ex_print_n = ss.get("ex_print_n", 0) + 1
            st.html(f"<script>/* {ss.ex_print_n} */ document.querySelector('.st-key-panel-expreview iframe').contentWindow.print()</script>", unsafe_allow_javascript=True)
