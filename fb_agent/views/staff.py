"""직원 휴대폰 화면 (앱 구조): 아래 탭 = 홈 · 스케줄 · 소식 · 채팅 · 신청. 교육은 홈의 교육 카드에서 들어간다.

매장에서 밴드로 하던 일을 한곳에 모았다. 공지와 주간 스케줄은 '소식'에 게시글로 올라오고(채팅과 분리),
근무 신청을 보내면 채팅방에 자동으로 알림이 올라가며 관리자가 승인·반려하면 그 결과도 올라간다.
스케줄은 매장이 올리는 단위대로 1주일(월~일)씩 본다. 매출·인건비 같은 관리자 정보는 보여 주지 않는다.
"""
from datetime import timedelta
from html import escape

import pandas as pd
import streamlit as st

import guide as G
import notice_feed
import staffing_agent as sa
import store_db
import team_plan
from notice_feed import monday, week_label
from state import get_store, get_today
from views import guide as guide_view
from views.hr import shift_time

STATUS_CLASS = {store_db.PENDING: "wait", store_db.APPROVED: "ok", store_db.REJECTED: "no", store_db.CANCELED: "off"}
AHEAD_DAYS = 62
DOW = "월화수목금토일"
NAV = {"홈": ":material/home:", "스케줄": ":material/calendar_view_week:", "소식": ":material/campaign:",
       "채팅": ":material/forum:", "신청": ":material/edit_calendar:"}

APP_CSS = """
<style>
/* 직원 앱: 폭을 휴대폰 한 장으로 묶고, 아래에 탭 막대를 고정한다 */
[data-testid="stMainBlockContainer"] { max-width: 480px !important; padding: 0.75rem 1rem 6.5rem !important; }
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] { gap: 0.65rem; }
[data-testid="stHeader"], [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] { display: none !important; }
.app-bar .t { font-size: 1.15rem; font-weight: 750; color: #191F28; letter-spacing: -0.01em; }
.app-bar .s { font-size: 0.82rem; color: #6B7684; margin-top: 0.1rem; }
.st-key-staffnav { position: fixed; left: 0; right: 0; bottom: 0; z-index: 999; background: #FFFFFF; border-top: 1px solid #E5E8EB;
  padding: 0.35rem max(0.5rem, calc(50vw - 240px)) calc(0.35rem + env(safe-area-inset-bottom)); }
.st-key-staffnav [data-testid="stElementContainer"], .st-key-staffnav [data-testid="stLayoutWrapper"], .st-key-staffnav [data-testid="stButtonGroup"],
.st-key-staffnav [role="radiogroup"] { width: 100% !important; max-width: none !important; }
.st-key-staffnav [role="radiogroup"] { display: grid !important; grid-template-columns: repeat(5, 1fr); gap: 0; }
.st-key-staffnav button p { white-space: nowrap; overflow: visible !important; text-overflow: clip !important; }
.st-key-staffnav button { border: 0 !important; background: transparent !important; box-shadow: none !important; width: 100%;
  min-height: 3.3rem; padding: 0.25rem 0 !important; color: #8B95A1 !important; border-radius: 10px !important; }
.st-key-staffnav button span[data-has-shortcut] { display: flex !important; flex-direction: column !important; align-items: center; gap: 0.15rem; }
.st-key-staffnav button [data-testid="stIconMaterial"] { font-size: 1.5rem !important; }
.st-key-staffnav button p { font-size: 0.72rem !important; margin: 0; }
.st-key-staffnav button[aria-checked="true"] { color: #1B64DA !important; }
.st-key-staffnav button[aria-checked="true"] p { font-weight: 700; }
.card { background: #FFFFFF; border: 1px solid #E5E8EB; border-radius: 14px; padding: 1rem 1.05rem; }
.card .lb { font-size: 0.8rem; color: #6B7684; }
.card .big { font-size: 1.45rem; font-weight: 750; color: #191F28; margin-top: 0.15rem; font-variant-numeric: tabular-nums; }
.card .sub { font-size: 0.85rem; color: #4E5968; margin-top: 0.15rem; }
.tag { display: inline-block; font-size: 0.72rem; font-weight: 650; color: #1B64DA; background: #E8F3FF; border-radius: 6px; padding: 0.05rem 0.4rem; margin-left: 0.35rem; vertical-align: 2px; }
.tag.gray { color: #4E5968; background: #F2F4F6; }
.sec-t { display: flex; justify-content: space-between; align-items: baseline; font-size: 1rem; font-weight: 700; color: #191F28; margin: 0.6rem 0 -0.35rem; }
.sec-t span { font-weight: 500; color: #6B7684; font-size: 0.82rem; }
/* 오늘 카드 */
.today { display: flex; gap: 0.9rem; align-items: center; }
.today .ic { width: 3rem; height: 3rem; border-radius: 12px; display: grid; place-items: center; background: #E8F3FF; color: #1B64DA;
  font-family: "Material Symbols Rounded"; font-size: 1.7rem; flex: none; }
.today .ic.off { background: #F2F4F6; color: #8B95A1; }
.today .hi { font-size: 0.82rem; color: #6B7684; }
.today .what { font-size: 1.3rem; font-weight: 750; color: #191F28; margin-top: 0.1rem; font-variant-numeric: tabular-nums; }
.today .when { font-size: 0.85rem; color: #4E5968; margin-top: 0.1rem; }
/* 1주 띠: 7칸 */
.week { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 0.25rem; }
.week .dy { text-align: center; border-radius: 12px; padding: 0.45rem 0 0.5rem; border: 1.5px solid transparent; }
.week .dy.now { border-color: #3182F6; }
.week .dw { font-size: 0.72rem; color: #8B95A1; }
.week .dw.we { color: #1B64DA; }
.week .dn { font-size: 1rem; font-weight: 700; color: #191F28; margin: 0.05rem 0 0.3rem; font-variant-numeric: tabular-nums; }
.week .cd { display: block; margin: 0 0.1rem; overflow: hidden; white-space: nowrap; font-size: 0.64rem; font-weight: 700; border-radius: 6px; padding: 0.2rem 0.15rem; line-height: 1.1; }
.week .cd.w { background: #3182F6; color: #FFFFFF; }
.week .cd.e { background: #E8F3FF; color: #1B64DA; }
.week .cd.o { background: #F2F4F6; color: #B0B8C1; font-weight: 500; }
.week .cd.n { color: #D1D6DB; }
.legend { display: flex; gap: 0.8rem; font-size: 0.74rem; color: #6B7684; margin-top: 0.6rem; }
.legend i { display: inline-block; width: 0.6rem; height: 0.6rem; border-radius: 3px; margin-right: 0.25rem; vertical-align: -1px; }
/* 내 근무 목록 */
.shift-row { display: grid; grid-template-columns: 4.2rem 1fr auto; align-items: center; padding: 0.6rem 0; border-bottom: 1px solid #F2F4F6; font-variant-numeric: tabular-nums; }
.shift-row:last-child { border-bottom: 0; padding-bottom: 0; }
.shift-row:first-child { padding-top: 0; }
.shift-row .d { color: #4E5968; font-size: 0.88rem; }
.shift-row .c { font-weight: 700; color: #191F28; }
.shift-row .c.edu { color: #1B64DA; }
.shift-row .h { color: #6B7684; font-size: 0.8rem; }
/* 게시글 */
.post .who { display: flex; gap: 0.6rem; align-items: center; }
.av { width: 2.3rem; height: 2.3rem; border-radius: 50%; display: grid; place-items: center; font-weight: 700; font-size: 0.9rem; flex: none;
  background: #E8F3FF; color: #1B64DA; }
.av.o { background: #3182F6; color: #FFFFFF; font-size: 0.75rem; letter-spacing: 0.02em; }
.av.g { background: #F2F4F6; color: #4E5968; }
.post .nm { font-weight: 650; color: #191F28; font-size: 0.9rem; }
.post .tm { font-size: 0.74rem; color: #8B95A1; }
.post .ti { font-weight: 700; color: #191F28; font-size: 1.02rem; margin: 0.75rem 0 0.25rem; }
.post .bd { color: #4E5968; font-size: 0.9rem; line-height: 1.55; white-space: pre-wrap; }
.post .week { margin-top: 0.75rem; }
.post .mine { font-size: 0.78rem; color: #6B7684; margin-top: 0.7rem; }
.mini { display: flex; gap: 0.6rem; align-items: center; padding: 0.6rem 0; border-bottom: 1px solid #F2F4F6; }
.mini:first-child { padding-top: 0; } .mini:last-child { border-bottom: 0; padding-bottom: 0; }
.mini .ti { font-weight: 650; color: #191F28; font-size: 0.9rem; }
.mini .tm { font-size: 0.74rem; color: #8B95A1; }
/* 채팅 */
.chat { display: flex; flex-direction: column; gap: 0.55rem; }
.msg { display: flex; gap: 0.45rem; max-width: 86%; }
.msg .av { width: 2rem; height: 2rem; font-size: 0.8rem; }
.msg .n { font-size: 0.74rem; color: #6B7684; margin: 0 0 0.15rem 0.2rem; }
.msg .bb { background: #FFFFFF; border: 1px solid #E5E8EB; border-radius: 4px 14px 14px 14px; padding: 0.5rem 0.75rem; color: #191F28; font-size: 0.92rem; line-height: 1.45; white-space: pre-wrap; }
.msg .t { font-size: 0.68rem; color: #B0B8C1; margin: 0.15rem 0.2rem 0; }
.msg.me { align-self: flex-end; }
.msg.me .bb { background: #3182F6; border-color: #3182F6; color: #FFFFFF; border-radius: 14px 4px 14px 14px; }
.msg.me .t { text-align: right; }
.sys { align-self: center; display: flex; gap: 0.35rem; align-items: center; font-size: 0.78rem; color: #4E5968; background: #FFFFFF;
  border: 1px solid #E5E8EB; border-radius: 999px; padding: 0.3rem 0.8rem; max-width: 94%; }
.sys .mi { font-family: "Material Symbols Rounded"; font-size: 1rem; color: #3182F6; }
.sys b { color: #191F28; }
.day-sep { align-self: center; font-size: 0.72rem; color: #8B95A1; margin: 0.3rem 0; }
/* 신청 */
.req { display: flex; justify-content: space-between; align-items: center; padding: 0.65rem 0; border-bottom: 1px solid #F2F4F6; }
.req:first-child { padding-top: 0; }
.req:last-child { border-bottom: 0; padding-bottom: 0; }
.req .w { font-weight: 650; color: #191F28; }
.req .m { font-size: 0.76rem; color: #8B95A1; margin-top: 0.1rem; }
.req .s { font-size: 0.8rem; font-weight: 700; white-space: nowrap; margin-left: 0.5rem; border-radius: 6px; padding: 0.15rem 0.45rem; }
.req .s.wait { color: #E8590C; background: #FFF4E6; } .req .s.ok { color: #1B64DA; background: #E8F3FF; }
.req .s.no { color: #E03131; background: #FFF0F0; } .req .s.off { color: #8B95A1; background: #F2F4F6; }
/* 같이 일하는 사람 */
.mates { display: grid; grid-template-columns: repeat(auto-fill, minmax(6.4rem, 1fr)); gap: 0.5rem; }
.mate { display: flex; gap: 0.45rem; align-items: center; }
.mate .av { width: 2rem; height: 2rem; font-size: 0.8rem; }
.mate .nm { font-size: 0.85rem; color: #191F28; font-weight: 600; line-height: 1.2; }
.mate .cd { font-size: 0.72rem; color: #6B7684; }
.mate.me .av { background: #3182F6; color: #FFFFFF; }
/* 교육 카드 */
.st-key-educard { background: #FFFFFF; border: 1px solid #E5E8EB; border-radius: 14px; padding: 1rem 1.05rem; }
.edu .lb { font-size: 0.8rem; color: #6B7684; } .edu .big { font-size: 1.45rem; font-weight: 750; color: #191F28; margin-top: 0.15rem; }
.edu .sub { font-size: 0.85rem; color: #4E5968; }
.edu .bar { height: 0.45rem; background: #F2F4F6; border-radius: 999px; margin-top: 0.6rem; overflow: hidden; }
.edu .bar i { display: block; height: 100%; background: #3182F6; border-radius: 999px; }
.empty { color: #8B95A1; font-size: 0.88rem; text-align: center; padding: 0.6rem 0; }
.st-key-wknav button { min-height: 2.2rem; }
[class*="st-key-mates_"] [data-testid="stElementContainer"], [class*="st-key-mates_"] [data-testid="stButtonGroup"], [class*="st-key-mates_"] [role="radiogroup"] { width: 100% !important; }
[class*="st-key-mates_"] [role="radiogroup"] { display: grid !important; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 0.25rem; }
[class*="st-key-mates_"] button { min-height: 2.4rem; padding: 0 !important; border-radius: 10px !important; }
[class*="st-key-mates_"] button p { font-size: 0.8rem !important; white-space: nowrap; }
.st-key-wknav .lbl { text-align: center; font-weight: 700; color: #191F28; font-size: 0.98rem; }
.st-key-wknav .lbl span { display: block; font-size: 0.74rem; font-weight: 500; color: #6B7684; }
</style>
"""

ICON = lambda name: f'<span class="mi">{name}</span>'


def _rows() -> pd.DataFrame:
    return sa._foh_rows(st.session_state.user.get("dept", "FOH"))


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
    what = f"**{code}**" + (f" ({when})" if when else "")
    if x.get("초안", False):
        return f"그날 내 근무(ORDO 배치안·확정 전): {what}"
    return f"그날 내 스케줄: {what}"


def render(user: dict, on_logout):
    name = user["name"]
    st.html(APP_CSS)
    with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
        st.html(f'<div class="app-bar"><div class="t">ORDO</div><div class="s">{escape(get_store())} · {escape(name)}님</div></div>', width="content")
        st.button("", icon=":material/logout:", on_click=on_logout, type="tertiary", help="로그아웃", key="staff_logout")
    with st.container(key="staffnav"):
        tab = st.segmented_control("메뉴", list(NAV), default="홈", key="staff_nav", label_visibility="collapsed",
                                   format_func=lambda k: f"{NAV[k]} {k}", on_change=_close_open) or "홈"
    if st.session_state.get("staff_open") == "교육":            # 홈의 교육 카드에서 들어온 화면
        st.button("홈으로", icon=":material/arrow_back:", type="tertiary", on_click=_close_open, key="edu_back")
        return guide_view.staff_tab(name)
    {"홈": _home, "스케줄": _schedule, "소식": _board, "채팅": _chat, "신청": _requests_page}[tab](name)


def _go(tab: str, **state):
    st.session_state.staff_nav = tab
    st.session_state.staff_open = None
    for k, v in state.items():
        st.session_state[k] = v


def _open(page: str):
    st.session_state.staff_open = page


def _close_open():
    st.session_state.staff_open = None


def _initial(n: str) -> str:
    n = str(n).replace("(관리자)", "").strip()
    return n[-2:] if len(n) >= 3 else n[:1] if n else "?"


def _avatar(n: str, me: bool = False) -> str:
    if n == "ORDO":
        return '<div class="av o">OD</div>'
    return f'<div class="av{"" if me or "관리자" in n else " g"}">{escape(_initial(n))}</div>'


# ---------------- 주간 띠 (홈·스케줄·소식에서 같이 씀) ----------------
WORKISH = list(team_plan.WORK) + [team_plan.TRAINING]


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
            chip = f'<span class="cd {css}">{escape(code if css != "o" else "휴무")}</span>'
        cells.append(f'<div class="dy{" now" if d == today else ""}"><div class="dw{" we" if k >= 5 else ""}">{DOW[k]}</div>'
                     f'<div class="dn">{d.day}</div>{chip}</div>')
    return '<div class="week">' + "".join(cells) + "</div>"


def _legend() -> str:
    return ('<div class="legend"><span><i style="background:#3182F6"></i>근무</span><span><i style="background:#E8F3FF"></i>교육 동반</span>'
            '<span><i style="background:#F2F4F6"></i>휴무</span></div>')


def _week_rows(rows: pd.DataFrame, ws) -> pd.DataFrame:
    return rows[(rows["date"] >= ws) & (rows["date"] <= ws + timedelta(days=6))]


# ---------------- 홈 ----------------
def _home(name: str):
    today = get_today()
    rows = _rows()
    me = rows[rows["이름"] == name].sort_values("date")
    t = me[me["date"] == today]
    first = name[1:] if len(name) == 3 else name
    if len(t) and _cell(t.iloc[0])[1] != "off":
        code, cls, when = _cell(t.iloc[0])
        ic, what = ("school" if cls == "edu" else "work"), f"오늘 {code} 근무"
    else:
        nxt = me[(me["date"] > today) & me["종류"].isin(WORKISH)].head(1)
        ic, cls = "bedtime", "off"
        what = "오늘은 쉬는 날이에요"
        when = (f"다음 근무 {nxt.iloc[0]['date']:%m/%d}({DOW[nxt.iloc[0]['date'].weekday()]}) {_cell(nxt.iloc[0])[0]}" if len(nxt)
                else "올라온 스케줄에 다음 근무가 아직 없어요")
    draft = '<span class="tag">배치안</span>' if len(t) and t.iloc[0].get("초안", False) else ""
    st.html(f'<div class="card today"><div class="ic{" off" if cls == "off" else ""}">{ic}</div><div>'
            f'<div class="hi">{first}님, {today:%m월 %d일}({DOW[today.weekday()]}){draft}</div>'
            f'<div class="what">{escape(what)}</div><div class="when">{escape(when)}</div></div></div>')

    ws = monday(today)
    wk = _week_rows(me, ws)
    on = wk[wk["종류"].isin(WORKISH)]
    st.html(f'<div class="sec-t">이번 주 내 근무<span>{len(on)}일 · {on["근무시간"].sum():g}시간</span></div>')
    st.html('<div class="card">' + _week_strip(me, ws, today) + "</div>")
    st.button("주간 스케줄 보기", icon=":material/calendar_view_week:", width="stretch", type="tertiary",
              on_click=_go, args=("스케줄",), kwargs={"staff_ws": ws}, key="home_sched")

    _edu_card(name)

    mine = [r for r in store_db.requests(name=name) if r["status"] == store_db.PENDING]
    if mine:
        st.html('<div class="sec-t">처리 기다리는 신청<span>' + f"{len(mine)}건</span></div>")
        st.html('<div class="card">' + "".join(
            f'<div class="req"><div class="w">{r["day"]:%m/%d}({DOW[r["day"].weekday()]}) {escape(r["kind"])}</div>'
            f'<div class="s wait">대기</div></div>' for r in mine[:3]) + "</div>")

    ns = notice_feed.all_notices(3)
    st.html('<div class="sec-t">최근 소식</div>')
    if ns:
        st.html('<div class="card">' + "".join(
            f'<div class="mini">{_avatar(n["author"])}<div><div class="ti">{escape(n["title"])}</div>'
            f'<div class="tm">{escape(n["author"])} · {_when(n)}</div></div></div>' for n in ns) + "</div>")
        st.button("소식 모두 보기", icon=":material/campaign:", width="stretch", type="tertiary", on_click=_go, args=("소식",), key="home_board")
    else:
        st.html('<div class="card"><div class="empty">아직 올라온 소식이 없어요.</div></div>')


def _edu_card(name: str):
    b = G.bank()
    stt = store_db.load_guide(name)
    if stt is None and name not in team_plan.trainees():
        return
    stt = stt or G.new_state(b)
    view = G.current(b, stt)
    if view["kind"] == "done":
        return
    total = sum(len(s.concepts) for s in b.stages)
    done = sum(1 for v in stt["status"].values() if v in G.PASSED)
    pct = round(done / total * 100) if total else 0
    stage = b.stages[min(stt["stage"], len(b.stages) - 1)].name
    with st.container(key="educard"):
        st.html(f'<div class="edu"><div class="lb">신입 교육 · {escape(stage)} 단계</div>'
                f'<div class="big">{pct}%</div><div class="bar"><i style="width:{pct}%"></i></div>'
                f'<div class="sub" style="margin-top:.5rem">교육을 마치기 전에는 선배와 함께하는 교육 근무로 배치돼요.</div></div>')
        st.button("이어서 공부하기", icon=":material/school:", type="primary", width="stretch", on_click=_open, args=("교육",), key="home_edu")


def _when(n: dict) -> str:
    if n["kind"] == "schedule":
        return "매출 예측으로 짠 초안" if n.get("draft") else "확정 스케줄"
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
        state = "배치안 · 확정 전" if draft else ("이번 주" if ws == monday(today) else "확정 스케줄")
        st.html(f'<div class="lbl">{week_label(ws)}<span>{state}</span></div>')
        st.button("", icon=":material/chevron_right:", on_click=_shift_ws, args=(1, lo, hi), disabled=ws >= hi, key="wk_next", help="다음 주")
    me = wk[wk["이름"] == name].sort_values("date")
    on = me[me["종류"].isin(WORKISH)]
    st.html(f'<div class="sec-t">내 근무<span>{len(on)}일 · {on["근무시간"].sum():g}시간</span></div>')
    if me.empty:
        st.html('<div class="card"><div class="empty">이 주 스케줄에 내 이름이 없어요.</div></div>')
    else:
        body = _week_strip(me, ws, today) + _legend()
        if len(on):
            body += '<div style="height:.8rem"></div>' + "".join(
                f'<div class="shift-row"><div class="d">{x["date"]:%m/%d} {DOW[x["date"].weekday()]}</div>'
                f'<div class="c {_cell(x)[1]}">{escape(_cell(x)[0])}</div><div class="h">{escape(_cell(x)[2])}</div></div>'
                for _, x in on.iterrows())
        st.html('<div class="card">' + body + "</div>")

    st.html('<div class="sec-t">같이 일하는 사람</div>')
    days = [ws + timedelta(days=k) for k in range(7)]
    default = today if today in days else days[0]
    with st.container(key=f"mates_{ws:%Y%m%d}"):
        pick = st.segmented_control("요일", days, default=default, key=f"matesd_{ws:%Y%m%d}", label_visibility="collapsed", width="stretch",
                                    format_func=lambda d: f"{DOW[d.weekday()]} {d.day}") or default
    day = wk[(wk["date"] == pick) & wk["종류"].isin(WORKISH)].sort_values("원문")
    if day.empty:
        st.html('<div class="card"><div class="empty">이 날은 근무자가 없어요 (휴점일 수 있어요).</div></div>')
    else:
        st.html(f'<div class="card"><div class="lb" style="margin-bottom:.6rem">{pick:%m/%d}({DOW[pick.weekday()]}) · {len(day)}명</div><div class="mates">' + "".join(
            f'<div class="mate{" me" if r["이름"] == name else ""}">{_avatar(r["이름"], r["이름"] == name)}'
            f'<div><div class="nm">{escape(r["이름"])}</div><div class="cd">{escape(str(r["원문"]))}</div></div></div>'
            for _, r in day.iterrows()) + "</div></div>")


# ---------------- 소식 (게시판) ----------------
def _board(name: str):
    ns = notice_feed.all_notices(20)
    if not ns:
        st.html('<div class="card"><div class="empty">아직 올라온 소식이 없어요.</div></div>')
        return
    rows = _rows()
    me_all = rows[rows["이름"] == name]
    today = get_today()
    for n in ns:
        tag = '<span class="tag">고정</span>' if n["pinned"] else ('<span class="tag gray">배치안</span>' if n.get("draft") else "")
        extra = ""
        if n["kind"] == "schedule":
            me = _week_rows(me_all, n["ws"])
            on = me[me["종류"].isin(WORKISH)]
            extra = _week_strip(me, n["ws"], today) + f'<div class="mine">내 근무 {len(on)}일 · {on["근무시간"].sum():g}시간</div>'
        st.html(f'<div class="card post"><div class="who">{_avatar(n["author"])}<div><div class="nm">{escape(n["author"])}{tag}</div>'
                f'<div class="tm">{_when(n)}</div></div></div><div class="ti">{escape(n["title"])}</div>'
                + (f'<div class="bd">{escape(n["body"])}</div>' if n["body"] else "") + extra + "</div>")


# ---------------- 채팅 ----------------
def _send(name: str):
    if store_db.post(name, st.session_state.get("chat_text", "")):
        st.session_state.chat_text = ""


def _chat(name: str):
    st.html(f'<div class="sec-t">{escape(get_store())} 채팅방<span>공지는 소식에 올라와요</span></div>')
    _chat_feed(name)
    with st.container(horizontal=True, vertical_alignment="center"):
        st.text_input("메시지", key="chat_text", placeholder="메시지 보내기", label_visibility="collapsed", max_chars=300)
        st.button("", icon=":material/send:", type="primary", on_click=_send, args=(name,), key="chat_send", help="보내기")
    st.caption("근무 신청은 '신청' 탭에서 보내면 이 방에 자동으로 올라가요.")


@st.fragment(run_every=5)
def _chat_feed(name: str):
    rows = store_db.chat()
    if not rows:
        st.html('<div class="card"><div class="empty">아직 대화가 없어요. 첫 메시지를 보내 보세요.</div></div>')
        return
    out, last_day = [], None
    for r in rows:
        day, when = r["created_at"][:10], r["created_at"][11:16]
        if day != last_day:
            out.append(f'<div class="day-sep">{int(day[5:7])}월 {int(day[8:10])}일</div>')
            last_day = day
        if r["kind"] != "msg":
            ic = {"request": "edit_calendar", "decision": "task_alt"}.get(r["kind"], "info")
            out.append(f'<div class="sys"><span class="mi">{ic}</span><span><b>{escape(r["name"])}</b> {escape(r["body"])}</span></div>')
        elif r["name"] == name:
            out.append(f'<div class="msg me"><div><div class="bb">{escape(r["body"])}</div><div class="t">{when}</div></div></div>')
        else:
            out.append(f'<div class="msg">{_avatar(r["name"])}<div><div class="n">{escape(r["name"])}</div>'
                       f'<div class="bb">{escape(r["body"])}</div><div class="t">{when}</div></div></div>')
    st.html('<div class="chat">' + "".join(out) + "</div>")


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
            st.success("신청을 보냈어요. 채팅방에도 올라갔고, 관리자가 승인하기 전에는 확정되지 않아요.")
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
