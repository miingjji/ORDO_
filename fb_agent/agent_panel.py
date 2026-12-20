"""ORDO 에이전트에게 묻기 UI. 답은 ai_chat(AI 가 매장 자료 도구를 골라 답함)이 쓰고, AI 를 못 쓰면 assistant 의 규칙 답으로 넘어간다.
우측 고정 패널(dock)과 우측 서랍(drawer)이 같은 본문을 공유."""
import time
from html import escape

import streamlit as st

import ai_chat
import assistant
from agent import GREETING, QUICK_QUESTIONS, AgentContext

LOOKING = {"todo": "할 일", "plan_day": "그날의 예상 매출과 지난해 실적, 짜 둔 근무", "stock_item": "품목 재고", "orders": "발주할 품목", "stock": "재고 상태", "supplier": "거래처 조건",
           "sales": "매출", "menu": "메뉴 판매", "schedule": "근무 스케줄", "staffing": "필요한 인원", "day_off": "쉬어도 되는지", "labor_cost": "인건비", "requests": "근무 신청",
           "training": "교육 진도", "manual": "매뉴얼", "notice": "매장 규칙", "calendar": "운영 일정"}


def _queue_quick():
    st.session_state.agent_pending = st.session_state.agent_quick
    st.session_state.agent_quick = None


def _clear():
    st.session_state.messages = []


def _stream(text: str):
    for word in text.split(" "):
        yield word + " "
        time.sleep(0.012)


def _answer(q: str, ctx: AgentContext, spot) -> assistant.Reply:
    """AI 로 답하고, 키가 없거나 AI 가 막히면 규칙으로 답한다. spot = 지금 무엇을 찾는지 적는 자리."""
    import agent_run
    import training_agent as ta
    from views.training import _api_key, _model
    key, plans = _api_key(), agent_run.plans()
    say = lambda text: spot.html(f'<div class="ask-wait"><i></i>{escape(text)}</div>')
    say("질문을 읽고 있어요")
    if not key:
        return assistant.reply(q, ctx, plans)
    past = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages[:-1]]

    def step(name: str, _query: str):
        say(f"{LOOKING.get(name, '매장 자료')} 확인하는 중")
    try:
        return ai_chat.ask(q, ctx, key, _model(), past, plans, step, post=lambda u, h, b: ta._post(u, h, b, timeout=75))
    except ai_chat.AiError as e:
        r = assistant.reply(q, ctx, plans)
        r.used = [*r.used, f"AI 대신 기본 답변 ({e})"]
        return r


def _open(leaf_id: str):
    st.session_state.nav_target = leaf_id


def _extras(m: dict, i: int, box: str):
    """답 아래: 바로 갈 화면과 확인한 자료 원문."""
    if m.get("links"):
        with st.container(horizontal=True):
            for j, (label, leaf) in enumerate(m["links"]):
                if st.button(f"{label} ›", key=f"ans_{box}_{i}_{j}", type="tertiary"):
                    _open(leaf)
                    st.rerun(scope="app")
    if m.get("facts"):
        with st.expander("확인한 자료: " + ", ".join(m["used"][:3] or ["매장 자료"]) + (f" 외 {len(m['used']) - 3}" if len(m["used"]) > 3 else "")):
            st.markdown("\n\n".join(f[2] for f in m["facts"]).replace("~", "\\~"))
    elif m.get("used"):
        st.caption("확인한 자료: " + ", ".join(m["used"]))


def render_chat(ctx: AgentContext, *, height: int, title: bool, quick: list[str] | None = None, box: str = "chatbox"):
    """box: 대화 칸의 키. style.py 가 이 키로 칸 높이를 창 높이에 맞춘다."""
    ss = st.session_state
    if title or ss.messages:
        with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute", key=f"asktop-{box}"):
            if title:
                st.markdown("#### 에이전트에게 묻기")
            if ss.messages:
                st.button("새 대화", icon=":material/add_comment:", type="tertiary", on_click=_clear, key=f"clear-{box}")
    chat = st.container(height=height, border=False, key=box, autoscroll=True)
    prompt = st.chat_input("매장 일을 물어보세요", key="agent_input") or ss.pop("agent_pending", None)
    suggestions = QUICK_QUESTIONS if quick is None else quick      # [] 이면 추천 질문 줄을 숨긴다 (작업공간은 왼쪽에 따로 있음)
    if prompt:
        ss.messages.append({"role": "user", "content": prompt})
    with chat:
        if not ss.messages:
            st.html(f'<div class="ask-hello">{escape(GREETING)}</div>')
            if suggestions:
                st.pills("추천 질문", suggestions, key="agent_quick", on_change=_queue_quick, label_visibility="collapsed")
        for i, m in enumerate(ss.messages):
            if m["role"] == "user":
                st.html(f'<div class="ask-me"><span>{escape(m["content"])}</span></div>')
                continue
            with st.container(key=f"ans-{box}-{i}"):
                st.markdown(m["content"].replace("~", "\\~"))
                _extras(m, i, box)
        if prompt:
            spot = st.empty()
            reply = _answer(prompt, ctx, spot)
            spot.empty()
            m = {"role": "assistant", "content": reply.text, "used": reply.used, "links": reply.links, "facts": reply.facts}
            with st.container(key=f"ans-{box}-{len(ss.messages)}"):
                st.write_stream(_stream(reply.text.replace("~", "\\~")))
                _extras(m, len(ss.messages), box)
            ss.messages.append(m)


@st.fragment
def agent_dock(ctx: AgentContext):
    """우측 고정 패널. fragment라서 대화해도 중앙 페이지가 다시 그려지지 않음."""
    with st.container(border=True, key="agent-dock"):
        render_chat(ctx, height=560, title=True, box="chatbox-dock")


@st.dialog("에이전트에게 묻기", position="right", width="medium")
def agent_drawer(ctx: AgentContext):
    """우측에서 열리는 전체 높이 서랍. 달력은 그대로 넓게 쓸 수 있음."""
    render_chat(ctx, height=480, title=False, box="chatbox-drawer")
