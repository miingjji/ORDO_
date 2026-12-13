"""ORDO 에이전트 채팅 UI. 우측 고정 패널(dock)과 우측 서랍(drawer)이 같은 본문을 공유."""
import time

import streamlit as st

from agent import GREETING, QUICK_QUESTIONS, AgentContext, answer

AVATAR = ":material/forum:"   # 로봇 얼굴 대신 말풍선 (장식 없는 업무 화면 기준)


def _queue_quick():
    st.session_state.agent_pending = st.session_state.agent_quick
    st.session_state.agent_quick = None


def _clear():
    st.session_state.messages = []


def _stream(text: str):
    for word in text.split(" "):
        yield word + " "
        time.sleep(0.012)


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
    prompt = st.chat_input("재고, 발주, 일정에 대해 물어보세요", key="agent_input") or ss.pop("agent_pending", None)

    if prompt:
        ss.messages.append({"role": "user", "content": prompt})
        reply = answer(prompt, ctx)
    with chat:
        if not ss.messages:
            with st.chat_message("assistant", avatar=AVATAR):
                st.markdown(GREETING)
        for m in ss.messages:
            with st.chat_message(m["role"], avatar=AVATAR if m["role"] == "assistant" else ":material/person:"):
                st.markdown(m["content"])
        if prompt:
            with st.chat_message("assistant", avatar=AVATAR):
                st.write_stream(_stream(reply))
            ss.messages.append({"role": "assistant", "content": reply})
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


@st.dialog("에이전트에게 묻기", position="right", width="medium", icon=":material/forum:")
def agent_drawer(ctx: AgentContext):
    """우측에서 열리는 전체 높이 서랍. 달력은 그대로 넓게 쓸 수 있음."""
    render_chat(ctx, height=480, title=False)
