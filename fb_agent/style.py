"""화면 공통 CSS. 색·글씨체·크기는 .streamlit/config.toml 의 테마(옅은 회색 바탕 · 흰 면 · 파랑 하나, Pretendard)를 따르고,
여기서는 면·여백·탭·표·지표 모양처럼 테마로 못 정하는 것만 다듬는다.

기준(2026-12-12 사용자 결정): 토스 비즈니스·배민 사장님광장 수준의 정돈된 업무 화면.
- 색은 파랑(ACCENT) 하나를 행동·선택에만 쓰고, 빨강·주황은 '문제가 있는 곳'에만 쓴다. 정상 상태는 색을 입히지 않는다.
- 면은 회색 바탕 위 흰 면으로 나눈다. 그림자·그라데이션·반짝이 장식은 쓰지 않는다.
- 보조 버튼은 테두리 없는 회색 채움, 주 버튼은 파랑 채움.

st.container(key=...) 가 붙이는 `st-key-<키>` 클래스를 선택자로 써서 Streamlit 내부 클래스명에 기대지 않는다.
"""
import streamlit as st

# 포인트, 선, 글자, 보조 글자, 바탕, 흰 면, 포인트 연한 면, 제목, 위험, 주의
ACCENT, LINE, INK, MUTED = "#3182F6", "#E5E8EB", "#333D4B", "#6B7684"
PAPER, SURFACE, TINT, HEADING, DANGER, WARN = "#EDEFF2", "#FFFFFF", "#E8F3FF", "#191F28", "#D63A3F", "#C76A00"
ACCENT_DARK, SUBTLE, FAINT = "#1B64DA", "#4E5968", "#8B95A1"
SIDE, SIDE_HOVER, SIDE_TEXT, SIDE_MUTED = "#FFFFFF", "#F2F4F6", "#4E5968", "#8B95A1"   # 사이드바: 흰 면, 선택된 메뉴는 회색 면 + 진한 굵은 글자
BLUE = ACCENT   # (옛 이름: 선택·강조색)
ICON_COLOR = FAINT
CHIPS = [(ICON_COLOR, "transparent")]   # 지표 아이콘은 색 칩 없이 한 가지 회색 선 아이콘
ICONS = [("매출", "payments"), ("객단가", "receipt_long"), ("객수", "groups"), ("근무", "badge"), ("인건", "badge"),
         ("긴급", "notification_important"), ("발주", "local_shipping"), ("양호", "task_alt"), ("재고", "inventory_2"),
         ("품목", "inventory_2"), ("일정", "event_available"), ("취소", "cancel"), ("입금", "account_balance_wallet"),
         ("수수료", "percent"), ("입고", "move_to_inbox"), ("달성", "flag"), ("목표", "flag")]

PANEL = f"background: {SURFACE}; border: 1px solid {LINE}; border-radius: 14px; box-shadow: none;"

CSS = f"""
/* ---- 글: 숫자는 자리 폭을 맞추고, 한글은 단어 단위로 줄바꿈 ---- */
.stApp {{ font-variant-numeric: tabular-nums; word-break: keep-all; text-rendering: optimizeLegibility; }}
::selection {{ background: {TINT}; color: {HEADING}; }}
* {{ scrollbar-width: thin; scrollbar-color: #D1D6DB transparent; }}

/* ---- 여백: 위쪽 머리 띠를 얇게 하고, 본문은 창 폭을 다 쓴다 ---- */
[data-testid="stHeader"] {{ background: transparent; height: 2.5rem; }}
.stMainBlockContainer {{ padding: 2.4rem 1.75rem 1.25rem; max-width: none; }}
@media (max-width: 1440px) {{ .stMainBlockContainer {{ padding-inline: 1.25rem; }} }}
.stMainBlockContainer > [data-testid="stVerticalBlock"] {{ gap: 0.9rem; }}      /* 화면 최상위만 (달력 같은 중첩 격자는 그대로) */
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {{ gap: 0.2rem; }}
[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] {{ gap: 0.4rem; }}

/* ---- 제목 ---- */
h1 {{ color: {HEADING}; letter-spacing: -0.02em; line-height: 1.25; padding-bottom: 0.1rem; text-wrap: balance; }}
h2, h3, h4 {{ color: {HEADING}; letter-spacing: -0.015em; text-wrap: balance; }}
h4 {{ font-size: 1.02rem; font-weight: 700; padding: 0 0 0.25rem; }}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * {{ color: {MUTED}; opacity: 1 !important; }}   /* 기본 캡션은 투명도 0.6이라 대비가 낮다 */

/* ---- 면: 회색 바탕 위 흰 면. 테두리·그림자 없이 톤 차이로 나눈다 ---- */
[class*="st-key-kpi-"], .st-key-filterbar, [data-testid="stForm"], [class*="st-key-panel-"] {{ {PANEL} }}
[data-testid="stExpander"] details {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 12px; }}
[data-testid="stExpander"] summary:hover {{ color: {ACCENT_DARK}; }}
[class*="st-key-panel-"] {{ padding: 0 0 0.9rem; gap: 0.6rem; }}
[class*="st-key-panel-"] > [data-testid="stElementContainer"], [class*="st-key-panel-"] > [data-testid="stLayoutWrapper"] {{ padding-inline: 1.15rem; }}
[class*="st-key-panel-"] > [data-testid="stLayoutWrapper"]:has(> [class*="st-key-head-"]),
[class*="st-key-panel-"] > [data-testid="stLayoutWrapper"]:has(> .st-key-task-headrow) {{ padding-inline: 0; }}   /* 머리 띠와 표 머리 줄은 면 끝까지 */
.st-key-task-headrow {{ padding-inline: 1.15rem !important; }}
/* 테두리 있는 상자(st.container(border=True))는 모두 흰 면 — 아래 PANEL_JS 가 is-panel 클래스를 붙인다 */
.stMainBlockContainer .is-panel {{ background: {SURFACE}; border-color: {LINE} !important; border-radius: 12px; }}
/* 면 머리: 제목 + 오른쪽 도구, 아래 선으로 본문과 나눈다 */
[class*="st-key-head-"] {{ padding: 0.8rem 1.15rem 0.75rem !important; border-bottom: 1px solid {LINE}; min-height: 3.4rem; }}
[class*="st-key-head-"] h4 {{ padding: 0; font-size: 1.05rem; }}
[class*="st-key-head-"] .head-count {{ color: {MUTED}; font-weight: 600; font-size: 0.9rem; margin-left: 0.35rem; }}

/* ---- 지표 칸: 라벨은 작게, 숫자는 크게. 아이콘은 오른쪽 위 회색 선으로만 ---- */
[class*="st-key-kpi-"] {{ position: relative; flex: 1 1 0; min-width: 0; align-self: stretch; padding: 0.95rem 1.15rem 0.9rem;
  display: flex; flex-direction: column; justify-content: flex-start; }}
[class*="st-key-kpi-"] [data-testid="stElementContainer"]:has(.kpi-chip) {{ position: absolute; right: 1rem; top: 0.9rem; width: auto; }}
[class*="st-key-kpi-"] [data-testid="stMetric"] {{ text-align: left; align-items: flex-start; }}
[class*="st-key-kpi-"] [data-testid="stMetricLabel"] {{ color: {SUBTLE}; font-weight: 600; font-size: 0.87rem; justify-content: flex-start; }}
[class*="st-key-kpi-"] [data-testid="stMetricValue"], [class*="st-key-kpi-"] [data-testid="stMetricDelta"] {{ justify-content: flex-start; }}
[class*="st-key-kpi-"] [data-testid="stMetricDelta"] > div {{ white-space: normal; overflow: visible; text-overflow: clip; }}
[class*="st-key-kpi-"] [data-testid="stMetricValue"] {{ color: {HEADING}; font-size: clamp(1.35rem, 1.7vw, 1.7rem); letter-spacing: -0.02em; }}
.kpi-chip {{ display: inline-flex; align-items: center; justify-content: center; }}
.kpi-chip span {{ font-family: "Material Symbols Rounded", "Material Symbols Outlined"; font-size: 1.3rem; line-height: 1;
  font-weight: normal; font-variation-settings: "FILL" 0, "wght" 300; }}

/* ---- 달력 날짜 버튼: 좁은 칸에서도 숫자가 꺾이지 않게 ---- */
[class*="st-key-day_"] button {{ white-space: nowrap; min-width: 0; padding: 0.15rem 0.6rem; min-height: 1.9rem; }}

/* ---- 필터 바 ---- */
.st-key-filterbar {{ padding: 0.9rem 1.15rem; }}

/* ---- 입력칸: 흰 면 위에서도 회색 바탕 위에서도 보이도록 흰 칸 + 옅은 선 ---- */
.stMainBlockContainer [data-baseweb="input"], .stMainBlockContainer [data-baseweb="select"] > div,
.stMainBlockContainer [data-baseweb="textarea"] {{ background: {SURFACE}; border: 1px solid #D1D6DB; }}
.stMainBlockContainer [data-baseweb="input"] input, .stMainBlockContainer [data-baseweb="textarea"] textarea {{ background: transparent; }}
.stMainBlockContainer [data-baseweb="input"]:focus-within, .stMainBlockContainer [data-baseweb="select"] > div:focus-within {{ border-color: {ACCENT}; }}

/* ---- 표 ---- */
[data-testid="stDataFrame"] {{ background: {SURFACE}; border-radius: 12px; overflow: hidden; }}

/* ---- 탭: 밑줄 하나 ---- */
[data-baseweb="tab-list"] {{ gap: 0.25rem; border-bottom: 1px solid {LINE}; }}
button[data-baseweb="tab"] {{ padding: 0.5rem 0.9rem; font-weight: 600; color: {MUTED}; }}
button[data-baseweb="tab"][aria-selected="true"] {{ color: {HEADING}; }}
[data-baseweb="tab-highlight"] {{ background-color: {HEADING}; height: 2px; }}
[data-baseweb="tab-border"] {{ display: none; }}
[data-baseweb="tab-panel"] {{ padding-top: 1rem; }}

/* ---- 구매청구 화면의 청구 목록은 스크롤해도 따라온다 ---- */
[data-testid="stColumn"]:has(.st-key-req-cart) {{ position: sticky; top: 3rem; align-self: flex-start; }}
.st-key-open_req_list button, .st-key-open_req_list_detail button {{ min-height: 3.2rem; font-size: 1.05rem; }}

/* ---- 버튼: 주 버튼은 파랑 채움, 보조 버튼은 테두리 없는 회색 채움 ---- */
.stMainBlockContainer button[kind="primary"], .stMainBlockContainer button[kind="primaryFormSubmit"] {{ box-shadow: none; font-weight: 600; }}
.stMainBlockContainer button[kind="primary"]:hover {{ background: {ACCENT_DARK}; border-color: {ACCENT_DARK}; }}
.stMainBlockContainer button[kind="secondary"], .stMainBlockContainer button[kind="secondaryFormSubmit"] {{ background: {PAPER}; border-color: transparent; color: {SUBTLE}; font-weight: 600; }}
.stMainBlockContainer button[kind="secondary"]:hover {{ background: {LINE}; color: {HEADING}; border-color: transparent; }}
.stMainBlockContainer [class*="st-key-panel-"] button[kind="secondary"] {{ background: {PAPER}; }}
.stMainBlockContainer button[kind="tertiary"] {{ color: {ACCENT_DARK}; font-weight: 600; }}
.stMainBlockContainer button[kind="tertiary"]:hover {{ color: {HEADING}; }}
button:focus-visible {{ outline: 2px solid {ACCENT}; outline-offset: 2px; }}

/* ---- 사이드바: 흰 면, 회색 글자. 선택된 메뉴는 회색 면 + 진한 굵은 글자 ---- */
[data-testid="stSidebar"] {{ box-shadow: none; }}
@media (min-width: 900px) {{ section[data-testid="stSidebar"] {{ width: 276px !important; min-width: 276px !important; }} }}   /* 노트북에서 본문 폭을 더 쓰도록 메뉴 폭을 줄인다 */
[data-testid="stSidebar"] button {{ justify-content: flex-start; text-align: left; }}
[data-testid="stSidebar"] button > div {{ justify-content: flex-start; }}
[data-testid="stSidebar"] button p {{ text-align: left; }}
[data-testid="stSidebar"] button[kind="tertiary"] {{ color: {SIDE_TEXT}; font-weight: 500; }}
[data-testid="stSidebar"] button[kind="tertiary"]:hover {{ background: {SIDE_HOVER}; color: {HEADING}; }}
[data-testid="stSidebar"] button[kind="primary"] {{ background: {SIDE_HOVER}; color: {HEADING}; border-color: transparent; font-weight: 700; }}
[data-testid="stSidebar"] button[kind="secondary"] {{ background: {SIDE_HOVER}; color: {SIDE_TEXT}; border-color: transparent; }}
[data-testid="stSidebar"] [class*="st-key-rail_"] button {{ padding-inline: 0; justify-content: center; }}   /* 아이콘만 든 좁은 레일 버튼: 안쪽 여백이 크면 아이콘 칸이 줄어 잘린다 */
[data-testid="stSidebar"] [class*="st-key-rail_"] button[kind="primary"] {{ background: {TINT}; color: {ACCENT_DARK}; }}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"], [data-testid="stSidebar"] [data-testid="stCaptionContainer"] * {{ color: {SIDE_MUTED}; }}
[data-testid="stSidebar"] [data-testid="stExpander"] details {{ background: transparent; border: 0; box-shadow: none; }}   /* 메뉴 묶음은 테두리 없이 */
[data-testid="stSidebar"] [data-testid="stExpander"] summary {{ color: {INK}; padding-block: 0.4rem; }}
[data-testid="stSidebar"] [data-testid="stExpander"] summary:hover {{ color: {HEADING}; }}
[data-testid="stSidebar"] [data-baseweb="input"] {{ background: {PAPER}; border: 0; }}

/* ---- 첫 화면(home.start) ---- */
.st-key-kpis-home {{ gap: 0.75rem; align-items: stretch; }}
.task-head {{ font-size: 0.8rem; font-weight: 600; color: {MUTED}; }}
.st-key-task-headrow {{ background: #F9FAFB; border-bottom: 1px solid {LINE}; padding-block: 0.45rem !important; margin-top: -0.6rem; }}
.task-cell {{ font-size: 0.87rem; color: {SUBTLE}; white-space: nowrap; }}
.task-cell.num {{ color: {HEADING}; font-weight: 600; }}
.st-key-panel-tasks [data-testid="stVerticalBlock"] {{ gap: 0.55rem; }}
.st-key-panel-tasks [data-testid="stHtml"] {{ line-height: 1.35; }}
.st-key-panel-tasks [data-testid="stHorizontalBlock"]:has([class*="st-key-task_go_"]) {{ border-bottom: 1px solid #F2F4F6; padding-bottom: 0.55rem; }}
[class*="st-key-task_go_"] button {{ min-height: 1.9rem; padding: 0.1rem 0.4rem; justify-content: flex-end; }}
.task-title {{ font-weight: 650; color: {HEADING}; }}
.task-meta {{ color: {MUTED}; font-size: 0.85rem; }}
.task-tag {{ white-space: nowrap; font-size: 0.87rem; font-weight: 600; color: {SUBTLE}; }}   /* 상태는 글자로만 (알약·배경 없음) */
.task-tag.hot {{ color: {DANGER}; font-weight: 700; }}
.task-tag.warn {{ color: {WARN}; }}
.task-tag.ask {{ color: {ACCENT_DARK}; }}
.week {{ display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 5px; }}
.week .d {{ border-radius: 10px; background: {PAPER}; padding: 0.45rem 0.5rem 0.5rem; min-height: 5.6rem; font-size: 0.78rem; color: {SUBTLE}; }}
.week .d.today {{ background: {TINT}; box-shadow: inset 0 0 0 1.5px {ACCENT}; }}
.week .d.off {{ background: transparent; box-shadow: inset 0 0 0 1px {LINE}; }}
.week .dn {{ display: flex; align-items: baseline; gap: 0.3rem; margin-bottom: 0.35rem; }}
.week .dn b {{ font-size: 1.15rem; color: {HEADING}; }}
.week .row {{ display: flex; justify-content: space-between; gap: 0.3rem; line-height: 1.6; font-size: 0.76rem; }}
.week .row b {{ color: {HEADING}; font-weight: 650; }}
.week .row b.hot {{ color: {DANGER}; }}
.week .note {{ color: {FAINT}; }}
.st-key-panel-agent [data-testid="stChatInput"] > div {{ background: {SURFACE}; border: 1px solid #D1D6DB; border-radius: 12px; }}
.st-key-panel-agent [data-testid="stChatMessage"] {{ padding: 0.5rem 0.65rem; }}

@media (max-width: 640px) {{ .st-key-panel-tasks [data-testid="stSegmentedControl"] {{ overflow-x: auto; }} }}

/* ---- 창 높이 채우기: 고정 높이 칸들을 창 아래 끝까지 늘려 하단에 빈 회색 띠가 남지 않게 ---- */
.st-key-agent-dock {{ position: sticky; top: 1rem; }}
[data-testid="stLayoutWrapper"]:has(> .st-key-chatbox-dock) {{ height: max(280px, calc(100dvh - 22.6rem)) !important; flex: 0 0 max(280px, calc(100dvh - 22.6rem)) !important; }}
.st-key-chatbox-dock {{ height: 100% !important; }}
[data-testid="stLayoutWrapper"]:has(> .st-key-chatbox-page) {{ height: max(300px, calc(100dvh - 22rem)) !important; flex: 0 0 max(300px, calc(100dvh - 22rem)) !important; }}
.st-key-chatbox-page {{ height: 100% !important; }}
[data-testid="stLayoutWrapper"]:has(> .st-key-task-body) {{ height: max(300px, calc(100dvh - 25.2rem)) !important; flex: 0 0 max(300px, calc(100dvh - 25.2rem)) !important; }}
.st-key-task-body {{ height: 100% !important; }}
[data-testid="stLayoutWrapper"]:has(> .st-key-chatbox-home) {{ height: max(90px, calc(100dvh - 46.5rem)) !important; flex: 0 0 max(90px, calc(100dvh - 46.5rem)) !important; }}
.st-key-chatbox-home {{ height: 100% !important; }}
[data-testid="stLayoutWrapper"]:has(> .st-key-toc-body) {{ height: max(260px, calc(100dvh - 34.4rem)) !important; flex: 0 0 max(260px, calc(100dvh - 34.4rem)) !important; }}
.st-key-toc-body {{ height: 100% !important; }}
table.toc {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; }}
table.toc th {{ position: sticky; top: 0; background: #F9FAFB; color: {MUTED}; font-size: 0.8rem; font-weight: 600; text-align: left; padding: 0.45rem 0.6rem; border-bottom: 1px solid {LINE}; }}
table.toc td {{ padding: 0.5rem 0.6rem; border-bottom: 1px solid #F2F4F6; color: {HEADING}; }}
table.toc td.pg {{ width: 7rem; color: {MUTED}; white-space: nowrap; font-variant-numeric: tabular-nums; }}
table.toc td.rl {{ width: 9rem; color: {SUBTLE}; white-space: nowrap; }}
/* (Streamlit 은 높이 칸의 바깥 래퍼에 flex: 0 0 <높이>px 를 박아 두므로 래퍼 쪽을 바꿔야 한다) */

/* style 만 담은 st.html 이 빈 줄을 만들지 않게 */
[data-testid="stHtml"]:has(> style), [data-testid="stHtml"]:has(> script) {{ display: none; }}
[data-testid="stElementContainer"]:has(> [data-testid="stHtml"] > script) {{ display: none; }}
"""


LOGIN_CSS = f"""
/* ---- 로그인 화면: 왼쪽 진한 먹색 면 + 오른쪽 흰 면 폼. 이 화면에서만 주입한다 ---- */
[data-testid="stHeader"] {{ display: none; }}
.stApp {{ background: {SURFACE}; }}
.stMainBlockContainer {{ padding: 0 !important; max-width: none !important; }}
.stMainBlockContainer > [data-testid="stVerticalBlock"] {{ gap: 0; }}
.st-key-login-root [data-testid="stHorizontalBlock"] {{ gap: 0; align-items: stretch; }}

.st-key-login-brand {{ min-height: 100vh; padding: 3.5rem clamp(2rem, 5vw, 4.5rem) clamp(3rem, 9vh, 5.5rem); justify-content: space-between; gap: 2rem; background-color: {HEADING}; }}
.st-key-login-brand [data-testid="stImage"] img {{ display: block; }}
.login-pitch {{ max-width: 30rem; }}
.login-pitch h2 {{ margin: 0 0 0.9rem; color: #FFFFFF; font-size: clamp(1.7rem, 2.6vw, 2.3rem); font-weight: 700; line-height: 1.35; letter-spacing: -0.02em; text-wrap: balance; }}
.login-pitch p {{ margin: 0; color: #B0B8C1; font-size: 1rem; line-height: 1.65; }}

.st-key-login-form {{ width: 100%; min-height: 100vh; justify-content: center; align-items: center; padding: 3rem clamp(1.5rem, 4vw, 3rem); }}
.st-key-login-box {{ width: min(100%, 22.5rem); margin-inline: auto; gap: 0.6rem; }}
.st-key-login-box h1 {{ font-size: 1.75rem; padding: 0 0 0.35rem; }}
.st-key-login-box [data-testid="InputInstructions"] {{ display: none; }}      /* 'Press Enter to submit form' 안내가 입력칸 안쪽을 가린다 */
.st-key-login-box [data-testid="stCaptionContainer"] {{ margin-bottom: 0.75rem; }}
.st-key-login-box [data-testid="stForm"] {{ border: 0; padding: 0; background: transparent; }}
.st-key-login-box [data-testid="stForm"] [data-testid="stVerticalBlock"] {{ gap: 1rem; }}
.st-key-login-box [data-testid="stWidgetLabel"] p {{ font-size: 0.87rem; font-weight: 600; color: {INK}; }}
.st-key-login-box [data-testid="stTextInputRootElement"] {{ min-height: 3rem; }}
.st-key-login-box [data-baseweb="input"] {{ background: {PAPER}; border: 0; }}
.st-key-login-box [data-testid="stTextInputRootElement"]:focus-within {{ box-shadow: 0 0 0 2px {ACCENT}; }}
.st-key-login-box [data-testid="stFormSubmitButton"] button {{ min-height: 3rem; margin-top: 0.5rem; }}
.st-key-login-box [data-testid="stFormSubmitButton"] button p {{ font-size: 1rem; font-weight: 650; }}

@media (max-width: 640px) {{        /* 좁은 화면: 먹색 면은 로고만 남은 얇은 띠로 접는다 */
  .st-key-login-brand {{ min-height: 0; padding: 1.25rem 1.5rem; }}
  .st-key-login-brand .login-pitch {{ display: none; }}
  .st-key-login-form {{ min-height: 0; padding: 2rem 1.5rem 3rem; align-items: stretch; }}
  .st-key-login-box {{ width: 100%; }}
}}
"""


def inject_login():
    st.html(f"<style>{LOGIN_CSS}</style>")


# Streamlit 은 테두리 있는 상자에 안정된 이름을 붙이지 않는다 (내부 클래스명은 높이·버전마다 바뀜).
# 그래서 화면이 그려질 때마다 테두리가 있는 세로 블록에 is-panel 클래스를 붙여 CSS 가 흰 면으로 칠하게 한다.
PANEL_JS = """<script>
(() => {
  if (window.__ordoPanels) return; window.__ordoPanels = true;
  const tag = () => document.querySelectorAll('.stMainBlockContainer [data-testid="stVerticalBlock"]:not(.is-panel)').forEach(e => {
    if (getComputedStyle(e).borderTopWidth !== '0px' && !/st-key-(kpi|panel|filterbar)/.test(e.className)) e.classList.add('is-panel');
  });
  new MutationObserver(tag).observe(document.body, {childList: true, subtree: true}); tag();
})();
</script>"""


def inject():
    """모든 화면 맨 위에서 한 번 호출."""
    st.html(f"<style>{CSS}</style>")
    st.html(PANEL_JS, unsafe_allow_javascript=True)


def kpi_chip(label: str, index: int) -> str:
    """지표 라벨에서 어울리는 아이콘을 골라 회색 선 아이콘 HTML 로 만든다 (모르는 라벨은 일반 차트 아이콘)."""
    icon = next((ic for key, ic in ICONS if key in label), "analytics")
    fg, bg = CHIPS[index % len(CHIPS)]
    return f'<div class="kpi-chip" style="background:{bg};color:{fg}"><span>{icon}</span></div>'
