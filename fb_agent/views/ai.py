"""ORDO 에이전트: 작업공간 · 운영 요약 · 이상징후 · Q&A 대화창."""
from datetime import timedelta

import streamlit as st

import sales_data as sd
from agent import QUICK_QUESTIONS, TOPIC_QUESTIONS
from agent_context import build_context
from agent_panel import render_chat
from insights import build_alerts
from menu import Leaf, breadcrumb
from routing import go
from state import get_calendar, get_recs, get_store, get_today
from unit_info import qty_for
from views import register
from views.common import kpis, no_data, pct_delta, sales_notice, won

LEVEL = {"high": ("긴급", "red", ":material/error:"), "medium": ("주의", "orange", ":material/warning:"),
         "info": ("정보", "blue", ":material/info:")}


def weekly_brief():
    """최근 7영업일 운영 요약: (지표 목록, 요약 줄 목록, 이상징후) — 매출 데이터가 없으면 None."""
    store, recs = get_store(), get_recs()
    end = sd.latest_day(get_today())
    if end is None:
        return None
    cur, prev = sd.daily(end - timedelta(days=6), end), sd.daily(end - timedelta(days=13), end - timedelta(days=7))
    s_now, s_prev = int(cur["sales"].sum()), int(prev["sales"].sum())
    ticket = int(cur["sales"].sum() / max(1, cur["customers"].sum()))
    todo = [r for r in recs if r.status in ("URGENT", "ORDER_NOW", "ORDER_SOON")]
    alerts = [a for a in build_alerts(store, end, recs) if a.level != "info"]
    metrics = [("7일 매출", won(s_now), (pct_delta(s_now, s_prev) + " 전주 대비") if s_prev else None), ("객단가", won(ticket), None),
               ("발주 필요", f"{len(todo)}개", None)]
    lines = [f"**{store} 주간 운영 요약 ({end - timedelta(days=6):%m/%d}~{end:%m/%d}, 영업일 {len(cur)}일)**", "",
             f"- 매출 {won(s_now)}" + (f" (전주 대비 {pct_delta(s_now, s_prev)})" if s_prev else "") + f", 객단가 {won(ticket)}"]
    lines += [f"- 발주 필요: {r.item} ({r.supplier}, {qty_for(r.item, r.order_packs)}, {r.status})" for r in todo] or ["- 발주 필요 품목 없음"]
    lines += [f"- 주의: {a.title} — {a.detail}" for a in alerts] or ["- 감지된 이상징후 없음"]
    return metrics, lines, alerts


@register("ai.report")
def report(leaf: Leaf):
    sales_notice("POS")
    brief = weekly_brief()
    if brief is None:
        return no_data("매출 데이터가 없어요.")
    metrics, lines, _ = brief
    kpis(metrics)
    text = "\n".join(lines)

    with st.container(border=True):
        st.markdown(text)
    st.caption("복사해서 공유할 수 있는 텍스트")
    st.code(text, language=None)


@register("ai.alerts")
def alerts(leaf: Leaf):
    sales_notice("POS")
    found = build_alerts(get_store(), sd.anchor(get_today()), get_recs())
    st.caption("재고·매출·취소 데이터를 규칙으로 점검한 결과입니다 (인건비·인력 배치는 근태 데이터가 없어 점검하지 않아요).")
    for i, a in enumerate(found):
        label, color, icon = LEVEL[a.level]
        with st.container(border=True):
            left, right = st.columns([5, 2], vertical_alignment="center")
            with left:
                st.markdown(f":{color}-badge[{icon} {label}] **{a.title}**")
                st.caption(a.detail)
            if right.button(" › ".join(breadcrumb(a.leaf)[1:]), key=f"alert_go_{i}", icon=":material/arrow_forward:", width="stretch"):
                go(a.leaf)


@register("ai.chat")
def chat(leaf: Leaf):
    st.caption(f"'{leaf.arg}' 관련 질문을 자유롭게 해보세요. 추천 질문을 눌러도 돼요.")
    with st.container(border=True):
        render_chat(build_context(), height=520, title=False, quick=TOPIC_QUESTIONS[leaf.arg], box="chatbox-page")


# ---------------- 에이전트 작업공간 ----------------
TOPICS = {
    "전체": QUICK_QUESTIONS,
    "발주·재고": TOPIC_QUESTIONS["발주 추천"],
    "리드타임": TOPIC_QUESTIONS["리드타임 조회"],
    "인력·스케줄": TOPIC_QUESTIONS["스케줄 조정 문의"],
    "매출·일정": ["오늘 매출 알려줘", "이번 주 일정 알려줘", "휴무일 언제야?", "인력·매출 이슈 있어?"],
}


def _ask(q: str):
    st.session_state.agent_pending = q


@register("ai.workspace")
def workspace(leaf: Leaf):
    """에이전트 전용 화면: 왼쪽 주제·자주 묻는 질문·확인할 이상징후 | 가운데 대화 | 오른쪽 이번 주 운영 요약."""
    brief = weekly_brief()
    left, center, right = st.columns([1.15, 2.9, 1.45], gap="small")

    with left, st.container(key="panel-topics"):
        with st.container(key="head-topics"):
            st.html("<h4>주제</h4>")
        topic = st.radio("주제", list(TOPICS), key="ws_topic", label_visibility="collapsed")
        st.html('<div class="side-label">자주 묻는 질문</div>')
        for i, q in enumerate(TOPICS[topic]):
            st.button(q, key=f"ws_q_{i}", type="tertiary", width="stretch", on_click=_ask, args=(q,))

    with center, st.container(key="panel-chat"):
        with st.container(key="head-chat"):
            st.html("<h4>에이전트에게 묻기</h4>")
        render_chat(build_context(), height=520, title=False, quick=[], box="chatbox-page")

    with right, st.container(key="panel-brief"):
        with st.container(key="head-brief"):
            st.html("<h4>이번 주 운영 요약</h4>")
        if brief is None:
            st.caption("매출 데이터가 없어요.")
            return
        metrics, lines, alerts = brief
        for label, value, delta in metrics:
            st.metric(label, value, delta, delta_color="inverse" if label == "발주 필요" else "normal")
        st.html(f'<div class="side-label">확인할 이상징후 {len(alerts)}건</div>')
        for i, a in enumerate(alerts[:6]):
            st.button(f"{'긴급' if a.level == 'high' else '주의'} · {a.title}", key=f"ws_alert_{i}", type="tertiary", width="stretch",
                      help=a.detail, on_click=lambda lf=a.leaf: st.session_state.update(nav_target=lf))
        with st.popover("요약 복사", icon=":material/content_copy:", width="stretch"):
            st.code("\n".join(lines), language=None)
