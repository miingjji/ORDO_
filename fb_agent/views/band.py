"""채팅·공지 (관리자 쪽). 채팅은 직원마다 방이 따로 있고, 모두에게 알릴 일은 공지로 올린다.
직원 휴대폰의 채팅·소식 탭과 같은 저장소(store_db)를 쓴다."""
from html import escape

import streamlit as st

import accounts
import assistant
import demo_chat
import notice_feed
import notice_text as N
import notify
import store_db
from menu import Leaf
from views import register

ss = st.session_state
ICON = {"request": "edit_calendar", "decision": "task_alt", "ask": "smart_toy"}


def _post_notice():
    title = ss.get("nt_title", "").strip()
    if not title:
        st.toast("제목을 적어 주세요.", icon=":material/error:")
        return
    store_db.add_notice(title, ss.get("nt_body", ""), store_db.MANAGER, bool(ss.get("nt_pin")))
    ss.nt_title, ss.nt_body, ss.nt_pin = "", "", False
    st.toast("공지를 올렸어요. 직원 휴대폰 소식에 바로 보여요.", icon=":material/check_circle:")


def _weekly():
    ss.nt_title, ss.nt_body = "이번 주 스케줄 공지", N.WEEKLY


def bubbles(rows: list[dict], me: str, name_of=lambda r: r["name"]) -> str:
    """대화 한 방. me = 내 쪽(staff·admin). 같은 쪽이 이어서 쓴 글은 이름을 한 번만 적는다."""
    out, day, before = [], None, None
    for r in rows:
        d, t = r["created_at"][:10], r["created_at"][11:16]
        if d != day:
            out.append(f'<div class="day">{int(d[5:7])}월 {int(d[8:10])}일</div>')
            day, before = d, None
        if r["kind"] in ("request", "decision"):
            out.append(f'<div class="sys"><span class="mi">{ICON[r["kind"]]}</span><span>{escape(r["body"])}</span><i>{t}</i></div>')
            before = None
            continue
        mine, who = r["side"] == me, (r["side"], r["name"])
        head = "" if mine or who == before else f'<div class="n">{escape(name_of(r))}</div>'
        out.append(f'<div class="m{" me" if mine else ""}">{head}<div class="line"><div class="bb">{escape(r["body"])}</div><i>{t}</i></div></div>')
        before = who
    return '<div class="talk">' + "".join(out) + "</div>"


TALK_CSS = """<style>
.talk { display: flex; flex-direction: column; gap: 0.5rem; padding: 0.3rem 0; }
.talk .day { align-self: center; font-size: max(11px, 0.78rem); color: #6B7684; background: rgba(25,31,40,0.05); border-radius: 99px; padding: 0.2rem 0.75rem; margin: 0.5rem 0; }
.talk .m { display: flex; flex-direction: column; align-items: flex-start; } .talk .m.me { align-items: flex-end; }
.talk .n { font-size: max(11px, 0.82rem); font-weight: 600; color: #4E5968; margin: 0.35rem 0 0.25rem 0.15rem; }
.talk .line { display: flex; align-items: flex-end; gap: 0.4rem; max-width: 84%; } .talk .me .line { flex-direction: row-reverse; }
.talk .bb { background: #F2F4F6; color: #191F28; border-radius: 4px 12px 12px 12px; padding: 0.6rem 0.9rem; line-height: 1.5; white-space: pre-wrap; overflow-wrap: anywhere; }
.talk .me .bb { background: #3182F6; color: #fff; border-radius: 12px 4px 12px 12px; }
.talk i { font-style: normal; font-size: max(11px, 0.72rem); color: #8B95A1; white-space: nowrap; font-variant-numeric: tabular-nums; }
.talk .sys { align-self: center; display: flex; gap: 0.45rem; align-items: center; background: #E9EEF5; color: #22304A; border-radius: 6px; padding: 0.5rem 0.85rem; font-size: 0.88rem; line-height: 1.45; max-width: 94%; }
.talk .sys .mi { font-size: 1.15rem; } .talk .sys i { color: #4E5968; }
</style>"""
PAGE_CSS = """<style>
.st-key-rooms { gap: 0.25rem; }
.st-key-rooms button { justify-content: flex-start; min-height: 4rem; padding: 0.55rem 0.8rem; border-radius: 4px; border: 0; border-bottom: 1px solid #F2F4F6; background: transparent; }
.st-key-rooms button[kind="primary"] { background: #E9EEF5 !important; color: #191F28 !important; }
.st-key-rooms button:hover { background: #F2F4F6; }
.st-key-rooms button > div { width: 100%; justify-content: flex-start; } .st-key-rooms button p { text-align: left; line-height: 1.5; color: #4E5968; }
.st-key-rooms button p strong { color: #191F28; font-size: 1rem; }
.st-key-talkbox [data-testid="stChatInput"] > div { background: #fff; border: 1px solid #B0B8C1; border-radius: 8px; }
.st-key-draftbox { background: #F5F7FA; border-radius: 6px; padding: 0.85rem 1rem; flex-direction: row !important; align-items: center; justify-content: space-between; gap: 1rem; flex-wrap: nowrap !important; }
.st-key-draftbox > [data-testid="stElementContainer"]:has(.dr) { flex: 1 1 auto; min-width: 0; } .st-key-draftbox > [data-testid="stElementContainer"]:has(button) { flex: 0 0 auto; width: auto !important; }
.dr b { font-size: 0.85rem; color: #22304A; } .dr p { margin: 0.15rem 0 0.2rem; color: #191F28; line-height: 1.55; } .dr span { font-size: 0.8rem; color: #6B7684; }
.rhead { font-weight: 700; font-size: 1.1rem; color: #191F28; } .rhead span { font-weight: 500; font-size: 0.85rem; color: #6B7684; margin-left: 0.5rem; }
</style>"""


def _pick(room: str):
    ss.band_room = room


def _start_room():
    if ss.get("band_new"):
        ss.band_room, ss.band_new = ss.band_new, None


def _tail(rows: list[dict]) -> str:
    """답을 기다리는 글: 내가 마지막으로 답한 뒤 직원이 이어서 쓴 글 모두."""
    out = []
    for r in reversed(rows):
        if r["side"] != store_db.STAFF:
            break
        out.append(r["body"])
    return " ".join(reversed(out))


def _ai_draft(mid: int, text: str):
    """규칙·매뉴얼로 초안을 못 만든 글은 눌렀을 때만 AI 에게 부탁한다."""
    import ai_chat
    import training_agent as ta
    from state import get_today
    from views.training import _api_key, _model
    key = _api_key()
    if not key:
        st.toast("AI 키가 없어 초안을 쓸 수 없어요.", icon=":material/error:")
        return
    try:
        ss.ai_draft = (mid, ai_chat.draft_reply(text, get_today(), key, _model(), post=lambda u, h, b: ta._post(u, h, b, timeout=45)), "AI가 쓴 초안이에요. 내용을 확인하고 보내 주세요")
    except ai_chat.AiError as e:
        st.toast(f"초안을 쓰지 못했어요. {e}", icon=":material/error:")


def _when(at: str, today: str) -> str:
    return at[11:16] if at[:10] == today else f"{int(at[5:7])}/{int(at[8:10])}"


def _send(room: str, text: str):
    demo = any(r["room"] == room and r["demo"] for r in store_db.rooms())
    store_db.post(store_db.MANAGER, text, room=room, side=store_db.ADMIN, demo=demo)


@register("hr.band")
def band(leaf: Leaf):
    st.html(TALK_CSS + PAGE_CSS)
    tab = st.segmented_control("보기", ["채팅", "공지"], default="채팅" if "band_tab" not in ss else None, key="band_tab", label_visibility="collapsed") or "채팅"
    if tab == "채팅":
        _inbox()
    else:
        _notices()


@st.fragment(run_every=4)
def _inbox():
    rooms = store_db.rooms()
    names = [r["room"] for r in rooms]
    room = ss.get("band_room") or (names[0] if names else None)
    with st.container(key="desk-talk"):
        left, right = st.columns([1, 2.4], gap="small")
    with right, st.container(key="panel-talk"):
        if room is None:
            st.caption("왼쪽에서 직원을 골라 대화를 시작하세요.")
        else:
            store_db.mark_read(room, store_db.ADMIN)
            rows = store_db.chat(120, room)
            demo = any(r["demo"] for r in rows)
            with st.container(key="head-talk"):
                st.html(f'<div class="rhead">{escape(room)}<span>{"시연용 가상 대화" if demo else "1:1 채팅"}</span></div>')
            with st.container(height=440, border=False, key="talkfeed", autoscroll=True):
                st.html(bubbles(rows, store_db.ADMIN) if rows else '<div class="talk"><div class="day">아직 나눈 대화가 없어요</div></div>')
            with st.container(key="talkbox"):
                if rows and rows[-1]["side"] == store_db.STAFF and rows[-1]["kind"] == "msg":
                    draft, src = assistant.staff_reply(room, rows[-1]["body"])
                    if not draft and ss.get("ai_draft", (0,))[0] == rows[-1]["id"]:
                        _, draft, src = ss.ai_draft
                    with st.container(key="draftbox"):
                        if draft:
                            st.html(f'<div class="dr"><b>답장 초안</b><p>{escape(draft)}</p><span>{escape(src)}</span></div>')
                            if st.button("이대로 보내기", key=f"draft_send_{rows[-1]['id']}", type="primary"):
                                _send(room, draft)
                                notify.rerun_part()
                        else:
                            st.button("답장 초안 쓰기", key=f"draft_ai_{rows[-1]['id']}", icon=":material/edit_note:", on_click=_ai_draft, args=(rows[-1]["id"], _tail(rows)))
                text = st.chat_input(f"{room}님에게 보내기", key=f"admin_chat_{room}", max_chars=300)
                if text:
                    _send(room, text)
                    notify.rerun_part()
    with left, st.container(key="panel-rooms"):
        with st.container(key="head-rooms"):
            st.html(f"<h4>직원 채팅<span class='head-count'>{len(rooms)}명</span></h4>")
        with st.container(key="rooms", height=470, border=False):
            now = f"{store_db.today_kst()}"
            for r in rooms:
                n = r["unread"] if r["room"] != room else 0
                body = r["body"].replace("\n", " ")
                mark = f" :red-badge[{n}]" if n else ""
                st.button(f"**{r['room']}** :gray[{'시연 · ' if r['demo'] else ''}{_when(r['created_at'], now)}]{mark}  \n{'나: ' if r['side'] == store_db.ADMIN else ''}{body[:22]}{'…' if len(body) > 22 else ''}".replace("~", "\\~"),
                          key=f"room_{r['room']}", type="primary" if r["room"] == room else "tertiary", width="stretch", on_click=_pick, args=(r["room"],))
            if not rooms:
                st.caption("아직 대화가 없어요.")
        others = [s["name"] for s in accounts.staff_roster() if s["name"] not in names]
        st.selectbox("새 대화", others, index=None, key="band_new", placeholder="새 대화 시작", label_visibility="collapsed", on_change=_start_room)
        if any(r["demo"] for r in rooms):
            st.button("시연용 대화 지우기", key="demo_del", type="tertiary", on_click=store_db.delete_demo_chat)
        else:
            st.button("시연용 대화 넣기", key="demo_add", type="tertiary", on_click=demo_chat.add, help="실제 직원이 아닌 가상 인물 여러 명의 대화를 넣어요.")


def _notices():
    left, right = st.columns([1, 1], gap="large")
    with left:
        st.subheader("모두에게 공지 올리기")
        with st.container(border=True):
            st.button("이번 주 스케줄 공지 문구 넣기", icon=":material/calendar_view_week:", on_click=_weekly, key="nt_weekly")
            st.text_input("제목", key="nt_title", max_chars=60, placeholder="예: 12월 스케줄 올렸어요")
            st.text_area("내용", key="nt_body", max_chars=1000, height=130, placeholder="직원 휴대폰 소식에 그대로 보여요")
            with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
                st.checkbox("맨 위에 고정", key="nt_pin")
                st.button("공지 올리기", type="primary", icon=":material/campaign:", on_click=_post_notice, key="nt_send")
        with st.expander("늘 고정되는 안내 (근무 코드·준비물)", icon=":material/push_pin:"):
            st.markdown("근무 코드: " + ", ".join(f"**{c}** {h}시" for c, h in N.CODES) + f"  \n{N.CODE_NOTE}\n\n쉬는 시간: {N.BREAK}\n\n서류: {', '.join(N.PAPERS)}\n\n준비물: {', '.join(N.CLOTHES)}\n\n{N.FIRST_DAY}")
    with right:
        st.subheader("올린 공지")
        for n in notice_feed.all_notices(50):
            with st.container(border=True):
                tag = "고정" if n["pinned"] else "확정 전" if n.get("draft") else "스케줄" if n["kind"] == "schedule" else ""
                st.html(f'<div class="notice"><div class="h">{f"<span class=pin>{tag}</span>" if tag else ""}{escape(n["title"])}</div>'
                        + (f'<div class="b">{escape(n["body"])}</div>' if n["body"] else "") + f'<div class="m">{escape(n["author"])}</div></div>')
                if n["kind"] != "schedule":
                    st.button("삭제", key=f"nt_del_{n['id']}", type="tertiary", on_click=store_db.delete_notice, args=(n["id"],))
