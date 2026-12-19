"""ORDO 에이전트에게 묻기 UI (답은 assistant.py 가 매장 자료에서 찾는다). 우측 고정 패널(dock)과 우측 서랍(drawer)이 같은 본문을 공유."""
import time

import streamlit as st

import assistant
from agent import GREETING, QUICK_QUESTIONS, AgentContext

AVATAR = ":material/smart_toy:"   # 직원 채팅(말풍선)과 헷갈리지 않게 구분한다


def _queue_quick():
    st.session_state.agent_pending = st.session_state.agent_quick
    st.session_state.agent_quick = None


def _clear():
    st.session_state.messages = []


def _stream(text: str):
    for word in text.split(" "):
        yield word + " "
        time.sleep(0.012)


def _ask_llm():
    """도구를 규칙으로 못 고를 때만 부르는 LLM. 키가 없으면 None."""
    from views.training import _api_key, _model
    import guide as G
    import training_agent as ta
    key = _api_key()
    return G.openrouter_rephraser(key, _model(), post=lambda u, h, b: ta._post(u, h, {**b, "max_tokens": 1500}, timeout=25)) if key else None


def _open(leaf_id: str):
    st.session_state.nav_target = leaf_id


def _extras(m: dict, i: int, box: str):
    """답 아래: 무엇을 확인했는지와 바로 갈 화면."""
    if m.get("used"):
        st.caption("확인한 자료: " + " · ".join(m["used"]))
    if m.get("links"):
        with st.container(horizontal=True):
            for j, (label, leaf) in enumerate(m["links"]):
                if st.button(f"{label} ›", key=f"ans_{box}_{i}_{j}", type="tertiary"):
                    _open(leaf)
                    st.rerun(scope="app")


def render_chat(ctx: AgentContext, *, height: int, title: bool, quick: list[str] | None = None, box: str = "chatbox"):
    """box: 대화 칸의 키. style.py 가 이 키로 칸 높이를 창 높이에 맞춘다."""
    ss = st.session_state
    with st.container(horizontal=True, vertical_alignment="center"):
        if title:
            st.markdown("#### 에이전트에게 묻기")
        if ss.messages:
            st.button("대화 지우기", icon=":material/delete_sweep:", type="tertiary", on_click=_clear)
    chat = st.container(height=height, border=False, key=box)
    suggest = st.container()
    prompt = st.chat_input("예: 지난주 매출이 왜 달라졌어?", key="agent_input") or ss.pop("agent_pending", None)

    if prompt:
        ss.messages.append({"role": "user", "content": prompt})
        import agent_run
        with chat, st.spinner("매장 자료를 확인하고 있어요"):
            reply = assistant.reply(prompt, ctx, _ask_llm(), agent_run.plans())
    with chat:
        if not ss.messages:
            with st.chat_message("assistant", avatar=AVATAR):
                st.markdown(GREETING)
        for i, m in enumerate(ss.messages):
            with st.chat_message(m["role"], avatar=AVATAR if m["role"] == "assistant" else ":material/person:"):
                st.markdown(m["content"].replace("~", "\\~"))
                _extras(m, i, box)
        if prompt:
            with st.chat_message("assistant", avatar=AVATAR):
                st.write_stream(_stream(reply.text.replace("~", "\\~")))
                m = {"role": "assistant", "content": reply.text, "used": reply.used, "links": reply.links}
                _extras(m, len(ss.messages), box)
            ss.messages.append(m)
    suggestions = QUICK_QUESTIONS if quick is None else quick      # [] 이면 추천 질문 줄을 숨긴다 (작업공간은 왼쪽에 따로 있음)
    if not ss.messages and suggestions:
        with suggest:
            st.pills("추천 질문", suggestions, key="agent_quick", on_change=_queue_quick,
                     label_visibility="collapsed")


@st.fragment
def agent_dock(ctx: AgentContext):
    """우측 고정 패널. fragment라서 대화해도 중앙 페이지가 다시 그려지지 않음."""
    with st.container(border=True, key="agent-dock"):
        render_chat(ctx, height=560, title=True, box="chatbox-dock")


@st.dialog("에이전트에게 묻기", position="right", width="medium", icon=":material/smart_toy:")
def agent_drawer(ctx: AgentContext):
    """우측에서 열리는 전체 높이 서랍. 달력은 그대로 넓게 쓸 수 있음."""
    render_chat(ctx, height=480, title=False)
