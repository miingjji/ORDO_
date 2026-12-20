"""직원 휴대폰 화면 (앱 구조): 아래 탭 = 홈 · 스케줄 · 교육 · 소식 · 채팅 · 신청.

매장에서 밴드로 하던 일을 한곳에 모았다. 공지와 주간 스케줄은 '소식'에 게시글로 올라오고, 채팅은 관리자와 1:1 이다.
근무 신청을 보내면 내 채팅방에 자동으로 올라가며 관리자가 승인·반려하면 그 결과도 올라간다.
스케줄은 매장이 올리는 단위대로 1주일(월~일)씩 본다. 매출·인건비 같은 관리자 정보는 보여 주지 않는다.
"""
from datetime import datetime, timedelta
from html import escape

import pandas as pd
import streamlit as st

import guide as G
import approved_shift
import guide_art
import notice_feed
import notice_text as N
import notify
import staffing_agent as sa
import store_db
import team_plan
from labor import SHIFT_RX, START
from notice_feed import monday, week_label
from state import get_store, get_today
from views import guide as guide_view
from views.band import TALK_CSS, bubbles
from views.hr import shift_time

STATUS_CLASS = {store_db.PENDING: "wait", store_db.APPROVED: "ok", store_db.REJECTED: "no", store_db.CANCELED: "off"}
AHEAD_DAYS = 62
DOW = "월화수목금토일"
NAV = {"홈": ":material/home:", "스케줄": ":material/calendar_view_week:", "교육": ":material/school:", "소식": ":material/campaign:",
       "채팅": ":material/forum:", "신청": ":material/edit_calendar:"}

APP_CSS = """
<style>
/* 직원 앱: 폭을 휴대폰 한 장으로 묶고, 아래에 탭 막대를 고정한다.
   rem 기준을 관리자 웹(15px)보다 작은 13px 로 낮춰 글자·여백·버튼을 함께 줄인다. 작은 글자는 11px, 누르는 곳은 40px 아래로 내려가지 않는다 */
html { font-size: 13px !important; }
[data-testid="stMain"] button[data-testid^="stBaseButton"] { min-height: 40px; }
[data-testid="stMain"] [data-testid="stButtonGroup"] button { min-height: 38px; }
[data-testid="stMain"] [data-testid="stWidgetLabel"] p, [data-testid="stMain"] button p, [data-testid="stMain"] [data-testid="stCaptionContainer"] p { font-size: max(12.5px, 1em); }
[data-testid="stMain"] :is([data-testid="stTextInputRootElement"], [data-testid="stDateInputField"], [data-baseweb="select"] > div) { min-height: 42px; }
[data-testid="stMain"] :is(input, textarea) { font-size: 16px !important; }   /* 이보다 작으면 아이폰이 입력할 때 화면을 확대한다 */
.st-key-staff-start, .ss-list, .st-key-to_admin { display: none !important; }   /* 로그인 직후 홈을 불러오는 동안 시작 화면이 흐리게 남지 않게 */
.stApp { background: #F2F4F6; }
[data-testid="stMainBlockContainer"] { max-width: 480px !important; padding: 0.75rem 1rem 6.5rem !important; }
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] { gap: 0.8rem; }
[data-testid="stHeader"], [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] { display: none !important; }
.app-bar .t { font-size: 1.2rem; font-weight: 800; color: #191F28; letter-spacing: -0.01em; }
.app-bar .s { font-size: 0.85rem; color: #6B7684; margin-top: 0.1rem; }
/* 오늘 카드: 앱을 열면 가장 먼저 보는 것 */
.hero { position: relative; overflow: hidden; border-radius: 10px; background: #22304A; color: #fff; padding: 1.2rem 1.25rem; min-height: 10rem; box-sizing: border-box; }
.hero.off { background: #4E5968; }
.hero .hi { font-size: 1rem; font-weight: 600; } .hero .what { font-size: 1.75rem; font-weight: 800; line-height: 1.3; letter-spacing: -0.02em; margin-top: 0.3rem; max-width: 12.5rem; word-break: keep-all; }
.hero .when { font-size: 0.95rem; margin-top: 0.6rem; max-width: 13.5rem; line-height: 1.5; }
.hero .cnt { display: inline-block; background: #fff; color: #22304A; font-weight: 750; border-radius: 4px; padding: 0.3rem 0.7rem; margin-top: 0.8rem; font-size: 0.95rem; font-variant-numeric: tabular-nums; } .hero.off .cnt { color: #333D4B; }
.hero img { position: absolute; right: -0.4rem; bottom: -0.2rem; width: 9rem; }
/* 알려 줄 것 한 줄 (새 채팅) */
.st-key-newchat { background: #fff; border-radius: 10px; padding: 0.9rem 1rem; flex-wrap: nowrap !important; box-shadow: 0 0 0 2px #3182F6; }
.nchat { display: flex; gap: 0.75rem; align-items: center; } .nchat .mi { font-size: 1.6rem; color: #3182F6; } .nchat b { color: #191F28; display: block; } .nchat span.b { color: #4E5968; font-size: 0.9rem; display: -webkit-box; -webkit-line-clamp: 1; -webkit-box-orient: vertical; overflow: hidden; }
.st-key-staffnav { position: fixed; left: 0; right: 0; bottom: 0; z-index: 999; background: #FFFFFF; border-top: 1px solid #E5E8EB;
  padding: 0.35rem max(0.5rem, calc(50vw - 240px)) calc(0.35rem + env(safe-area-inset-bottom)); }
.st-key-staffnav [data-testid="stElementContainer"], .st-key-staffnav [data-testid="stLayoutWrapper"], .st-key-staffnav [data-testid="stButtonGroup"],
.st-key-staffnav [role="radiogroup"] { width: 100% !important; max-width: none !important; }
.st-key-staffnav [role="radiogroup"] { display: grid !important; grid-template-columns: repeat(6, 1fr); gap: 0; }
.st-key-staffnav button p { white-space: nowrap; overflow: visible !important; text-overflow: clip !important; }
.st-key-staffnav button { border: 0 !important; background: transparent !important; box-shadow: none !important; width: 100%;
  min-height: 3.3rem; padding: 0.25rem 0 !important; color: #8B95A1 !important; border-radius: 10px !important; }
.st-key-staffnav button span[data-has-shortcut] { display: flex !important; flex-direction: column !important; align-items: center; gap: 0.15rem; }
.st-key-staffnav button [data-testid="stIconMaterial"] { font-size: 1.5rem !important; }
.st-key-staffnav button p { font-size: max(11px, 0.72rem) !important; margin: 0; }
.st-key-staffnav button[aria-checked="true"] { color: #22304A !important; }
.st-key-staffnav button[aria-checked="true"] p { font-weight: 700; }
.card { background: #FFFFFF; border-radius: 10px; padding: 1.15rem 1.2rem; }
.card .lb { font-size: max(11px, 0.8rem); color: #6B7684; }
.card .big { font-size: 1.45rem; font-weight: 750; color: #191F28; margin-top: 0.15rem; font-variant-numeric: tabular-nums; }
.card .sub { font-size: 0.85rem; color: #4E5968; margin-top: 0.15rem; }
.tag { display: inline-block; font-size: max(11px, 0.72rem); font-weight: 650; color: #1B64DA; background: #E8F3FF; border-radius: 6px; padding: 0.05rem 0.4rem; margin-left: 0.35rem; vertical-align: 2px; }
.tag.gray { color: #4E5968; background: #F2F4F6; }
.sec-t { display: flex; justify-content: space-between; align-items: baseline; font-size: 1.12rem; font-weight: 750; color: #191F28; margin: 0.7rem 0.2rem -0.3rem; }
.sec-t span { font-weight: 500; color: #6B7684; font-size: max(11px, 0.82rem); }
/* 1주 띠: 7칸 */
.week { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 0.25rem; }
.week .dy { text-align: center; display: flex; flex-direction: column; align-items: center; border-radius: 6px; padding: 0.45rem 0 0.5rem; border: 1.5px solid transparent; }
.week .dy.now { background: #E9EEF5; }
.week .dw { font-size: max(11px, 0.72rem); color: #8B95A1; }
.week .dw.we { color: #1B64DA; }
.week .dy .dn { display: block; width: 100%; text-align: center; font-size: 1.15rem; font-weight: 750; color: #191F28; margin: 0.1rem 0 0.35rem; font-variant-numeric: tabular-nums; }
.week .cd { display: block; width: calc(100% - 0.2rem); box-sizing: border-box; text-align: center; overflow: hidden; white-space: nowrap; font-size: max(11px, 0.78rem); font-weight: 700; border-radius: 4px; padding: 0.28rem 0; line-height: 1.1; }
.week .cd.w { background: #3182F6; color: #FFFFFF; }
.week .cd.e { background: #E8F3FF; color: #1B64DA; }
.week .cd.o { background: #F2F4F6; color: #B0B8C1; font-weight: 500; }
.week .cd.n { color: #D1D6DB; }
.legend { display: flex; gap: 0.8rem; font-size: max(11px, 0.74rem); color: #6B7684; margin-top: 0.6rem; }
.legend i { display: inline-block; width: 0.6rem; height: 0.6rem; border-radius: 3px; margin-right: 0.25rem; vertical-align: -1px; }
/* 내 근무 목록: 날짜 | 시간 막대 */
.sh { display: grid; grid-template-columns: 3.1rem 1fr; gap: 0.9rem; align-items: center; padding: 0.85rem 0; border-bottom: 1px solid #F2F4F6; }
.sh:last-child { border-bottom: 0; padding-bottom: 0; } .sh:first-child { padding-top: 0; }
.sh .d { text-align: center; } .sh .d b { display: block; font-size: 1.35rem; font-weight: 750; color: #191F28; line-height: 1.2; font-variant-numeric: tabular-nums; } .sh .d span { font-size: max(11px, 0.8rem); color: #6B7684; }
.sh.now .d { background: #22304A; border-radius: 6px; padding: 0.35rem 0; } .sh.now .d b, .sh.now .d span { color: #fff; }
.sh .h { display: flex; justify-content: space-between; gap: 0.5rem; font-weight: 700; color: #191F28; font-variant-numeric: tabular-nums; } .sh .h span { color: #6B7684; font-weight: 500; font-size: 0.85rem; white-space: nowrap; }
.sh .tl { height: 0.55rem; border-radius: 99px; background: #F2F4F6; margin-top: 0.5rem; position: relative; } .sh .tl i { position: absolute; top: 0; bottom: 0; border-radius: 99px; background: #3182F6; } .sh .tl.e i { background: #90C2FF; }
/* 게시글 */
.post .who { display: flex; gap: 0.6rem; align-items: center; }
.av { width: 2.3rem; height: 2.3rem; border-radius: 6px; display: grid; place-items: center; font-weight: 700; font-size: 0.9rem; flex: none;
  background: #E9EEF5; color: #22304A; }
.av.o { background: #22304A; color: #FFFFFF; font-size: max(11px, 0.75rem); letter-spacing: 0.02em; }
.av.o.mi { font-size: 1.3rem; font-weight: 400; }
.av.g { background: #F2F4F6; color: #4E5968; }
.post .nm { font-weight: 650; color: #191F28; font-size: 0.9rem; }
.post .tm { font-size: max(11px, 0.74rem); color: #8B95A1; }
.post .ti { font-weight: 700; color: #191F28; font-size: 1.02rem; margin: 0.75rem 0 0.25rem; }
.post .bd { color: #4E5968; font-size: 0.9rem; line-height: 1.55; white-space: pre-wrap; }
.post .week { margin-top: 0.75rem; }
.post .mine { font-size: max(11px, 0.78rem); color: #6B7684; margin-top: 0.7rem; }
.mini { display: flex; gap: 0.6rem; align-items: center; padding: 0.6rem 0; border-bottom: 1px solid #F2F4F6; }
.mini:first-child { padding-top: 0; } .mini:last-child { border-bottom: 0; padding-bottom: 0; }
.mini .ti { font-weight: 650; color: #191F28; font-size: 0.9rem; }
.mini .tm { font-size: max(11px, 0.74rem); color: #8B95A1; }
/* 늘 고정되는 안내 */
.gd h3 { margin: 0; padding: 0 0 0.6rem; font-size: 1.12rem; font-weight: 750; color: #191F28; border-bottom: 1.5px solid #22304A; display: flex; justify-content: space-between; align-items: baseline; }
.gd h3 span { font-size: max(11px, 0.82rem); font-weight: 500; color: #6B7684; } .gd h3:not(:first-child) { margin-top: 1.7rem; }
.gd .row { display: grid; grid-template-columns: 1.5rem 1fr; gap: 0.5rem; align-items: center; height: 2.05rem; } .gd .row > b { font-size: 1.05rem; font-weight: 750; color: #22304A; text-align: center; }
.gd .lane { position: relative; height: 1.55rem; background: repeating-linear-gradient(90deg, #E5E8EB 0 1px, transparent 1px calc(100% / 12)); }
.gd .bar { position: absolute; top: 0; bottom: 0; right: calc(100% * 0.5 / 12); background: #DCE4EF; color: #22304A; border-radius: 3px; display: flex; align-items: center; justify-content: space-between; gap: 0.5rem; padding: 0 0.55rem; font-size: max(11.5px, 0.9rem); font-weight: 650; white-space: nowrap; font-variant-numeric: tabular-nums; }
.gd .me .bar { background: #3182F6; color: #fff; } .gd .bar em { font-style: normal; font-weight: 600; }
.gd .foot { margin: 0.5rem 0 0 2rem; color: #4E5968; font-size: max(12px, 0.9rem); line-height: 1.55; }
.gd dl { margin: 0 !important; padding: 0 !important; display: grid; grid-template-columns: 5rem 1fr; } .gd dt, .gd dd { margin: 0 !important; padding: 0.7rem 0 !important; border-bottom: 1px solid #E5E8EB; line-height: 1.5; font-size: 0.98rem; } .gd dt { color: #6B7684; font-weight: 600; } .gd dd { color: #191F28; } .gd dl > :nth-last-child(-n+2) { border-bottom: 0; padding-bottom: 0 !important; }
/* 채팅: 입력칸과 보내기가 한 몸이고 탭 막대 바로 위에 붙는다 */
.st-key-chatbar { position: fixed; left: 0; right: 0; bottom: calc(4.1rem + env(safe-area-inset-bottom)); z-index: 998; width: auto !important; background: #fff; padding: 0.6rem max(0.75rem, calc(50vw - 228px)); gap: 0.5rem !important; border-top: 1px solid #F2F4F6; }
.st-key-chatbar [data-testid="stChatInput"] > div { background: #F2F4F6; border: 0; border-radius: 10px; } .st-key-chatbar textarea { font-size: 16px !important; }
[data-testid="stMainBlockContainer"]:has(.st-key-chatbar) { padding-bottom: 12rem !important; }
.st-key-chatpage .talk .bb { background: #fff; } .st-key-chatpage .talk .me .bb { background: #3182F6; }
.st-key-chatbar button[kind="secondary"], .st-key-chatbar button[kind="primary"] { border-radius: 99px; min-height: 2.8rem; }
.hello { text-align: center; padding: 1.5rem 0 0.5rem; color: #4E5968; } .hello b { display: block; color: #191F28; font-size: 1.2rem; margin-bottom: 0.2rem; }
/* 신청 */
.req { display: flex; justify-content: space-between; align-items: center; padding: 0.65rem 0; border-bottom: 1px solid #F2F4F6; }
.req:first-child { padding-top: 0; }
.req:last-child { border-bottom: 0; padding-bottom: 0; }
.req .w { font-weight: 650; color: #191F28; }
.sh .chg { font-size: max(11px, 0.8rem); font-weight: 650; color: #1B64DA; margin-top: 0.35rem; }
.req .m { font-size: max(11px, 0.76rem); color: #8B95A1; margin-top: 0.1rem; }
.req .s { font-size: max(11px, 0.8rem); font-weight: 700; white-space: nowrap; margin-left: 0.5rem; border-radius: 6px; padding: 0.15rem 0.45rem; }
.req .s.wait { color: #E8590C; background: #FFF4E6; } .req .s.ok { color: #1B64DA; background: #E8F3FF; }
.req .s.no { color: #E03131; background: #FFF0F0; } .req .s.off { color: #8B95A1; background: #F2F4F6; }
/* 교육 카드 */
.st-key-educard { background: #FFFFFF; border-radius: 10px; padding: 1.1rem 1.2rem; }
.edu { display: flex; gap: 1rem; align-items: center; } .edu > div { flex: 1; min-width: 0; } .edu img { width: 7rem; height: 5.2rem; object-fit: cover; border-radius: 16px; flex: none; }
.edu .lb { font-size: 0.85rem; color: #6B7684; } .edu .big { font-size: 1.15rem; font-weight: 750; color: #191F28; line-height: 1.35; }
.edu .bar { height: 0.5rem; background: #F2F4F6; border-radius: 99px; margin-top: 0.6rem; overflow: hidden; } .edu .bar i { display: block; height: 100%; background: #3182F6; border-radius: 99px; }
.empty { color: #8B95A1; font-size: 0.88rem; text-align: center; padding: 0.6rem 0; }
.st-key-wknav button { min-height: 2.2rem; }
.st-key-wknav .lbl { text-align: center; font-weight: 700; color: #191F28; font-size: 0.98rem; }
.st-key-wknav .lbl span { display: block; font-size: max(11px, 0.74rem); font-weight: 500; color: #6B7684; }
</style>
"""

ICON = lambda name: f'<span class="mi">{name}</span>'


def _rows() -> pd.DataFrame:
    """내 화면의 스케줄: 원래 스케줄에 승인된 신청과 대체 근무를 합친 것."""
    return approved_shift.apply(sa._foh_rows(st.session_state.user.get("dept", "FOH")))


def _cell(x) -> tuple[str, str, str]:
    """(근무 코드 또는 '휴무', css, 시간 설명)."""
    code = str(x["원문"]).strip()
    kind = str(x["종류"])
    if kind == "휴무" or not code or code in ("/", "nan"):
        return "휴무", "off", ""
    if kind == team_plan.TRAINING:
        return code, "edu", f"{shift_time(code)} · 교육 동반"
    if kind not in team_plan.WORK:
        return kind, "off", ""
    return code, "", f"{shift_time(code)} · {float(x['근무시간']):g}시간"


def _my_shift(name: str, day) -> str:
    rows = _rows()
    if rows.empty or day > rows["date"].max():
        return "이 날짜의 스케줄은 아직 올라오지 않았어요."
    me = rows[(rows["이름"] == name) & (rows["date"] == day)]
    if me.empty:
        return "이 날짜에 내 스케줄 기록이 없어요."
    x = me.iloc[0]
    code, _cls, when = _cell(x)
    what = f"**{code}**" + (f" ({when})" if when else "") + (f" · {x['변경']}" if x["변경"] else "")
    if x.get("초안", False):
        return f"그날 내 근무(확정 전): {what}"
    return f"그날 내 스케줄: {what}"


def render(user: dict, on_logout):
    name = user["name"]
    st.html(APP_CSS)
    with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute", key="appbar"):
        st.html(f'<div class="app-bar"><div class="t">ORDO</div><div class="s">{escape(get_store())} · {escape(name)}님</div></div>', width="content")
        st.button("", icon=":material/logout:", on_click=on_logout, type="tertiary", help="로그아웃", key="staff_logout")
    unread = len(store_db.unread(store_db.STAFF, name))
    with st.container(key="staffnav"):
        tab = st.segmented_control("메뉴", list(NAV), default="홈" if "staff_nav" not in st.session_state else None, key="staff_nav", label_visibility="collapsed",
                                   format_func=lambda k: f"{NAV[k]} {k}") or "홈"
    if unread and tab != "채팅":
        st.html('<style>.st-key-staffnav button:nth-of-type(5) { position: relative; } .st-key-staffnav button:nth-of-type(5)::after '
                f'{{ content: "{min(unread, 99)}"; position: absolute; top: 0.15rem; left: calc(50% + 0.35rem); min-width: 1.15rem; height: 1.15rem; padding: 0 0.25rem; box-sizing: border-box; border-radius: 99px; background: #F04452; color: #fff; font-size: 0.7rem; font-weight: 700; display: grid; place-items: center; }}</style>')
    {"홈": _home, "스케줄": _schedule, "교육": guide_view.staff_tab, "소식": _board, "채팅": _chat, "신청": _requests_page}[tab](name)
    if tab != "채팅":
        _watch(name, unread)


@st.fragment(run_every=6)
def _watch(name: str, shown: int):
    """다른 탭을 보는 동안 새 채팅이 오면 화면을 다시 그려 알린다. 문제를 푸는 중에는 건드리지 않는다."""
    ss = st.session_state
    if len(store_db.unread(store_db.STAFF, name)) != shown and not any(ss.get(k) for k in ("g_open", "g_daily", "g_review")):
        st.rerun(scope="app")


def _go(tab: str, **state):
    st.session_state.staff_nav = tab
    for k, v in state.items():
        st.session_state[k] = v


def _initial(n: str) -> str:
    n = str(n).replace("(관리자)", "").strip()
    return n[-2:] if len(n) >= 3 else n[:1] if n else "?"


def _avatar(n: str, me: bool = False) -> str:
    if n == "ORDO":
        return '<div class="av o">OD</div>'
    if "관리자" in n:
        return '<div class="av o mi">storefront</div>'
    return f'<div class="av{"" if me or "관리자" in n else " g"}">{escape(_initial(n))}</div>'


# ---------------- 주간 띠 (홈·스케줄·소식에서 같이 씀) ----------------
WORKISH = list(team_plan.WORK) + [team_plan.TRAINING]


def _start_label(code: str) -> str:
    """주간 띠에 넣는 출근 시각: A20.5 → 9시, CS → 11:30."""
    h = _hours(code)
    return code if h is None else f"{int(h[0])}:30" if h[0] % 1 else f"{int(h[0])}시"


def _week_strip(me: pd.DataFrame, ws, today) -> str:
    cells = []
    for k in range(7):
        d = ws + timedelta(days=k)
        x = me[me["date"] == d]
        if x.empty:
            chip = '<span class="cd n">–</span>'
        else:
            code, cls, _ = _cell(x.iloc[0])
            css = {"off": "o", "edu": "e"}.get(cls, "w")
            chip = f'<span class="cd {css}">{escape(_start_label(code) if css != "o" else "휴무")}</span>'
        cells.append(f'<div class="dy{" now" if d == today else ""}"><div class="dw{" we" if k >= 5 else ""}">{DOW[k]}</div>'
                     f'<div class="dn">{d.day}</div>{chip}</div>')
    return '<div class="week">' + "".join(cells) + "</div>"


def _legend() -> str:
    return ('<div class="legend"><span><i style="background:#3182F6"></i>근무</span><span><i style="background:#E8F3FF"></i>교육 동반</span>'
            '<span><i style="background:#F2F4F6"></i>휴무</span></div>')


def _week_rows(rows: pd.DataFrame, ws) -> pd.DataFrame:
    return rows[(rows["date"] >= ws) & (rows["date"] <= ws + timedelta(days=6))]


# ---------------- 홈 ----------------
def _clock(h: float) -> str:
    """9.5 → '오전 9시 30분'."""
    half = " 30분" if h % 1 else ""
    h = int(h)
    return f"{'오전' if h < 12 else '오후'} {h if h <= 12 else h - 12}시{half}"


def _hours(code: str) -> tuple[float, float] | None:
    m = SHIFT_RX.match(str(code).strip().upper())
    return (START[m.group(1)] + (0.5 if m.group(2) else 0), float(m.group(3) or 20.5)) if m else None


def _countdown(today, start: float, end: float) -> str:
    """출근·퇴근까지 남은 시간. 화면의 오늘이 실제 오늘이 아니면 적지 않는다."""
    now = datetime.now(store_db.KST)
    if now.date() != today:
        return ""
    h = now.hour + now.minute / 60
    left = lambda t: (f"{int(t)}시간 " if t >= 1 else "") + f"{round(t % 1 * 60)}분"
    return f"출근까지 {left(start - h)}" if h < start else f"퇴근까지 {left(end - h)}" if h < end else "오늘도 수고했어요"


def _hero(name: str, me: pd.DataFrame, today):
    first = name[1:] if len(name) == 3 else name
    t = me[me["date"] == today]
    cell = _cell(t.iloc[0]) if len(t) else ("", "off", "")
    hello = f"{first}님, {today.month}월 {today.day}일 {DOW[today.weekday()]}요일"
    tag = " · 확정 전" if len(t) and t.iloc[0].get("초안", False) else ""
    hrs = _hours(cell[0])
    if cell[1] != "off" and hrs:
        cnt = _countdown(today, *hrs)
        what = "지금 근무 중이에요" if cnt.startswith("퇴근") else cnt if cnt.startswith("오늘도") else f"{_clock(hrs[0])} 출근이에요"
        cnt = "" if cnt == what else cnt
        st.html(f'<div class="hero"><div class="hi">{escape(hello)}</div><div class="what">{what}</div>'
                f'<div class="when">{_clock(hrs[0])} ~ {_clock(hrs[1])}<br>근무 코드 {escape(cell[0])}{tag}{"<br>" + escape(t.iloc[0]["변경"]) if t.iloc[0]["변경"] else ""}{"<br>선배와 함께하는 교육 근무" if cell[1] == "edu" else ""}</div>'
                + (f'<div class="cnt">{cnt}</div>' if cnt else "") + f'<img alt="" src="{guide_art.figure("edu" if cell[1] == "edu" else "work")}"></div>')
        return
    nxt = me[(me["date"] > today) & me["종류"].isin(WORKISH)].head(1)
    if len(nxt):
        d, h = nxt.iloc[0]["date"], _hours(nxt.iloc[0]["원문"])
        n = (d - today).days
        when = f"다음 출근은 {'내일' if n == 1 else f'{n}일 뒤'}<br>{d.month}월 {d.day}일({DOW[d.weekday()]}){' ' + _clock(h[0]) if h else ''}"
    else:
        when = "다음 근무가 올라오면 알려 드릴게요"
    st.html(f'<div class="hero off"><div class="hi">{escape(hello)}</div><div class="what">오늘은 푹 쉬는 날이에요</div><div class="when">{when}</div><img alt="" src="{guide_art.figure("off")}"></div>')


def _home(name: str):
    today = get_today()
    rows = _rows()
    me = rows[rows["이름"] == name].sort_values("date")
    st.html(guide_view.EDU_CSS)
    _hero(name, me, today)

    new = store_db.unread(store_db.STAFF, name)
    if new:
        m = new[-1]
        with st.container(key="newchat", horizontal=True, vertical_alignment="center"):
            st.html(f'<div class="nchat"><span class="mi">forum</span><div><b>{escape(m["name"])} 새 채팅 {len(new)}개</b><span class="b">{escape(m["body"])}</span></div></div>', width="stretch")
            st.button("보기", key="home_chat", type="primary", on_click=_go, args=("채팅",))

    guide_view.daily_card(name, "home_daily", go=_start_daily)

    ws = monday(today)
    wk = _week_rows(me, ws)
    on = wk[wk["종류"].isin(WORKISH)]
    st.html(f'<div class="sec-t">이번 주 내 근무<span>{len(on)}일 · {on["근무시간"].sum():g}시간</span></div>')
    st.html('<div class="card">' + _week_strip(me, ws, today) + "</div>")
    st.button("시간까지 자세히 보기 ›", width="stretch", type="tertiary", on_click=_go, args=("스케줄",), kwargs={"staff_ws": ws}, key="home_sched")

    _edu_card(name)

    mine = [r for r in store_db.requests(name=name) if r["status"] == store_db.PENDING]
    if mine:
        st.html('<div class="sec-t">답을 기다리는 신청<span>' + f"{len(mine)}건</span></div>")
        st.html('<div class="card">' + "".join(
            f'<div class="req"><div class="w">{r["day"]:%m/%d}({DOW[r["day"].weekday()]}) {escape(r["kind"])}</div>'
            f'<div class="s wait">대기</div></div>' for r in mine[:3]) + "</div>")

    n = next(iter(notice_feed.all_notices(1)), None)
    st.html('<div class="sec-t">소식</div>')
    if n:
        st.html(f'<div class="card"><div class="mini">{_avatar(n["author"])}<div><div class="ti">{escape(n["title"])}</div><div class="tm">{escape(n["body"].splitlines()[0] if n["body"] else "")}</div></div></div></div>')
    st.button("근무 코드·준비물까지 보기 ›", width="stretch", type="tertiary", on_click=_go, args=("소식",), key="home_board")


def _start_daily():
    guide_view.open_daily()
    _go("교육")


def _edu_card(name: str):
    b = G.bank()
    stt = store_db.load_guide(name)
    if stt is None and name not in team_plan.trainees():
        return
    stt = stt or G.new_state(b)
    view = G.current(b, stt)
    if view["kind"] == "done":
        return
    total = len(b.concepts)
    done = sum(1 for v in stt["status"].values() if v in G.PASSED)
    title = guide_view._topic(b, view)[0]
    st.html('<div class="sec-t">신입 교육<span>' + f"{done}/{total}개</span></div>")
    with st.container(key="educard"):
        c = view.get("concept")
        pic = guide_art.picture(c) if c and not view.get("mock") else guide_art.scene("serve")
        st.html(f'<div class="edu"><img alt="" src="{pic}"><div><div class="lb">다음에 배울 것</div><div class="big">{escape(title)}</div><div class="bar"><i style="width:{round(done / total * 100)}%"></i></div></div></div>')
        st.button("이어서 배우기", width="stretch", on_click=_go, args=("교육",), kwargs={"g_open": True}, key="home_edu")


def _when(n: dict) -> str:
    if n["kind"] == "schedule":
        return "확정 전" if n.get("draft") else "확정"
    return str(n["created_at"])[5:16].replace("-", "/")


# ---------------- 스케줄 (1주 단위) ----------------
def _shift_ws(delta: int, lo, hi):
    ws = st.session_state.get("staff_ws") or monday(get_today())
    st.session_state.staff_ws = min(max(ws + timedelta(weeks=delta), lo), hi)


def _schedule(name: str):
    today = get_today()
    rows = _rows()
    lo, hi = monday(rows["date"].min()), monday(rows["date"].max())
    ws = st.session_state.get("staff_ws") or min(monday(today), hi)
    wk = _week_rows(rows, ws)
    draft = bool(wk["초안"].astype(bool).any()) if len(wk) else False
    with st.container(horizontal=True, vertical_alignment="center", key="wknav"):
        st.button("", icon=":material/chevron_left:", on_click=_shift_ws, args=(-1, lo, hi), disabled=ws <= lo, key="wk_prev", help="지난주")
        state = "확정 전" if draft else ("이번 주" if ws == monday(today) else "확정 스케줄")
        st.html(f'<div class="lbl">{week_label(ws)}<span>{state}</span></div>')
        st.button("", icon=":material/chevron_right:", on_click=_shift_ws, args=(1, lo, hi), disabled=ws >= hi, key="wk_next", help="다음 주")
    me = wk[wk["이름"] == name].sort_values("date")
    on = me[me["종류"].isin(WORKISH)]
    st.html(f'<div class="sec-t">내 근무<span>{len(on)}일 · {on["근무시간"].sum():g}시간</span></div>')
    if me.empty:
        st.html('<div class="card"><div class="empty">이 주 스케줄에 내 이름이 없어요.</div></div>')
        return
    st.html('<div class="card">' + _week_strip(me, ws, today) + _legend() + "</div>")
    changed = me[(me["변경"] != "") & ~me["종류"].isin(WORKISH)]
    if len(changed):
        st.html('<div class="chk">' + "".join(f'<span>{x["date"]:%m/%d}({DOW[x["date"].weekday()]}) {escape(x["변경"])}</span>' for _, x in changed.iterrows()) + "</div>")
    if len(on):
        st.html('<div class="card">' + "".join(_shift_line(x, today) for _, x in on.iterrows()) + "</div>")
    st.button("이 주에 쉬고 싶은 날이 있어요", icon=":material/edit_calendar:", width="stretch", on_click=_go, args=("신청",), key="sched_req",
              kwargs={"staff_day": max(ws, min(today + timedelta(days=1), ws + timedelta(days=6)))} if ws + timedelta(days=6) >= today and ws <= today + timedelta(days=AHEAD_DAYS - 7) else {})
    st.caption(N.DEADLINE)


def _shift_line(x, today) -> str:
    """근무 하루: 날짜와 시간 막대 (오전 9시~오후 9시)."""
    code, cls, when = _cell(x)
    h = _hours(code)
    bar = f'<div class="tl{" e" if cls == "edu" else ""}"><i style="left:{max(0, (h[0] - 9) / 12 * 100):.0f}%;right:{max(0, (21 - h[1]) / 12 * 100):.0f}%"></i></div>' if h else ""
    side = "교육" if cls == "edu" else f"{float(x['근무시간']):g}시간"
    time = f"{_clock(h[0])} ~ {_clock(h[1])}" if h else code
    note = f'<div class="chg">{escape(x["변경"])}</div>' if x["변경"] else ""
    return (f'<div class="sh{" now" if x["date"] == today else ""}"><div class="d"><span>{DOW[x["date"].weekday()]}</span><b>{x["date"].day}</b></div>'
            f'<div><div class="h">{escape(time)}<span>{escape(code)} · {side}</span></div>{bar}{note}</div></div>')


# ---------------- 소식 (게시판) ----------------
def _pinned(mine: dict[str, list[str]]) -> str:
    """매번 같은 안내: 근무 코드(오전 9시~오후 9시 시간표), 쉬는 시간, 첫 출근 준비. mine = 이번 주 내 근무 {코드: [요일]}."""
    rows = "".join(f'<div class="row{" me" if c in mine else ""}"><b>{c}</b><div class="lane"><div class="bar" style="left:{(h - 9) / 12 * 100:.2f}%"><span>{h}시</span>'
                   + (f'<em>{"·".join(mine[c])}</em>' if c in mine else "") + "</div></div></div>" for c, h in N.CODES)
    words = lambda xs: escape(", ".join(xs))
    return (f'<div class="card gd"><h3>근무 코드<span>{"파란 줄이 이번 주 내 근무" if mine else "출근 시각"}</span></h3><div style="margin-top:.7rem">{rows}</div>'
            f'<div class="foot">막대가 시작하는 곳이 출근 시각이에요.<br>S가 붙으면 30분 늦게 나와요. CS는 11시 30분.</div>'
            f'<h3>쉬는 시간</h3><dl><dt>평일</dt><dd>2시간</dd><dt>주말·공휴일</dt><dd>1시간</dd></dl>'
            f'<h3>첫 출근 준비</h3><dl><dt>서류</dt><dd>{words(N.PAPERS)}</dd><dt>복장</dt><dd>{words(N.CLOTHES)}</dd><dt>시간</dt><dd>스케줄을 확인하고 10분 일찍 와 주세요</dd></dl></div>')


def _board(name: str):
    rows = _rows()
    me_all = rows[rows["이름"] == name]
    today = get_today()
    wk = _week_rows(me_all, monday(today))
    mine = {}
    for _, x in wk[wk["종류"].isin(WORKISH)].iterrows():
        mine.setdefault(str(x["원문"]).strip()[:1].upper(), []).append(DOW[x["date"].weekday()])
    st.html(_pinned(mine))
    for n in notice_feed.all_notices(20):
        tag = '<span class="tag">고정</span>' if n["pinned"] else ('<span class="tag gray">확정 전</span>' if n.get("draft") else "")
        extra = ""
        if n["kind"] == "schedule":
            me = _week_rows(me_all, n["ws"])
            on = me[me["종류"].isin(WORKISH)]
            extra = _week_strip(me, n["ws"], today) + f'<div class="mine">내 근무 {len(on)}일 · {on["근무시간"].sum():g}시간</div>'
        st.html(f'<div class="card post"><div class="who">{_avatar(n["author"])}<div><div class="nm">{escape(n["author"])}{tag}</div>'
                f'<div class="tm">{escape(n["title"]) if n["kind"] == "schedule" else _when(n)}</div></div></div>'
                + (f'<div class="ti">{escape(n["title"])}</div>' if n["kind"] != "schedule" else "")
                + (f'<div class="bd" style="margin-top:.7rem">{escape(n["body"])}</div>' if n["body"] else "") + extra + "</div>")


# ---------------- 채팅 (관리자와 1:1) ----------------
FIRST_ASK = ("보건증은 언제까지 내면 되나요?", "첫 출근 날 뭐 챙겨가야 하나요?")


def _say(name: str, text: str):
    store_db.post(name, text)


def _chat(name: str):
    st.html(TALK_CSS)
    with st.container(key="chatpage"):
        st.html(f'<div class="sec-t" style="margin-top:.2rem">{store_db.MANAGER}<span>나와 관리자만 볼 수 있어요</span></div>')
        _chat_feed(name)


@st.fragment(run_every=4)
def _chat_feed(name: str):
    store_db.mark_read(name, store_db.STAFF)
    rows = store_db.chat(120, name)
    if rows:
        st.html(bubbles(rows, store_db.STAFF))
    else:
        st.html('<div class="hello"><b>무엇이든 물어보세요</b>스케줄, 준비물, 일하다 궁금한 점 모두 좋아요</div>')
    with st.container(key="chatbar"):
        if not rows:
            for i, q in enumerate(FIRST_ASK):
                st.button(q, key=f"chat_first_{i}", width="stretch", on_click=_say, args=(name, q))
        elif rows[-1]["kind"] == "ask":                 # 근무를 부탁받았을 때는 버튼 하나로 답한다
            with st.container(horizontal=True):
                st.button("가능해요", key="ask_yes", type="primary", width="stretch", on_click=_say, args=(name, "네, 가능해요"))
                st.button("어려워요", key="ask_no", width="stretch", on_click=_say, args=(name, "죄송하지만 어려워요"))
        text = st.chat_input("메시지 보내기", key="staff_chat", max_chars=300)
        if text:
            _say(name, text)
            notify.rerun_part()
    st.html(f"<script>/* {rows[-1]['id'] if rows else 0} */ (() => {{ const m = document.querySelector('[data-testid=\"stMain\"]'); m && m.scrollTo(0, m.scrollHeight) }})()</script>", unsafe_allow_javascript=True)


# ---------------- 신청 ----------------
def _requests_page(name: str):
    sub = st.segmented_control("보기", ["신청하기", "내 신청", "근무 가능"], default="신청하기", key="staff_req_sub",
                               label_visibility="collapsed", width="stretch") or "신청하기"
    if sub == "신청하기":
        _new_request(name)
    elif sub == "내 신청":
        _my_requests(name)
    else:
        _availability(name)


def _new_request(name: str):
    today = get_today()
    day = st.date_input("날짜", value=today + timedelta(days=1), min_value=today - timedelta(days=AHEAD_DAYS),
                        max_value=today + timedelta(days=AHEAD_DAYS), key="staff_day")
    st.caption(_my_shift(name, day))
    kind = st.segmented_control("종류", sa.REQUEST_KINDS, default=sa.REQUEST_KINDS[0], key="staff_kind", width="stretch") or sa.REQUEST_KINDS[0]
    cut = st.number_input("줄일 시간", 0.5, 8.0, 2.0, 0.5, key="staff_cut") if kind == "단축" else 0.0
    note = st.text_input("사유 (선택)", max_chars=100, key="staff_note")
    if st.button("신청 보내기", type="primary", icon=":material/send:", width="stretch", key="staff_send"):
        if store_db.add_request(name, day, kind, cut, note):
            st.success("신청을 보냈어요. 관리자가 승인하면 채팅으로 알려 드려요.")
        else:
            st.warning("그 날짜에는 이미 대기 중이거나 승인된 신청이 있어요.")


def _availability(name: str):
    """다음 달 배치안에 반영할 근무 가능 시간: 못 나오는 날 · 더 나올 수 있는 날."""
    ym = team_plan.draft_month()
    days = team_plan._days(ym)
    label = lambda d: f"{d:%m/%d}({DOW[d.weekday()]})"
    mine = store_db.availability(ym, name).get(name, {})
    st.caption(f"{ym} 근무표는 아직 확정 전이에요. 여기서 낸 날짜를 반영해 ORDO가 배치안을 짜고, 확정은 관리자가 해요.")
    with st.form("staff_avail"):
        unable = st.multiselect("못 나오는 날", days, default=[d for d, s in mine.items() if s == "불가"], format_func=label, key="avail_unable")
        extra = st.multiselect("더 나올 수 있는 날", days, default=[d for d, s in mine.items() if s == "가능"], format_func=label, key="avail_extra")
        if st.form_submit_button("제출", type="primary", icon=":material/send:", width="stretch"):
            store_db.set_availability(name, ym, unable, [d for d in extra if d not in unable])
            st.success("제출했어요. 다시 내면 이번 달 제출이 새로 바뀌어요.")
    if name in team_plan.trainees():
        st.info("신입 교육(Guide)을 마치기 전에는 혼자 근무하지 않도록 선배와 함께하는 교육 근무로만 배치돼요.", icon=":material/school:")


@st.fragment(run_every=5)
def _my_requests(name: str):
    rows = store_db.requests(name=name)
    if not rows:
        st.html('<div class="card"><div class="empty">아직 신청한 내역이 없어요.</div></div>')
        return
    st.html('<div class="card">' + "".join(
        f'<div class="req"><div><div class="w">{r["day"]:%m/%d}({DOW[r["day"].weekday()]}) {escape(r["kind"])}'
        + (f" {r['cut_hours']:g}시간" if r["kind"] == "단축" else "") + "</div>"
        + f'<div class="m">{r["created_at"]} 신청' + (f" · {r['decided_at']} 처리" if r["decided_at"] else "")
        + (f" · {escape(r['note'])}" if r["note"] else "") + "</div></div>"
        + f'<div class="s {STATUS_CLASS[r["status"]]}">{r["status"]}</div></div>' for r in rows) + "</div>")
    for r in rows:
        if r["status"] == store_db.PENDING:
            st.button(f"{r['day']:%m/%d} {r['kind']} 신청 취소", key=f"staff_cancel_{r['id']}", on_click=store_db.cancel,
                      args=(r["id"], name), width="stretch")
