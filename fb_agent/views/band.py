"""매장 공지·채팅 (관리자 쪽). 직원 휴대폰의 홈·채팅 탭과 같은 저장소(store_db)를 쓴다.
매장에서 밴드로 하던 공지·스케줄 안내·근무 신청 대화를 ORDO 안에서 하고, 신청·승인은 채팅방에 자동으로 남는다."""
from html import escape

import streamlit as st

import notice_feed
import store_db
from auth_ui import current_user
from menu import Leaf
from state import get_store
from views import register
from views.common import kpis
from views.staff import APP_CSS

DOW = "월화수목금토일"


def _author() -> str:
    u = current_user() or {}
    return f"{u.get('name') or '관리자'}(관리자)"


def _post_notice():
    s = st.session_state
    title = s.get("nt_title", "").strip()
    if not title:
        st.toast("제목을 적어 주세요.", icon=":material/error:")
        return
    store_db.add_notice(title, s.get("nt_body", ""), _author(), bool(s.get("nt_pin")))
    s.nt_title, s.nt_body, s.nt_pin = "", "", False
    st.toast("공지를 올렸어요. 직원 휴대폰 홈에 바로 보여요.", icon=":material/check_circle:")


def _send():
    if store_db.post(_author(), st.session_state.get("admin_chat", "")):
        st.session_state.admin_chat = ""


@register("hr.band")
def band(leaf: Leaf):
    st.html(APP_CSS.split("/* 직원 앱")[0] + ".card{}" + APP_CSS[APP_CSS.index(".card {"):])   # 직원 앱의 카드·말풍선 모양만 (폭·아래 탭 규칙은 빼고)
    ns, msgs = notice_feed.all_notices(50), store_db.chat(200)
    reqs = [m for m in msgs if m["kind"] == "request"]
    kpis([("공지", f"{len(ns)}개", f"스케줄 자동 {sum(n['kind'] == 'schedule' for n in ns)}개 · 고정 {sum(int(n['pinned']) for n in ns)}개"), ("채팅", f"{sum(m['kind'] == 'msg' for m in msgs)}개", "최근 200개 중"),
          ("채팅으로 들어온 신청", f"{len(reqs)}건", "승인은 '휴무·연차·단축 신청'에서")], key="band")
    left, right = st.columns([1, 1], gap="large")
    with left:
        st.subheader("공지 올리기")
        with st.container(border=True):
            st.text_input("제목", key="nt_title", max_chars=60, placeholder="예: 12월 스케줄 올렸어요")
            st.text_area("내용", key="nt_body", max_chars=1000, height=110, placeholder="직원 휴대폰 홈에 그대로 보여요")
            with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
                st.checkbox("맨 위에 고정", key="nt_pin")
                st.button("공지 올리기", type="primary", icon=":material/campaign:", on_click=_post_notice, key="nt_send")
        st.subheader("올린 공지")
        if not ns:
            st.caption("아직 공지가 없어요.")
        for n in ns:
            with st.container(border=True):
                st.html(f'<div class="notice"><div class="h">{"<span class=pin>고정</span>" if n["pinned"] else ("<span class=pin>배치안</span>" if n.get("draft") else "<span class=pin>스케줄</span>") if n["kind"] == "schedule" else ""}{escape(n["title"])}</div>'
                        + (f'<div class="b">{escape(n["body"])}</div>' if n["body"] else "") + f'<div class="m">{escape(n["author"])} · {n["created_at"]}</div></div>')
                if n["kind"] == "schedule":
                    st.caption("스케줄 자료가 올라오면 ORDO가 자동으로 올리는 공지예요.")
                else:
                    st.button("삭제", key=f"nt_del_{n['id']}", type="tertiary", on_click=store_db.delete_notice, args=(n["id"],))
    with right:
        st.subheader(f"{get_store()} 채팅방")
        _feed()
        with st.container(horizontal=True, vertical_alignment="center"):
            st.text_input("메시지", key="admin_chat", placeholder="직원 모두에게 보내기", label_visibility="collapsed", max_chars=300)
            st.button("보내기", icon=":material/send:", type="primary", on_click=_send, key="admin_chat_send")


@st.fragment(run_every=5)
def _feed():
    rows = store_db.chat(80)
    me = _author()
    with st.container(height=520, border=True):
        if not rows:
            st.caption("아직 대화가 없어요.")
            return
        out = []
        for r in rows:
            when = r["created_at"][5:].replace("-", "/")
            if r["kind"] != "msg":
                out.append(f'<div class="sys"><b>{escape(r["name"])}</b> {escape(r["body"])} · {when}</div>')
            else:
                mine = r["name"] == me
                who = "" if mine else f'<div class="n">{escape(r["name"])}</div>'
                out.append(f'<div class="msg{" me" if mine else ""}">{who}<div class="bb">{escape(r["body"])}</div><div class="t">{when}</div></div>')
        st.html('<div class="chat">' + "".join(out) + "</div>")
