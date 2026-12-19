"""ORDO 에이전트: 작업공간 · 운영 요약 · 이상징후 · Q&A 대화창."""
from datetime import timedelta
from html import escape

import streamlit as st

import agent_run
import notify
import ops_agent as oa
import sales_data as sd
import store_db
from agent import TOPIC_QUESTIONS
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
def _goto(leaf_id: str):
    st.session_state.nav_target = leaf_id


def goal_strip(found: list, key: str = "goals"):
    """목표 다섯 개와 지금 상태."""
    state = oa.goal_state(found)
    cells = []
    for g, name in oa.GOALS.items():
        s = state[g]
        text, cls = ((f"결정할 일 {s['todo']}건", "hot" if s["urgent"] else "ask") if s["todo"] else (f"진행 중 {s['auto']}건", "run") if s["auto"]
                     else (f"알림 {s['info']}건", "run") if s["info"] else ("이상 없음", ""))
        cells.append(f'<div class="goal {cls}"><span class="mi">{oa.ICONS[g]}</span><div><div class="g">{name}</div><div class="s">{text}</div></div></div>')
    st.html('<div class="goals">' + "".join(cells) + "</div>")


def plan_card(p, key: str, full: bool = True):
    """에이전트가 준비한 일 하나: 결론 → 살펴본 값 → 비교한 선택지 → 승인하면 하는 일."""
    tone = "hot" if p.urgent and p.action else "run" if p.auto else ""
    with st.container(key=f"plan-{key}"):
        tag = "급함" if tone == "hot" else "스스로 진행" if p.auto else "승인 필요" if p.action else "알림"
        st.html(f'<div class="plan {tone}"><span class="mi">{oa.ICONS[p.goal]}</span><div><div class="pt">{escape(p.title)}<span class="ptag">{tag}</span></div>'
                f'<div class="pw">{escape(p.why)}</div></div></div>')
        if p.payload.get("reply") and p.action:
            st.text_area("보낼 글", value=p.payload["reply"], key=f"draft_{p.key}", label_visibility="collapsed", height=80)
        if full and (p.seen or p.options or p.steps):
            with st.expander("왜 이렇게 골랐나요?", expanded=False):
                html = ""
                if p.seen:
                    html += '<div class="ph">살펴본 것</div><ul>' + "".join(f"<li>{escape(x)}</li>" for x in p.seen) + "</ul>"
                if p.options:
                    html += '<div class="ph">비교한 선택지</div>' + "".join(
                        f'<div class="opt{" on" if o.picked else ""}"><span class="mi">{"check_circle" if o.picked else "radio_button_unchecked"}</span><div><b>{escape(o.name)}</b><br>{escape(o.why)}</div></div>'
                        for o in p.options)
                if p.steps:
                    html += '<div class="ph">승인하면</div><ol>' + "".join(f"<li>{escape(x)}</li>" for x in p.steps) + "</ol>"
                st.html(f'<div class="planbody">{html}</div>')
                if p.goal == "stock":
                    st.dataframe([{"품목": i["item"], "수량": i["qty"], "입고 예정": oa.when(i["arrival"]) if i["arrival"] else "-"} for i in p.payload["items"]], hide_index=True, width="stretch")
        with st.container(horizontal=True, vertical_alignment="center"):
            if p.action:
                st.button(p.action, key=f"ok_{key}", type="primary", icon=":material/check:", on_click=agent_run.approve, args=(p.key,))
            if p.leaf:
                st.button("직접 보기", key=f"see_{key}", on_click=_goto, args=(p.leaf,))
            if p.action or not p.auto:
                st.button("나중에", key=f"no_{key}", type="tertiary", on_click=agent_run.snooze, args=(p.key,))


def order_text_box():
    """방금 승인한 발주의 거래처 문구 (복사용)."""
    if st.session_state.get("agent_order_text"):
        sup, text = st.session_state.agent_order_text
        with st.expander(f"{sup}에 보낼 발주 문구", expanded=True, icon=":material/content_copy:"):
            st.code(text, language=None, wrap_lines=True)


@register("ai.workspace")
def workspace(leaf: Leaf):
    """에이전트 작업공간: 목표 상태 | 준비한 일(승인) | 묻기 | 작업 기록."""
    found = agent_run.plans()
    st.session_state.home_seen = max((w["id"] for w in notify.waiting()), default=0)      # 온 글은 아래 카드로 보이므로 알림 창을 겹쳐 띄우지 않는다
    todo, rest = [p for p in found if p.action], [p for p in found if not p.action]
    with st.container(horizontal=True, vertical_alignment="center", key="agenthead"):
        st.caption(f"{st.session_state.agent_at}에 재고, 근무 신청, 채팅, 교육, 매출을 살펴봤어요. 자료가 바뀌면 다시 판단해요.")
        st.button("지금 다시 점검", icon=":material/refresh:", key="agent_again", on_click=agent_run.plans, args=(True,))
    goal_strip(found)
    left, right = st.columns([3, 2], gap="medium")
    with left:
        st.subheader(f"결정만 남은 일 {len(todo)}건")
        order_text_box()
        if not todo:
            st.success("지금 결정할 일이 없어요. 새 일이 생기면 여기에 올려 둘게요.", icon=":material/task_alt:")
        for i, p in enumerate(todo):
            plan_card(p, f"w{i}")
        if rest:
            st.subheader("스스로 하고 있는 일과 알림")
            for i, p in enumerate(rest):
                plan_card(p, f"r{i}")
    with right:
        with st.container(key="panel-chat"):
            with st.container(key="head-chat"):
                st.html("<h4>에이전트에게 묻기</h4>")
            render_chat(build_context(), height=420, title=False, box="chatbox-work")
        with st.container(key="panel-log"):
            with st.container(key="head-log"):
                st.html("<h4>작업 기록</h4>")
            rows = store_db.logs(20)
            st.html('<div class="alog">' + "".join(
                f'<div><span class="t">{r["at"][5:].replace("-", "/")}</span><b class="{"v" if r["step"] == "결과 확인" else ""}">{escape(r["step"])}</b><span>{escape(r["body"])}</span></div>' for r in rows)
                + "</div>" if rows else '<div class="alog"><span>아직 기록이 없어요. 승인한 일과 스스로 한 일이 여기에 남아요.</span></div>')
