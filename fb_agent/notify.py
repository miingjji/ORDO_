"""관리자 화면 오른쪽 아래 알림 창: 직원이 채팅·근무 신청을 보내면 어느 화면에 있든 뜬다.
같은 주기로 에이전트가 진행 중인 대체 근무의 답장을 살펴 다음 행동을 한다 (ops_agent.follow_up)."""
from html import escape

import streamlit as st
from streamlit.errors import StreamlitAPIException

import ops_agent
import store_db

ss = st.session_state
SHOW = 1          # 여러 명이 보냈으면 한 장으로 묶는다


def _seen(upto: int):
    ss.notify_seen = max(ss.get("notify_seen", 0), upto)


def _close_event(i: int):
    ss.notify_events = [e for j, e in enumerate(ss.get("notify_events", [])) if j != i]


def open_room(room: str, upto: int = 0):
    ss.band_room, ss.band_tab = room, "채팅"
    ss.nav_target = "hr-band"
    _seen(upto)


def waiting() -> list[dict]:
    """안 읽은 글을 방마다 하나로: [{room, body, kind, n, id}] 최근 것부터."""
    by = {}
    for m in store_db.unread(store_db.ADMIN):
        by[m["room"]] = {"room": m["room"], "body": m["body"], "kind": m["kind"], "id": m["id"], "n": by.get(m["room"], {}).get("n", 0) + 1}
    return sorted(by.values(), key=lambda x: -x["id"])


def _card(key: str, icon: str, title: str, body: str) -> tuple[bool, bool]:
    with st.container(key=f"ncard-{key}"):
        st.html(f'<div class="nc" role="status"><div class="pic mi">{icon}</div><div><div class="h">{escape(title)}</div><div class="b">{escape(body)}</div></div></div>')
        with st.container(horizontal=True):
            go = st.button("열기", key=f"ngo-{key}", type="primary")
            no = st.button("닫기", key=f"nno-{key}", type="tertiary")
    return go, no


@st.fragment(run_every=4)
def render(current_leaf: str):
    ss.notify_events = [*ss.get("notify_events", []), *ops_agent.follow_up()]
    seen = max(ss.get("notify_seen", 0), ss.get("home_seen", 0) if current_leaf in ("home", "agent") else 0)      # 두 화면은 본문에서 이미 알렸다
    cards = [] if current_leaf == "hr-band" else [w for w in waiting() if w["id"] > seen]
    if not cards and not ss.notify_events:
        return
    with st.container(key="notify"):
        for i, e in enumerate(ss.notify_events[-SHOW:]):
            go, no = _card(f"e{i}", "smart_toy", "ORDO가 알려드려요", e)
            if go or no:
                _close_event(i)
                if go:
                    ss.nav_target = "agent"
                st.rerun(scope="app")
        if len(cards) > SHOW:
            go, no = _card("all", "forum", f"안 읽은 채팅이 {len(cards)}명에게서 왔어요", ", ".join(c["room"] for c in cards[:6]))
            if go:
                open_room(cards[0]["room"], cards[0]["id"])
            if no:
                _seen(cards[0]["id"])
            if go or no:
                st.rerun(scope="app")
            return
        for c in reversed(cards):
            req = c["kind"] == "request"
            go, no = _card(c["room"], "edit_calendar" if req else "chat", f"{c['room']}님" + (" 근무 신청" if req else f" 새 채팅 {c['n']}개" if c["n"] > 1 else " 새 채팅"), c["body"])
            if go:
                if req:
                    _seen(c["id"])
                    ss.nav_target = "hr-swap"
                else:
                    open_room(c["room"], c["id"])
            if no:
                _seen(c["id"])
            if go or no:
                st.rerun(scope="app")


def rerun_part():
    """조각만 다시 그린다. 화면 전체를 그리던 중이면 조각만 그릴 수 없으므로 전체를 다시 그린다."""
    try:
        st.rerun(scope="fragment")
    except StreamlitAPIException:
        st.rerun()
