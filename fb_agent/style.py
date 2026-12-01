"""화면 공통 CSS. 색·글씨체·크기는 .streamlit/config.toml 의 테마(Peoplo 느낌: 파스텔 바탕·반투명 흰 카드·파랑 포인트, Pretendard)를 따르고,
여기서는 카드·탭·표·지표 모양처럼 테마로 못 정하는 것만 다듬는다. 배치·여백(레이아웃)은 바꾸지 않는다 (2026-12-01 사용자 지시: 디자인만).

st.container(key=...) 가 붙이는 `st-key-<키>` 클래스를 선택자로 써서 Streamlit 내부 클래스명에 기대지 않는다.
색 규칙: 포인트색(파랑→하늘)은 행동·선택에만 쓰고, 분홍·주황은 '문제가 있는 곳'에만 쓴다. 상태색은 항상 글자 라벨과 함께.
"""
import streamlit as st

# Peoplo 팔레트 (config.toml 의 값과 같다).
# 포인트, 선, 글자, 보조 글자, 바탕, 카드 면, 포인트 연한 면, 제목, 위험, 주의
ACCENT, LINE, INK, MUTED = "#4F63F0", "#E3E6F3", "#2E3350", "#6B7190"
PAPER, SURFACE, TINT, HEADING, DANGER, WARN = "#F3F4FB", "rgba(255,255,255,0.78)", "#E8EBFD", "#1E2340", "#D63E64", "#C26A0E"
SIDE, SIDE_SHADE, SIDE_TEXT, SIDE_MUTED = "#F7F8FD", "#EEF0FA", "#2E3350", "#6B7190"   # 사이드바: 밝은 반투명 면, 선택 메뉴는 흰 알약
GRAD = "linear-gradient(135deg, #5B6CF7 0%, #2BB3E0 100%)"          # 포인트 그라데이션 (주 버튼·로고)
CARD_SHADOW = "0 6px 24px rgba(70, 80, 150, 0.07), 0 1px 2px rgba(70, 80, 150, 0.05)"
BLUE = ACCENT   # (옛 이름: 선택·강조색)
ICON_COLOR = "#4F63F0"
CHIPS = [("#4F63F0", "#E8EBFD"), ("#1A98C4", "#DEF4FB"), ("#7B55E0", "#EFE8FD"), ("#C26A0E", "#FDEFDD"), ("#148A62", "#DDF5EC")]   # 지표 아이콘 타일 (연한 면 + 진한 아이콘)
ICONS = [("매출", "payments"), ("객단가", "receipt_long"), ("객수", "groups"), ("근무", "badge"), ("인건", "badge"),
         ("긴급", "notification_important"), ("발주", "local_shipping"), ("양호", "task_alt"), ("재고", "inventory_2"),
         ("품목", "inventory_2"), ("일정", "event_available"), ("취소", "cancel"), ("입금", "account_balance_wallet"),
         ("수수료", "percent"), ("입고", "move_to_inbox"), ("달성", "flag"), ("목표", "flag")]

CSS = f"""
/* ---- 글: 숫자는 자리 폭을 맞추고, 한글은 단어 단위로 줄바꿈 ---- */
.stApp {{ font-variant-numeric: tabular-nums; word-break: keep-all; text-rendering: optimizeLegibility; }}
/* ---- 바탕: 연보라·민트·살구가 번지는 파스텔 그라데이션 ---- */
.stApp {{ background:
  radial-gradient(1100px 620px at 12% -8%, rgba(203, 196, 250, 0.55), transparent 60%),
  radial-gradient(900px 560px at 98% 4%, rgba(190, 236, 226, 0.55), transparent 60%),
  radial-gradient(900px 640px at 85% 105%, rgba(252, 221, 204, 0.5), transparent 62%),
  {PAPER}; background-attachment: fixed; }}
[data-testid="stHeader"] {{ background: transparent; }}

/* ---- 여백: 본문을 넓게 쓰고 요소 사이를 띄운다 ---- */
.stMainBlockContainer {{ padding: 2.75rem 2.5rem 3rem; max-width: 1680px; }}
@media (max-width: 1440px) {{ .stMainBlockContainer {{ padding: 2rem 1.75rem 2.5rem; }} }}      /* 노트북(1366~1440): 위·옆 여백을 줄여 본문을 넓게 */
.stMainBlockContainer > [data-testid="stVerticalBlock"] {{ gap: 1.25rem; }}      /* 화면 최상위만 (달력 같은 중첩 격자는 그대로) */
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {{ gap: 0.45rem; }}
[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] {{ gap: 0.4rem; }}

/* ---- 제목 ---- */
h1 {{ color: {HEADING}; letter-spacing: -0.025em; line-height: 1.2; padding-bottom: 0.15rem; text-wrap: balance; }}
h2, h3 {{ color: {HEADING}; letter-spacing: -0.015em; text-wrap: balance; }}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * {{ color: {MUTED}; opacity: 1 !important; }}   /* 기본 캡션은 투명도 0.6이라 대비가 2.4:1 */

/* ---- 면 공통: 반투명 흰 카드 + 옅은 그림자 + 큰 둥근 모서리 ---- */
[class*="st-key-kpi-"], .st-key-filterbar, [data-testid="stForm"], [data-testid="stExpander"] details,
.stMainBlockContainer .stVerticalBlock.st-emotion-cache-wijs2v {{
  background: {SURFACE}; border: 1px solid rgba(255, 255, 255, 0.9); border-radius: 18px; box-shadow: {CARD_SHADOW};
  -webkit-backdrop-filter: blur(12px); backdrop-filter: blur(12px);
}}
/* ↑ st.container(border=True) 는 표시 속성이 없어 Streamlit 1.65 가 붙이는 클래스(st-emotion-cache-wijs2v)로 고른다.
   Streamlit 버전이 바뀌어 이름이 달라지면 기본 테두리 상자로 돌아갈 뿐 깨지지는 않는다. */
.stMainBlockContainer .stVerticalBlock.st-emotion-cache-wijs2v .stVerticalBlock.st-emotion-cache-wijs2v {{ box-shadow: none; -webkit-backdrop-filter: none; backdrop-filter: none; }}   /* 카드 안 카드 */

/* ---- 지표 칸: 라벨은 작게, 숫자는 크게. 아이콘은 오른쪽 위에 먹색 선으로만 ---- */
[class*="st-key-kpi-"] {{ position: relative; flex: 1 1 0; min-width: 0; align-self: stretch; padding: 0.85rem 1.1rem 0.9rem; min-height: 6.9rem;
  display: flex; flex-direction: column; justify-content: center; }}
[class*="st-key-kpi-"] [data-testid="stElementContainer"]:has(.kpi-chip) {{ position: absolute; right: 0.9rem; top: 0.8rem; width: auto; }}
[class*="st-key-kpi-"] [data-testid="stMetric"] {{ text-align: left; align-items: flex-start; }}
[class*="st-key-kpi-"] [data-testid="stMetricLabel"] {{ color: {MUTED}; font-weight: 600; font-size: 0.87rem; justify-content: flex-start; }}
[class*="st-key-kpi-"] [data-testid="stMetricValue"], [class*="st-key-kpi-"] [data-testid="stMetricDelta"] {{ justify-content: flex-start; }}
[class*="st-key-kpi-"] [data-testid="stMetricDelta"] > div {{ white-space: normal; overflow: visible; text-overflow: clip; }}
[class*="st-key-kpi-"] [data-testid="stMetricValue"] {{ color: {HEADING}; font-size: clamp(1.35rem, 1.75vw, 1.75rem); letter-spacing: -0.02em; }}   /* 노트북 폭에서 긴 숫자가 잘리지 않게 */
.kpi-chip {{ display: inline-flex; align-items: center; justify-content: center; width: 2.1rem; height: 2.1rem; border-radius: 10px; }}
.kpi-chip span {{ font-family: "Material Symbols Rounded", "Material Symbols Outlined"; font-size: 1.2rem; line-height: 1;
  font-weight: normal; font-variation-settings: "FILL" 0, "wght" 400; }}

/* ---- 달력 날짜 버튼: 좁은 칸에서도 숫자가 꺾이지 않게 ---- */
[class*="st-key-day_"] button {{ white-space: nowrap; min-width: 0; padding: 0.15rem 0.6rem; min-height: 1.9rem; }}

/* ---- 필터 바 ---- */
.st-key-filterbar {{ padding: 1rem 1.25rem; }}

/* ---- 표 ---- */
[data-testid="stDataFrame"] {{ border-radius: 14px; overflow: hidden; }}

/* ---- 탭 ---- */
[data-baseweb="tab-list"] {{ gap: 0.25rem; }}
button[data-baseweb="tab"], [data-testid="stTab"] {{ font-weight: 600; border-radius: 999px; color: {MUTED}; padding-inline: 0.85rem; white-space: nowrap; }}
button[data-baseweb="tab"][aria-selected="true"], [data-testid="stTab"][aria-selected="true"] {{ color: #FFFFFF; background: {HEADING}; }}
button[data-baseweb="tab"][aria-selected="true"] *, [data-testid="stTab"][aria-selected="true"] * {{ color: #FFFFFF; }}
[data-baseweb="tab-highlight"], [data-testid="stTabHighlight"] {{ background-color: transparent; }}
[data-baseweb="tab-panel"] {{ padding-top: 1.1rem; }}

/* ---- 구매청구 화면의 청구 목록은 스크롤해도 따라온다 ---- */
[data-testid="stColumn"]:has(.st-key-req-cart) {{ position: sticky; top: 4rem; align-self: flex-start; }}

/* 청구 목록 보기: 전환 대기 건을 놓치지 않도록 크게 */
.st-key-open_req_list button, .st-key-open_req_list_detail button {{ min-height: 3.2rem; font-size: 1.05rem; }}

/* ---- 표: 바탕보다 밝게 (표 칸은 canvas 로 그려져서 밝기 필터로 올린다) ---- */
[data-testid="stDataFrame"] {{ background: #FFFFFF; box-shadow: {CARD_SHADOW}; }}

/* ---- 버튼 ---- */
.stMainBlockContainer button[kind="primary"], .stMainBlockContainer button[kind="primaryFormSubmit"] {{
  background: {GRAD}; border: 0; color: #FFFFFF; font-weight: 650; letter-spacing: -0.005em; box-shadow: 0 6px 16px rgba(79, 99, 240, 0.28); }}
.stMainBlockContainer button[kind="primary"]:hover, .stMainBlockContainer button[kind="primaryFormSubmit"]:hover {{ filter: brightness(1.05); box-shadow: 0 8px 20px rgba(79, 99, 240, 0.34); }}
.stMainBlockContainer button[kind="secondary"] {{ border-color: {LINE}; background: #FFFFFF; box-shadow: 0 1px 2px rgba(70, 80, 150, 0.06); }}
.stMainBlockContainer button[kind="secondary"]:hover {{ border-color: #C9CFF6; color: {ACCENT}; }}
/* 입력칸: 흰 면 + 가는 선 */
.stMainBlockContainer [data-baseweb="select"] > div, .stMainBlockContainer [data-baseweb="input"], .stMainBlockContainer [data-baseweb="textarea"],
.stMainBlockContainer [data-testid="stDateInputField"] {{ background: #FFFFFF; border-color: {LINE}; }}
/* 배지(:color-badge[...]): 알약 모양 */
.stMainBlockContainer [data-testid="stMarkdownContainer"] span[class*="badge"], [data-testid="stBadge"] {{ border-radius: 999px; }}

/* ---- 사이드바: 밝은 반투명 면. 선택된 메뉴는 흰 알약 + 파랑 글자 ---- */
[data-testid="stSidebar"] {{ border-right: 1px solid rgba(255, 255, 255, 0.8); box-shadow: 4px 0 24px rgba(70, 80, 150, 0.05);
  background: rgba(247, 248, 253, 0.82); -webkit-backdrop-filter: blur(14px); backdrop-filter: blur(14px); }}
[data-testid="stSidebar"] > div {{ background: transparent; }}
[data-testid="stSidebar"] button[kind="tertiary"] {{ color: {SIDE_TEXT}; }}
[data-testid="stSidebar"] button[kind="tertiary"]:hover {{ background: rgba(255, 255, 255, 0.75); color: {ACCENT}; }}
[data-testid="stSidebar"] button[kind="secondary"] {{ background: rgba(255, 255, 255, 0.6); color: {SIDE_TEXT}; border-color: {LINE}; }}
[data-testid="stSidebar"] button[kind="secondary"]:hover {{ border-color: #C9CFF6; color: {ACCENT}; }}
[data-testid="stSidebar"] button[kind="primary"] {{ background: #FFFFFF; color: {ACCENT}; border-color: #FFFFFF; font-weight: 700; box-shadow: {CARD_SHADOW}; }}
[data-testid="stSidebar"] [data-baseweb="input"], [data-testid="stSidebar"] [data-baseweb="base-input"] {{ background: #FFFFFF; border-color: {LINE}; }}
[data-testid="stSidebar"] [class*="st-key-rail_"] button {{ padding-inline: 0; }}   /* 아이콘만 든 좁은 레일 버튼: 선택된(primary) 버튼은 안쪽 여백이 더 커서 아이콘 칸이 4px 로 줄어 잘린다 ('(' 로 보임) */
[data-testid="stSidebar"] [data-testid="stCaptionContainer"], [data-testid="stSidebar"] [data-testid="stCaptionContainer"] * {{ color: {SIDE_MUTED}; }}
[data-testid="stSidebar"] [data-testid="stExpander"] details {{ background: transparent; border: 0; box-shadow: none; }}   /* 메뉴 묶음은 테두리 없이 (버튼 안에 또 테두리 상자를 겹치지 않는다) */
[data-testid="stSidebar"] [data-testid="stExpander"] summary {{ color: {SIDE_TEXT}; }}

/* style 만 담은 st.html 이 빈 줄을 만들지 않게 */
[data-testid="stHtml"]:has(> style) {{ display: none; }}
"""


LOGIN_CSS = f"""
/* ---- 로그인 화면: 왼쪽 파랑→하늘 그라데이션 면 + 오른쪽 파스텔 바탕 폼. 이 화면에서만 주입한다 ---- */
[data-testid="stHeader"] {{ display: none; }}
.stMainBlockContainer {{ padding: 0 !important; max-width: none !important; }}
.stMainBlockContainer > [data-testid="stVerticalBlock"] {{ gap: 0; }}
.st-key-login-root [data-testid="stHorizontalBlock"] {{ gap: 0; align-items: stretch; }}
.st-key-login-root ::selection {{ background: {ACCENT}; color: #fff; }}

.st-key-login-brand {{ position: relative; min-height: 100vh; padding: 3.5rem clamp(2rem, 5vw, 4.5rem) clamp(3rem, 9vh, 5.5rem); justify-content: space-between; gap: 2rem; background: {GRAD}; isolation: isolate; }}
.st-key-login-brand::before {{ content: ""; position: absolute; inset: 0; z-index: -1; pointer-events: none;      /* 장부의 줄: 가운데 빈 면에만 보이고, 로고와 문구 자리에서는 사라진다 */
  background-image: repeating-linear-gradient(to bottom, transparent 0 55px, rgba(255, 255, 255, 0.16) 55px 56px);
  -webkit-mask-image: linear-gradient(to bottom, transparent 6%, #000 32%, #000 52%, transparent 70%); mask-image: linear-gradient(to bottom, transparent 6%, #000 32%, #000 52%, transparent 70%); }}
.st-key-login-brand [data-testid="stImage"] img {{ display: block; }}
.login-pitch {{ max-width: 30rem; padding-top: 1.5rem; border-top: 1px solid rgba(255, 255, 255, 0.35); }}
.login-pitch h2 {{ margin: 0 0 0.9rem; color: #FFFFFF; font-size: clamp(1.7rem, 2.6vw, 2.35rem); font-weight: 700; line-height: 1.3; letter-spacing: -0.01em; text-wrap: balance; }}
.login-pitch p {{ margin: 0; color: rgba(255, 255, 255, 0.86); font-size: 1rem; line-height: 1.65; }}

.st-key-login-form {{ width: 100%; min-height: 100vh; justify-content: center; align-items: center; padding: 3rem clamp(1.5rem, 4vw, 3rem); }}
.st-key-login-box {{ width: min(100%, 22.5rem); margin-inline: auto; gap: 0.6rem; animation: login-in 0.5s cubic-bezier(0.16, 1, 0.3, 1) both; }}
.st-key-login-box h1 {{ font-size: 1.9rem; padding: 0 0 0.35rem; }}
.st-key-login-box [data-testid="InputInstructions"] {{ display: none; }}      /* 'Press Enter to submit form' 안내가 입력칸 안쪽을 가린다 */
.st-key-login-box [data-testid="stCaptionContainer"] {{ margin-bottom: 1rem; }}
.st-key-login-box [data-testid="stForm"] {{ border: 0; padding: 0; background: transparent; box-shadow: none; -webkit-backdrop-filter: none; backdrop-filter: none; }}
.st-key-login-box [data-testid="stForm"] [data-testid="stVerticalBlock"] {{ gap: 1.1rem; }}
.st-key-login-box [data-testid="stWidgetLabel"] p {{ font-size: 0.87rem; font-weight: 600; color: {INK}; }}
.st-key-login-box [data-testid="stTextInputRootElement"] {{ min-height: 2.9rem; }}
.st-key-login-box [data-testid="stTextInputRootElement"]:focus-within {{ box-shadow: 0 0 0 1px {ACCENT}; }}      /* 포커스: 1px 테두리 + 1px 링 = 2px 파랑 */
.st-key-login-box [data-testid="stFormSubmitButton"] button {{ min-height: 2.9rem; margin-top: 0.5rem; }}
.st-key-login-box [data-testid="stFormSubmitButton"] button p {{ font-size: 1rem; font-weight: 650; }}
@keyframes login-in {{ from {{ opacity: 0.001; transform: translateY(10px); }} to {{ opacity: 1; transform: none; }} }}
@media (prefers-reduced-motion: reduce) {{ .st-key-login-box {{ animation: none; }} }}

@media (max-width: 640px) {{        /* 좁은 화면: 그라데이션 면은 로고만 남은 얇은 띠로 접는다 */
  .st-key-login-brand {{ min-height: 0; padding: 1.25rem 1.5rem; }}
  .st-key-login-brand .login-pitch {{ display: none; }}
  .st-key-login-form {{ min-height: 0; padding: 2rem 1.5rem 3rem; align-items: stretch; }}
  .st-key-login-box {{ width: 100%; }}
}}
"""


def inject_login():
    st.html(f"<style>{LOGIN_CSS}</style>")


def inject():
    """모든 화면 맨 위에서 한 번 호출."""
    st.html(f"<style>{CSS}</style>")


def kpi_chip(label: str, index: int) -> str:
    """지표 라벨에서 어울리는 아이콘을 골라 연한 색 타일 위 아이콘 HTML 로 만든다 (카드 순서대로 색을 돌려 쓴다, 모르는 라벨은 일반 차트 아이콘)."""
    icon = next((ic for key, ic in ICONS if key in label), "analytics")
    fg, bg = CHIPS[index % len(CHIPS)]
    return f'<div class="kpi-chip" style="background:{bg};color:{fg}"><span>{icon}</span></div>'
