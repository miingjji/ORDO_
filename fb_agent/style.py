"""화면 공통 CSS. 색·글씨체·크기는 .streamlit/config.toml 의 테마(옅은 회색 바탕 · 흰 면 · 파랑 하나, Pretendard)를 따르고,
여기서는 면·여백·탭·표·지표 모양처럼 테마로 못 정하는 것만 다듬는다.

기준: 정돈된 업무 화면(2026-12-12) 위에 ORDO 로고의 먹색 인장에서 따온 '매장 장부' 모양(2026-12-20)을 입힌다.
- 먹색(INK_LINE)은 뼈대: 면 제목 아래 줄, 표 머리, 고른 메뉴, 직원 앱 첫 카드. 모서리는 종이처럼 작게(RAD) 깎는다.
- 색은 파랑(ACCENT) 하나를 누르는 것에만 쓰고, 빨강·주황은 '문제가 있는 곳'에만 쓴다. 정상 상태는 색을 입히지 않는다.
- 면은 회색 바탕 위 흰 면으로 나눈다. 그림자·그라데이션·반짝이 장식은 쓰지 않는다.
- 보조 버튼은 테두리 없는 회색 채움, 주 버튼은 파랑 채움.

st.container(key=...) 가 붙이는 `st-key-<키>` 클래스를 선택자로 써서 Streamlit 내부 클래스명에 기대지 않는다.
"""
import streamlit as st

# 포인트, 선, 글자, 보조 글자, 바탕, 흰 면, 포인트 연한 면, 제목, 위험, 주의
ACCENT, LINE, INK, MUTED = "#3182F6", "#E5E8EB", "#333D4B", "#6B7684"
PAPER, SURFACE, TINT, HEADING, DANGER, WARN = "#EDEFF2", "#FFFFFF", "#E8F3FF", "#191F28", "#D63A3F", "#C76A00"
INK_LINE, HEAD, SOFT, RAD = "#22304A", "#DCE4EF", "#E9EEF5", "5px"      # 먹색 뼈대, 표 머리 바탕, 고른 메뉴·에이전트 안내 바탕, 면 모서리
ACCENT_DARK, SUBTLE, FAINT = "#1B64DA", "#4E5968", "#8B95A1"
SIDE, SIDE_HOVER, SIDE_TEXT, SIDE_MUTED = "#FFFFFF", "#F2F4F6", "#4E5968", "#8B95A1"   # 사이드바: 흰 면, 선택된 메뉴는 회색 면 + 진한 굵은 글자
BLUE = ACCENT   # (옛 이름: 선택·강조색)
ICON_COLOR = FAINT
CHIPS = [(ICON_COLOR, "transparent")]   # 지표 아이콘은 색 칩 없이 한 가지 회색 선 아이콘
ICONS = [("매출", "payments"), ("객단가", "receipt_long"), ("객수", "groups"), ("근무", "badge"), ("인건", "badge"),
         ("긴급", "notification_important"), ("발주", "local_shipping"), ("양호", "task_alt"), ("재고", "inventory_2"),
         ("품목", "inventory_2"), ("일정", "event_available"), ("취소", "cancel"), ("입금", "account_balance_wallet"),
         ("수수료", "percent"), ("원가", "pie_chart"), ("FL", "pie_chart"), ("비율", "percent"), ("할인", "sell"), ("부가세", "receipt"),
         ("폐기", "delete"), ("거래처", "handshake"), ("메뉴", "restaurant_menu"), ("결제", "credit_card"), ("청구", "request_quote"),
         ("이상징후", "notifications"), ("요일", "calendar_month"), ("시간", "schedule"), ("부족", "person_remove"), ("여유", "person_add"), ("적정", "how_to_reg"), ("입고", "move_to_inbox"), ("달성", "flag"), ("목표", "flag")]

PANEL = f"background: {SURFACE}; border: 1px solid {LINE}; border-radius: {RAD}; box-shadow: none;"

CSS = f"""
/* ---- 글: 숫자는 자리 폭을 맞추고, 한글은 단어 단위로 줄바꿈 ---- */
.stApp {{ background: {PAPER}; font-variant-numeric: tabular-nums; word-break: keep-all; text-rendering: optimizeLegibility; }}
::selection {{ background: {TINT}; color: {HEADING}; }}
* {{ scrollbar-width: thin; scrollbar-color: #D1D6DB transparent; }}

/* ---- 여백: 위쪽 머리 띠를 얇게 하고, 본문은 창 폭을 다 쓴다 ---- */
[data-testid="stHeader"] {{ background: transparent; height: 2.5rem; }}
.stMainBlockContainer {{ padding: 1.9rem 1.75rem 2rem; max-width: none; }}
@media (max-width: 1440px) {{ .stMainBlockContainer {{ padding-inline: 1.25rem; }} }}
.stMainBlockContainer > [data-testid="stVerticalBlock"] {{ gap: 1rem; }}      /* 화면 최상위만 (달력 같은 중첩 격자는 그대로) */
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {{ gap: 0.2rem; }}
[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] {{ gap: 0.4rem; }}

/* ---- 제목 ---- */
h1 {{ color: {HEADING}; letter-spacing: -0.02em; line-height: 1.25; padding: 0 0 0.1rem; text-wrap: balance; }}
h2, h3, h4 {{ color: {HEADING}; letter-spacing: -0.015em; text-wrap: balance; }}
h4, [data-testid="stMarkdownContainer"] h4 {{ font-size: 1.1rem; font-weight: 700; padding: 0 0 0.25rem; }}
/* 선택 안 된 라디오·체크박스도 흰 면 위에서 테두리가 보이게 */
[data-testid="stRadioOption"]:not(:has(input:checked)) > div > div:first-child, [data-testid="stCheckbox"] label:not(:has(input:checked)) > span + div:not([data-testid]) {{ border-color: #B0B8C1; }}
/* 올린 공지: 제목 > 본문 > 작성자 */
.notice .h {{ font-size: 1.05rem; font-weight: 700; color: {HEADING}; }}
.notice .pin {{ display: inline-block; font-size: 0.78rem; font-weight: 700; color: {SUBTLE}; background: {SIDE_HOVER}; border-radius: 6px; padding: 0.1rem 0.45rem; margin-right: 0.45rem; vertical-align: 1px; }}
.notice .b {{ margin-top: 0.35rem; color: {SUBTLE}; line-height: 1.6; white-space: pre-wrap; }}
.notice .m {{ margin-top: 0.4rem; font-size: 0.82rem; color: {MUTED}; }}
/* 크기 단계: 화면 제목 1.75 > 대표 숫자 2.15 · 숫자 1.7 > 구역 1.3 > 면 머리 1.1 > 본문 1 > 라벨 0.87 > 보조 0.82 (rem, 숫자는 제목과 다른 줄기) */
[data-testid="stHeaderActionElements"] {{ display: none; }}      /* 제목 옆 링크 아이콘 자리(빈칸)를 없앤다 */
[data-testid="stHeadingIcon"] {{ color: {SUBTLE}; font-variation-settings: "FILL" 0, "wght" 400; }}
/* ---- 화면 머리: 창 폭을 다 쓰는 흰 띠. 묶음 화면의 탭은 띠 아래쪽에 붙는다 ---- */
.stMainBlockContainer {{ --pad: 1.75rem; }} @media (max-width: 1440px) {{ .stMainBlockContainer {{ --pad: 1.25rem; }} }}
[data-testid="stLayoutWrapper"]:has(> .st-key-topbar) {{ margin: -1.9rem calc(var(--pad) * -1) 0.2rem; width: calc(100% + var(--pad) * 2) !important; max-width: none; background: {SURFACE}; border-bottom: 1px solid #C3CEDD; }}
.st-key-topbar {{ padding: 1.35rem var(--pad) 1.15rem; }}
.st-key-topbar [data-testid="stColumn"]:first-child > [data-testid="stVerticalBlock"] {{ gap: 0; }}
.st-key-topbar h1 {{ font-size: 1.85rem; font-weight: 800; letter-spacing: -0.035em; line-height: 1.3; padding: 0; }}
.tb-k {{ font-size: 0.82rem; font-weight: 700; color: {MUTED}; line-height: 1.4; }}
.tb-n {{ font-size: 0.93rem; color: {SUBTLE}; line-height: 1.5; margin-top: 0.15rem; }}
.st-key-tb-title {{ gap: 0.35rem; }} .st-key-tb-title button {{ min-height: 2rem; padding: 0 0.35rem; background: transparent !important; border: 0; color: {FAINT} !important; }}
.st-key-tb-title button[kind="primary"] {{ color: {INK_LINE} !important; }} .st-key-tb-title button[kind="primary"] [data-testid="stIconMaterial"] {{ font-variation-settings: "FILL" 1; }} .st-key-tb-title button:hover {{ color: {HEADING} !important; }}
.st-key-pagetools {{ gap: 0.5rem; }}
.stMainBlockContainer .st-key-pagetools button, .stMainBlockContainer .st-key-pagetools [data-testid="stSelectbox"] [role="group"] {{ min-height: 2.6rem; background: {SURFACE} !important; border: 1px solid #C3CEDD !important; border-radius: {RAD}; color: {HEADING}; font-weight: 600; }}
.stMainBlockContainer .st-key-pagetools [data-testid="stSelectbox"] [role="group"] button {{ border: 0 !important; min-height: 0; }}
.stMainBlockContainer .st-key-pagetools button:hover {{ background: {PAPER} !important; }}
/* 화면을 넘길 때 잠깐 보이는 빈 자리 */
.sk {{ display: grid; gap: 1rem; }} .sk i {{ display: block; height: 5.5rem; background: {SURFACE}; border: 1px solid {LINE}; border-radius: {RAD}; animation: sk 1.1s ease-in-out infinite alternate; }} .sk i:nth-child(2) {{ height: 15rem; }} .sk i:nth-child(3) {{ height: 9rem; }}
@keyframes sk {{ from {{ opacity: 1; }} to {{ opacity: 0.5; }} }} @media (prefers-reduced-motion: reduce) {{ .sk i {{ animation: none; }} }}
.stMainBlockContainer:has([class*="st-key-hubtab_"]) .sk {{ display: none; }}      /* 탭이 그려지면 빈 자리는 치운다 */
[data-testid="stMain"] [data-stale="true"] {{ transition: none; }}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * {{ color: {SUBTLE}; opacity: 1 !important; }}   /* 기본 캡션은 투명도 0.6이라 대비가 낮다. 회색 바탕 위에서도 4.5:1 이 넘게 진한 회색 */
/* 안내·완료 상자는 정상 상태라 파랑·초록을 입히지 않는다(흰 면 + 회색 글자). 주의·오류만 색을 쓴다 */
[data-testid="stAlertContainer"]:has(> [data-testid="stAlertContentInfo"]),
[data-testid="stAlertContainer"]:has(> [data-testid="stAlertContentSuccess"]) {{ background: {SURFACE}; color: {INK}; border: 1px solid {LINE}; }}
[data-testid="stAlertContentInfo"] [data-testid="stIconMaterial"], [data-testid="stAlertContentSuccess"] [data-testid="stIconMaterial"] {{ color: {FAINT}; }}

/* ---- 면: 회색 바탕 위 흰 면. 테두리·그림자 없이 톤 차이로 나눈다 ---- */
[class*="st-key-kpi-"], [class*="st-key-filterbar"], [data-testid="stForm"], [class*="st-key-panel-"] {{ {PANEL} }}
[data-testid="stExpander"] details {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: {RAD}; }}
[data-testid="stExpander"] summary:hover {{ color: {ACCENT_DARK}; }}
[class*="st-key-panel-"] {{ padding: 0 0 0.9rem; gap: 0.6rem; }}
[class*="st-key-panel-"] > [data-testid="stElementContainer"], [class*="st-key-panel-"] > [data-testid="stLayoutWrapper"] {{ padding-inline: 1.15rem; }}
[class*="st-key-panel-"] > [data-testid="stLayoutWrapper"]:has(> [class*="st-key-head-"]),
[class*="st-key-panel-"] > [data-testid="stLayoutWrapper"]:has(> .st-key-task-headrow) {{ padding-inline: 0; }}   /* 머리 띠와 표 머리 줄은 면 끝까지 */
.st-key-task-headrow {{ padding-inline: 1.15rem !important; }}
/* 테두리 있는 상자(st.container(border=True))는 모두 흰 면 — 아래 PANEL_JS 가 is-panel 클래스를 붙인다 */
.stMainBlockContainer .is-panel {{ background: {SURFACE}; border-color: {LINE} !important; border-radius: {RAD}; }}
/* 면 머리: 제목 + 오른쪽 도구, 아래 선으로 본문과 나눈다 */
[class*="st-key-head-"] {{ padding: 0.8rem 1.15rem 0.75rem !important; border-bottom: 1.5px solid {INK_LINE}; min-height: 3.4rem; }}
[class*="st-key-head-"] h4 {{ padding: 0; margin: 0; font-size: 1.1rem; font-weight: 700; color: {HEADING}; line-height: 1.6; }}
[class*="st-key-head-"] .head-count {{ color: {MUTED}; font-weight: 600; font-size: 0.9rem; margin-left: 0.35rem; }}

/* ---- 지표 칸: 라벨은 작게, 숫자는 크게. 아이콘은 오른쪽 위 회색 선으로만 ---- */
[class*="st-key-kpi-"] {{ position: relative; flex: 1 1 0; min-width: 0; align-self: stretch; padding: 0.95rem 1.15rem 0.9rem;
  display: flex; flex-direction: column; justify-content: flex-start; }}
[class*="st-key-kpi-"] [data-testid="stElementContainer"]:has(.kpi-chip) {{ position: absolute; right: 1rem; top: 0.9rem; width: auto; }}
[class*="st-key-kpi-"] [data-testid="stMetric"] {{ text-align: left; align-items: flex-start; }}
[class*="st-key-kpi-"] [data-testid="stMetricLabel"] {{ color: {SUBTLE}; font-weight: 600; font-size: 0.87rem; justify-content: flex-start; }}
[class*="st-key-kpi-"] [data-testid="stMetricValue"], [class*="st-key-kpi-"] [data-testid="stMetricDelta"] {{ justify-content: flex-start; }}
[class*="st-key-kpi-"] [data-testid="stMetricDelta"] > div {{ white-space: normal; overflow: visible; text-overflow: clip; }}
[class*="st-key-kpi-"] [data-testid="stMetricValue"] {{ color: {HEADING}; font-size: clamp(1.45rem, 1.75vw, 1.75rem); line-height: 1.25; letter-spacing: -0.025em; }}
/* 한 줄의 지표 칸은 폭과 숫자 크기가 모두 같다. 대표 숫자는 맨 앞에 두는 순서로만 나타낸다 */
::highlight(ordo-unit) {{ color: {MUTED}; }}      /* 숫자 뒤 단위(만원·명·%)는 한 톤 낮춰 숫자가 먼저 읽히게 (MOTION_JS 가 범위를 잡는다) */
.chart-insight {{ font-size: 0.88rem; color: {MUTED}; margin: 0.1rem 0 -0.3rem; font-variant-numeric: tabular-nums; }}
.chart-insight b {{ color: {INK}; font-weight: 650; margin-right: 0.2rem; }}
.chart-insight span {{ color: #D1D6DB; margin: 0 0.55rem; }}
[class*="st-key-kpirow-"] {{ align-items: stretch; }}
[class*="st-key-kpirow-"] > [data-testid="stLayoutWrapper"] {{ align-self: stretch; display: flex; }}
[class*="st-key-kpirow-"] > [data-testid="stLayoutWrapper"] > [class*="st-key-kpi-"] {{ flex: 1 1 auto; }}
/* 상태 표시(긴급·지금·승인 권장 …)는 글자 색으로만 말한다. 옅은 색 배경 알약은 쓰지 않는다 */
.stMarkdownBadge {{ background: transparent !important; padding-inline: 0 !important; font-weight: 650; }}
[data-testid="stMetricDelta"] {{ background: transparent !important; padding-inline: 0 !important; }}
.kpi-chip {{ display: inline-flex; align-items: center; justify-content: center; }}
.kpi-chip span {{ font-family: "Material Symbols Rounded", "Material Symbols Outlined"; font-size: 1.3rem; line-height: 1;
  font-weight: normal; font-variation-settings: "FILL" 0, "wght" 300; }}

/* ---- 달력 날짜 버튼: 좁은 칸에서도 숫자가 꺾이지 않게 ---- */
[class*="st-key-day_"] button {{ white-space: nowrap; min-width: 0; padding: 0.15rem 0.6rem; min-height: 1.9rem; }}

/* ---- 필터 바 ---- */
[class*="st-key-filterbar"] {{ padding: 0.9rem 1.15rem; }}
[class*="st-key-filterbar"] [data-testid="stDateInput"], [class*="st-key-filterbar"] [data-testid="stSelectbox"],
.st-key-set_new_closed {{ max-width: 22rem; }}   /* 짧은 값이 화면 폭을 다 쓰지 않게 */

/* ---- 입력칸: 흰 면 위에서도 회색 바탕 위에서도 보이도록 흰 칸 + 옅은 선 ---- */
.stMainBlockContainer :is([data-testid="stTextInputRootElement"], [data-testid="stDateInputField"], [data-testid="stNumberInputContainer"],
  [data-testid="stTextAreaRootElement"]), .stMainBlockContainer :is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) [role="group"] {{
  background: {SURFACE}; border: 1px solid #D1D6DB; transition: border-color 0.15s; }}
.stMainBlockContainer :is([data-testid="stTextInputRootElement"], [data-testid="stDateInputField"], [data-testid="stNumberInputContainer"],
  [data-testid="stTextAreaRootElement"]):focus-within, .stMainBlockContainer :is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) [role="group"]:focus-within {{ border-color: {ACCENT}; }}

/* ---- 표 ---- */
[data-testid="stDataFrame"] {{ background: {SURFACE}; border-radius: {RAD}; overflow: hidden; }}

/* ---- 탭: 밑줄 하나 ---- */
[data-baseweb="tab-list"] {{ gap: 0.25rem; border-bottom: 1px solid {LINE}; }}
button[data-baseweb="tab"] {{ padding: 0.5rem 0.9rem; font-weight: 600; color: {MUTED}; }}
button[data-baseweb="tab"][aria-selected="true"] {{ color: {HEADING}; }}
[data-baseweb="tab-highlight"] {{ background-color: {HEADING}; height: 2px; }}
[data-baseweb="tab-border"] {{ display: none; }}
[data-baseweb="tab-panel"] {{ padding-top: 1rem; }}
/* 묶음 화면의 탭 줄: 머리 띠에 이어 붙은 흰 줄, 고른 탭은 먹색 글자와 밑줄 */
[class*="st-key-hubtab_"] > div > [role="tablist"] {{ gap: 1.6rem; border-bottom: 1px solid #C3CEDD; }}
[class*="st-key-hubtab_"] > div > [role="tablist"] [role="tab"] {{ padding: 0.35rem 0 0.75rem; border-radius: 0; background: transparent !important; color: {MUTED}; min-height: 0; border: 0 !important; box-shadow: none; }}
[class*="st-key-hubtab_"] > div > [role="tablist"] [role="tab"] p {{ font-size: 0.98rem; font-weight: 600; color: inherit; }}
[class*="st-key-hubtab_"] > div > [role="tablist"] [role="tab"]:hover {{ color: {HEADING}; }}
[class*="st-key-hubtab_"] > div > [role="tablist"] [role="tab"][aria-selected="true"] {{ color: {INK_LINE}; box-shadow: inset 0 -3px 0 {INK_LINE} !important; }}
[class*="st-key-hubtab_"] > div > [role="tablist"] [role="tab"][aria-selected="true"] p {{ font-weight: 750; }}
[class*="st-key-hubtab_"] > div > [role="tablist"] [role="tab"]::after, [class*="st-key-hubtab_"] > div > [role="tablist"] [role="tab"]::before {{ display: none !important; }}
[class*="st-key-hubtab_"] > div > [role="tablist"] > :not([role="tab"]) {{ display: none; }}
.stMainBlockContainer:has([class*="st-key-hubtab_"]):not(:has([data-testid="stColumn"] [class*="st-key-hubtab_"])) [data-testid="stLayoutWrapper"]:has(> .st-key-topbar) {{ border-bottom: 0; }}
.stMainBlockContainer [class*="st-key-hubtab_"]:not([data-testid="stColumn"] *) > div > [role="tablist"] {{ background: {SURFACE}; margin: -1.2rem calc(var(--pad) * -1) 0; padding-inline: var(--pad); width: calc(100% + var(--pad) * 2); max-width: none; box-sizing: border-box; }}
/* 면 밖에 놓인 차트도 흰 카드 위에 (회색 바탕에 그대로 뜨지 않게) */
.stMainBlockContainer [data-testid="stElementContainer"]:has([data-testid="stVegaLiteChart"]):not([class*="st-key-panel-"] *):not(.is-panel *) {{
  background: {SURFACE}; border: 1px solid {LINE}; border-radius: {RAD}; padding: 0.9rem 1rem 0.6rem; }}

/* ---- 나란한 칸: 아래 끝을 항상 맞춘다 (마지막 카드가 남는 높이를 채운다) ---- */
[data-testid="stColumn"] > [data-testid="stVerticalBlock"]:has(> [data-testid="stLayoutWrapper"] > :is([class*="st-key-panel-"], .is-panel)) {{ height: 100%; }}
[data-testid="stColumn"] > [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"]:last-child:has(> :is([class*="st-key-panel-"], .is-panel)) {{ flex: 1 1 auto; }}
[data-testid="stColumn"] > [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"]:last-child > :is([class*="st-key-panel-"], .is-panel) {{ height: 100%; }}
[data-testid="stLayoutWrapper"]:has(> [class*="st-key-task-"].is-panel) {{ align-self: stretch; }}
.st-key-req-cart {{ min-height: 18.15rem; }}      /* 왼쪽 거래처 카드와 같은 높이에서 시작 */
[class*="st-key-filterbar"] [data-testid="stColumn"] :is([data-testid="stDateInput"], [data-testid="stSelectbox"]) {{ max-width: none; }}      /* 칸을 나눈 조회 줄은 칸 폭을 채운다 */
/* ---- 작업 화면(desk): 두 카드를 창 높이에 맞춰 같은 크기로 두고, 긴 내용은 카드 안에서 넘긴다. 제목 줄은 위에 남는다 ---- */
@media (min-width: 901px) {{
  [class*="st-key-desk-"] {{ --desk: max(540px, calc(100dvh - 15.5rem)); }}
  .st-key-desk-talk {{ --desk: max(480px, calc(100dvh - 11.5rem)); }}
  [class*="st-key-desk-"] [data-testid="stColumn"] > [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"] > [class*="st-key-panel-"] {{ min-height: var(--desk); max-height: var(--desk); overflow-y: auto; scrollbar-width: thin; flex-wrap: nowrap; }}
  [class*="st-key-desk-"] [class*="st-key-panel-"] > * {{ flex-shrink: 0; }}
  [class*="st-key-desk-"] [class*="st-key-panel-"] > [data-testid="stLayoutWrapper"]:has(> [class*="st-key-head-"]) {{ position: sticky; top: 0; z-index: 5; background: {SURFACE}; border-radius: {RAD} {RAD} 0 0; }}
  .st-key-desk-training .st-key-tr_go {{ position: sticky; bottom: -0.9rem; z-index: 4; background: {SURFACE}; padding-block: 0.6rem 0.9rem; margin-bottom: -0.9rem; }}      /* 낮은 창에서도 만들기 버튼이 보이게 */
  .st-key-desk-talk [data-testid="stLayoutWrapper"]:has(> :is(.st-key-talkfeed, .st-key-rooms)) {{ flex: 1 1 0 !important; height: auto !important; min-height: 0; }}
  .st-key-desk-talk :is(.st-key-talkfeed, .st-key-rooms) {{ height: 100% !important; }}
  .st-key-panel-expreview > [data-testid="stElementContainer"] {{ flex: 1 1 auto; padding: 0; height: auto !important; min-height: 0; }}
  .st-key-panel-expreview {{ padding-bottom: 0; gap: 0; overflow: hidden !important; }}
  .st-key-panel-expreview iframe {{ height: calc(var(--desk) - 4.05rem) !important; border-radius: 0 0 {RAD} {RAD}; }}
  /* 에이전트 작업공간: 준비한 일이 길어도 오른쪽 묻기·기록이 화면을 채우며 따라온다 */
  [data-testid="stColumn"]:has(> [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"] > .st-key-panel-log) {{ position: sticky; top: 1rem; align-self: flex-start; }}
  [data-testid="stLayoutWrapper"]:has(> .st-key-chatbox-work) {{ height: max(260px, calc(100dvh - 34rem)) !important; }}
}}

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
[data-testid="stSidebar"] button[kind="primary"] {{ background: {SOFT} !important; color: {INK_LINE} !important; border-color: transparent; font-weight: 700; }}
[data-testid="stSidebar"] button[kind="primary"] p {{ font-weight: 700; }}
[data-testid="stSidebar"] button:is([kind="primary"], [kind="tertiary"]) {{ padding-inline: 0.7rem; border-width: 1px; border-style: solid; border-color: transparent; border-radius: 4px; }}   /* 고른 메뉴가 옆으로 밀리지 않게 안쪽 여백을 같게 */
[data-testid="stSidebar"] button[kind="secondary"] {{ background: {SIDE_HOVER}; color: {SIDE_TEXT}; border-color: transparent; }}
[data-testid="stSidebar"] [class*="st-key-rail_"] button {{ padding-inline: 0; justify-content: center; }}   /* 아이콘만 든 좁은 레일 버튼: 안쪽 여백이 크면 아이콘 칸이 줄어 잘린다 */
[data-testid="stSidebar"] [class*="st-key-rail_"] button[kind="primary"] {{ background: {TINT}; color: {ACCENT_DARK}; }}
[data-testid="stSidebar"] [class*="st-key-rail_"] button {{ min-height: 2.6rem; }}
[data-testid="stSidebar"] [class*="st-key-rail_"] button span[role="img"] {{ font-size: 1.3rem; line-height: 1; vertical-align: middle !important; }}   /* 아이콘만으로 찾는 레일이라 크게 */
[data-testid="stSidebar"] [class*="st-key-rail_"] button[kind="tertiary"] {{ color: {SUBTLE}; }}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"], [data-testid="stSidebar"] [data-testid="stCaptionContainer"] * {{ color: {SIDE_MUTED}; }}
[data-testid="stSidebar"] .nav-sec {{ font-size: 0.92rem; font-weight: 750; color: {INK_LINE}; letter-spacing: -0.01em; line-height: 1.3;
  margin: 0.75rem 0 0.2rem; padding: 0.85rem 0.7rem 0; border-top: 1px solid {LINE}; }}   /* 업무 구역 제목: 메뉴 글자와 크기·굵기·색을 다르게 */
[data-testid="stSidebar"] button {{ min-height: 2.15rem; padding-block: 0.2rem; }}
[data-testid="stSidebar"] button p {{ font-size: 0.92rem; }}
[data-testid="stSidebar"] button [data-testid="stIconMaterial"] {{ font-size: 1.15rem; color: {SUBTLE}; margin-right: 0.15rem; }}
[data-testid="stSidebar"] button[kind="primary"] [data-testid="stIconMaterial"] {{ color: {INK_LINE}; font-variation-settings: "FILL" 1; }}
[class*="st-key-leadrow"] {{ gap: 0.4rem !important; align-items: center; }}
[class*="st-key-leadrow"] [data-testid="stCaptionContainer"] p {{ color: {INK}; font-size: 0.9rem; }}
[class*="st-key-leadrow"] [data-testid="stPopover"] button {{ min-height: 1.6rem; padding: 0 0.5rem; font-size: 0.8rem; color: {ACCENT_DARK}; }}
[data-testid="stSidebar"] [data-testid="stExpander"] details {{ background: transparent; border: 0; box-shadow: none; }}   /* 메뉴 묶음은 테두리 없이 */
[data-testid="stSidebar"] [data-testid="stExpander"] summary {{ color: {INK}; padding-block: 0.4rem; }}
[data-testid="stSidebar"] [data-testid="stExpander"] summary:hover {{ color: {HEADING}; }}
[data-testid="stSidebar"] [data-baseweb="input"] {{ background: {PAPER}; border: 0; }}

/* ---- 첫 화면(home.start) ---- */
.st-key-kpis-home {{ gap: 0.75rem; align-items: stretch; }}
.task-head {{ font-size: 0.84rem; font-weight: 700; color: {INK_LINE}; }}
.st-key-task-headrow {{ background: {HEAD}; border-bottom: 0; padding-block: 0.45rem !important; margin-top: -0.6rem; }}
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
.week .d {{ border-radius: 4px; background: {PAPER}; padding: 0.45rem 0.5rem 0.5rem; min-height: 5.6rem; font-size: 0.78rem; color: {SUBTLE}; }}
.week .d.today {{ background: {TINT}; box-shadow: inset 0 0 0 1.5px {ACCENT}; }}
.week .d.off {{ background: transparent; box-shadow: inset 0 0 0 1px {LINE}; }}
.week .dn {{ display: flex; align-items: baseline; gap: 0.3rem; margin-bottom: 0.35rem; }}
.week .dn b {{ font-size: 1.15rem; color: {HEADING}; }}
.week .row {{ display: flex; justify-content: space-between; gap: 0.3rem; line-height: 1.6; font-size: 0.76rem; }}
.week .row b {{ color: {HEADING}; font-weight: 650; }}
.week .row b.hot {{ color: {DANGER}; }}
.week .note {{ color: {FAINT}; }}
.st-key-panel-agent [data-testid="stChatInput"] > div {{ background: {SURFACE}; border: 1px solid #D1D6DB; border-radius: {RAD}; }}
.st-key-panel-agent [data-testid="stChatMessage"] {{ padding: 0.5rem 0.65rem; }}

@media (max-width: 640px) {{
  .st-key-panel-tasks [data-testid="stSegmentedControl"] {{ overflow-x: auto; }}
  .st-key-task-headrow {{ display: none; }}      /* 줄이 세로로 쌓이는 폭에서는 열 이름이 의미가 없다 */
  .stMainBlockContainer:not(:has(.st-key-staffnav)):not(:has(.st-key-lp-hero)) {{ padding-top: 3.8rem; }}      /* 위쪽 로고와 제목이 겹치지 않게 */
  [data-testid="stLayoutWrapper"]:has(> .st-key-topbar) {{ margin-top: -3.8rem; }} .st-key-topbar {{ padding-top: 3.9rem; }}
  [class*="st-key-kpirow-"] > [data-testid="stLayoutWrapper"]:first-child:nth-last-child(n+3),
  .st-key-kpis-home > [data-testid="stLayoutWrapper"]:first-child {{ flex: 1 1 100% !important; }}      /* 대표 지표는 한 줄을 다 쓴다 */
}}

/* ---- 창 높이 채우기: 고정 높이 칸들을 창 아래 끝까지 늘려 하단에 빈 회색 띠가 남지 않게 ---- */
.st-key-agent-dock {{ position: sticky; top: 1rem; }}
[data-testid="stLayoutWrapper"]:has(> .st-key-chatbox-dock) {{ height: max(280px, calc(100dvh - 22.6rem)) !important; flex: 0 0 max(280px, calc(100dvh - 22.6rem)) !important; }}
.st-key-chatbox-dock {{ height: 100% !important; }}
[data-testid="stLayoutWrapper"]:has(> .st-key-chatbox-page) {{ height: max(300px, calc(100dvh - 22rem)) !important; flex: 0 0 max(300px, calc(100dvh - 22rem)) !important; }}
.st-key-chatbox-page {{ height: 100% !important; }}
[data-testid="stLayoutWrapper"]:has(> .st-key-task-body) {{ height: max(300px, calc(100dvh - 25.2rem)) !important; flex: 0 0 max(300px, calc(100dvh - 25.2rem)) !important; }}
.st-key-task-body {{ height: 100% !important; }}
[data-testid="stLayoutWrapper"]:has(> .st-key-chatbox-home) {{ height: max(90px, calc(100dvh - 44.25rem)) !important; flex: 0 0 max(90px, calc(100dvh - 44.25rem)) !important; }}   /* 아래 끝을 왼쪽 할 일 칸과 맞춘다 */
.st-key-chatbox-home {{ height: 100% !important; }}
[data-testid="stLayoutWrapper"]:has(> .st-key-toc-body) {{ height: max(260px, calc(100dvh - 34.4rem)) !important; flex: 0 0 max(260px, calc(100dvh - 34.4rem)) !important; }}
.st-key-toc-body {{ height: 100% !important; }}
table.toc {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; }}
table.toc th {{ position: sticky; top: 0; background: {HEAD}; color: {INK_LINE}; font-size: 0.84rem; font-weight: 700; text-align: left; padding: 0.45rem 0.6rem; border-bottom: 1px solid {LINE}; }}
table.toc td {{ padding: 0.5rem 0.6rem; border-bottom: 1px solid #F2F4F6; color: {HEADING}; }}
table.toc td.pg {{ width: 7rem; color: {MUTED}; white-space: nowrap; font-variant-numeric: tabular-nums; }}
table.toc td.rl {{ width: 9rem; color: {SUBTLE}; white-space: nowrap; }}
.side-label {{ font-size: 0.8rem; font-weight: 600; color: {MUTED}; padding-top: 0.4rem; border-top: 1px solid {LINE}; margin-top: 0.2rem; }}
.st-key-panel-topics [data-testid="stRadio"] label {{ padding: 0.35rem 0.5rem; border-radius: 4px; width: 100%; }}
.st-key-panel-topics [data-testid="stRadio"] label:has(input:checked) {{ background: {TINT}; color: {ACCENT_DARK}; font-weight: 600; }}
.st-key-panel-topics [data-testid="stRadio"] [role="radiogroup"] {{ gap: 0.1rem; }}
.st-key-panel-topics button, .st-key-panel-brief button[kind="tertiary"] {{ justify-content: flex-start; min-height: 2.1rem; padding: 0.2rem 0.5rem; color: {INK}; }}
.st-key-panel-topics button:hover, .st-key-panel-brief button[kind="tertiary"]:hover {{ background: {PAPER}; color: {ACCENT_DARK}; }}
.st-key-panel-topics button > div, .st-key-panel-brief button[kind="tertiary"] > div {{ justify-content: flex-start; width: 100%; }}
.st-key-panel-topics button p, .st-key-panel-brief button[kind="tertiary"] p {{ text-align: left; white-space: normal; }}
.st-key-panel-brief [data-testid="stMetric"] {{ padding-block: 0.15rem; }}
.alert-row {{ font-size: 0.9rem; line-height: 1.45; padding: 0.45rem 0; border-bottom: 1px solid #F2F4F6; }}
.alert-row b.hot {{ color: {DANGER}; }} .alert-row b.warn {{ color: {WARN}; }} .alert-row span {{ color: {MUTED}; font-size: 0.82rem; }}
[data-testid="stSidebarHeader"] {{ height: auto !important; min-height: 4.9rem; padding-top: 0.75rem !important; padding-bottom: 0.4rem !important; }}
[data-testid="stSidebarHeader"] img, [data-testid="stSidebarLogo"] {{ height: 3.6rem !important; max-width: 11rem; object-fit: contain; }}   /* ORDO 로고가 읽히게 */
/* ---- 에이전트: 목표 상태 · 준비한 일 · 작업 기록 ---- */
.mi {{ font-family: "Material Symbols Rounded"; font-weight: 400; line-height: 1; }}
.goals {{ display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 10px; }}
.goal {{ {PANEL} display: flex; gap: 0.7rem; align-items: center; padding: 0.95rem 1rem; }}
.goal .mi {{ font-size: 1.55rem; color: {FAINT}; }}
.goal .g {{ font-size: 0.82rem; color: {MUTED}; line-height: 1.35; }}
.goal .s {{ font-weight: 700; color: {HEADING}; margin-top: 0.1rem; }}
.goal.ask .mi, .goal.run .mi, .goal.hot .mi {{ color: {INK_LINE}; }} .goal.ask .s {{ color: {ACCENT_DARK}; }} .goal.hot .s {{ color: {DANGER}; }}
[class*="st-key-plan-"] {{ {PANEL} padding: 1.1rem 1.2rem; gap: 0.75rem; }}
.plan {{ display: flex; gap: 0.8rem; }} .plan > .mi {{ font-size: 1.5rem; color: {INK_LINE}; margin-top: 0.1rem; }} .plan.run > .mi {{ color: {FAINT}; }}
.plan .pt {{ font-size: 1.1rem; font-weight: 700; color: {HEADING}; line-height: 1.45; }}
.plan .pw {{ color: {SUBTLE}; line-height: 1.55; margin-top: 0.15rem; }}
.plan .ptag {{ font-size: 0.76rem; font-weight: 650; color: {SUBTLE}; background: {SIDE_HOVER}; border-radius: 6px; padding: 0.12rem 0.45rem; margin-left: 0.5rem; white-space: nowrap; vertical-align: 2px; }}
.plan.hot .ptag {{ color: {DANGER}; background: #FDECEC; }}
.planbody {{ color: {INK}; line-height: 1.6; font-size: 0.93rem; }} .planbody .ph {{ font-weight: 700; color: {HEADING}; margin: 0.8rem 0 0.3rem; }} .planbody .ph:first-child {{ margin-top: 0; }}
.planbody ul, .planbody ol {{ margin: 0; padding-left: 1.2rem; }}
.planbody .opt {{ display: flex; gap: 0.55rem; padding: 0.4rem 0; color: {MUTED}; }} .planbody .opt .mi {{ font-size: 1.2rem; color: {FAINT}; margin-top: 0.15rem; }}
.planbody .opt.on, .planbody .opt.on b {{ color: {HEADING}; }} .planbody .opt.on .mi {{ color: {ACCENT}; }}
[data-testid="stLayoutWrapper"]:has(> .st-key-chatbox-work) {{ height: 320px; flex: 0 0 auto !important; }}
.st-key-chatbox-work {{ height: 100% !important; }}
[class*="st-key-hplan-"] {{ padding: 0.15rem 0 0.7rem; border-bottom: 1px solid #F2F4F6; flex-wrap: nowrap !important; }} [class*="st-key-hplan-"] .pt {{ font-size: 0.98rem; }} [class*="st-key-hplan-"] .pw {{ font-size: 0.86rem; }}
.alog {{ height: 13rem; overflow-y: auto; font-size: 0.88rem; line-height: 1.5; color: {INK}; }}
.alog > div {{ display: grid; grid-template-columns: 5.4rem 4.4rem 1fr; gap: 0.5rem; padding: 0.5rem 0; border-bottom: 1px solid #F2F4F6; }}
.alog .t {{ color: {MUTED}; font-variant-numeric: tabular-nums; }} .alog b {{ font-weight: 650; color: {SUBTLE}; }} .alog b.v {{ color: {ACCENT_DARK}; }}
@media (max-width: 1100px) {{ .goals {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
/* ---- 시험지 고르기: 항목 이름은 굵게, 범위는 한 줄에 하나씩 고르게 벌린다 ---- */
.st-key-panel-exform {{ gap: 1.15rem; }}
.st-key-panel-exform [data-testid="stWidgetLabel"] p {{ font-size: 0.9rem; font-weight: 700; color: {INK_LINE}; }}
.st-key-panel-exform [data-testid="stRadio"] [role="radiogroup"] {{ gap: 0; width: 100%; border: 1px solid {LINE}; border-radius: {RAD}; }}
.st-key-panel-exform [data-testid="stRadio"] {{ width: 100%; }} .st-key-panel-exform [data-testid="stElementContainer"]:has([data-testid="stRadio"]) {{ width: 100% !important; }}
.st-key-panel-exform [data-testid="stRadioOption"] {{ width: 100%; box-sizing: border-box; margin: 0; padding: 0.6rem 0.85rem; align-items: center; }}
.st-key-panel-exform [role="radiogroup"] > div {{ width: 100%; border-bottom: 1px solid {LINE}; }} .st-key-panel-exform [role="radiogroup"] > div:last-child {{ border-bottom: 0; }}
.st-key-panel-exform [data-testid="stRadioOption"]:has(input:checked) {{ background: {SOFT}; }}
.st-key-panel-exform [data-testid="stRadioOption"] p, .st-key-panel-exform [data-testid="stCheckbox"] p {{ font-size: 0.95rem; line-height: 1.4; color: {HEADING}; }} .st-key-panel-exform [data-testid="stRadioOption"]:has(input:checked) p {{ font-weight: 650; }}
.st-key-head-expreview button {{ min-height: 2.2rem; padding-block: 0.2rem; }}
/* ---- 에이전트 대화: 묻는 글은 오른쪽 칸, 답은 흰 종이에 그대로 ---- */
.ask-me {{ display: flex; justify-content: flex-end; margin: 0.9rem 0 0.2rem; }}
.ask-me span {{ background: {HEAD}; color: {HEADING}; border-radius: 12px 4px 12px 12px; padding: 0.6rem 0.9rem; max-width: 84%; line-height: 1.5; white-space: pre-wrap; overflow-wrap: anywhere; }}
.ask-hello {{ color: {SUBTLE}; line-height: 1.6; padding: 0.2rem 0 0.3rem; }}
.ask-wait {{ color: {SUBTLE}; font-size: 0.92rem; display: flex; align-items: center; gap: 0.6rem; padding: 0.4rem 0; }}
.ask-wait i {{ width: 0.9rem; height: 0.9rem; border: 2px solid {LINE}; border-top-color: {INK_LINE}; border-radius: 50%; animation: ask-spin 0.8s linear infinite; flex: none; }}
@keyframes ask-spin {{ to {{ transform: rotate(1turn); }} }}
[class*="st-key-ans-chatbox"] {{ gap: 0.35rem; }}
[class*="st-key-ans-chatbox"] [data-testid="stMarkdownContainer"] {{ line-height: 1.68; color: {INK}; }} [class*="st-key-ans-chatbox"] [data-testid="stMarkdownContainer"] strong {{ color: {HEADING}; }}
[class*="st-key-ans-chatbox"] button[kind="tertiary"] {{ min-height: 2rem; padding: 0 0.6rem 0 0; color: {ACCENT_DARK}; }}
[class*="st-key-ans-chatbox"] [data-testid="stExpander"] details {{ border: 0; background: transparent; }}
[class*="st-key-ans-chatbox"] [data-testid="stExpander"] summary {{ padding: 0.2rem 0; min-height: 0; color: {MUTED}; }} [class*="st-key-ans-chatbox"] [data-testid="stExpander"] summary p {{ font-size: 0.84rem; }}
[class*="st-key-ans-chatbox"] [data-testid="stExpanderDetails"] {{ background: #F5F7FA; border-radius: {RAD}; padding: 0.7rem 0.9rem; font-size: 0.86rem; }} [class*="st-key-ans-chatbox"] [data-testid="stExpanderDetails"] * {{ font-size: 0.86rem; }}
[data-testid="stChatInput"] > div {{ background: {SURFACE}; border: 1px solid #B0B8C1; border-radius: 8px; }} [data-testid="stChatInput"] > div:focus-within {{ border-color: {ACCENT}; }}
/* 서랍: 대화가 남는 높이를 모두 쓰고 입력칸은 맨 아래에 붙는다 */
[data-testid="stDialog"] [role="dialog"]:has(.st-key-chatbox-drawer) {{ border-radius: 0; }}
[data-testid="stLayoutWrapper"]:has(> .st-key-chatbox-drawer) {{ height: calc(100dvh - 11.5rem) !important; flex: 0 0 auto !important; }}
[data-testid="stVerticalBlock"]:has(> .st-key-asktop-chatbox-drawer) > [data-testid="stLayoutWrapper"]:has(> .st-key-chatbox-drawer), [data-testid="stVerticalBlock"]:has(> [data-testid="stLayoutWrapper"] > .st-key-asktop-chatbox-drawer) > [data-testid="stLayoutWrapper"]:has(> .st-key-chatbox-drawer) {{ height: calc(100dvh - 15rem) !important; }}
.st-key-chatbox-drawer {{ height: 100% !important; }}
/* ---- 새 소식 알림 창 (오른쪽 아래) ---- */
.st-key-notify {{ position: fixed; right: 1.4rem; bottom: 1.4rem; z-index: 1000; width: 21rem !important; gap: 0.6rem; }}
[class*="st-key-ncard-"] {{ background: {SURFACE}; border-radius: 8px; padding: 1rem 1.1rem 0.9rem; gap: 0.6rem; box-shadow: 0 10px 32px rgba(25, 31, 40, 0.18); animation: nc-in 0.32s cubic-bezier(0.16, 1, 0.3, 1); }}
@keyframes nc-in {{ from {{ transform: translateX(30%); opacity: 0; }} to {{ transform: none; opacity: 1; }} }}
@media (prefers-reduced-motion: reduce) {{ [class*="st-key-ncard-"] {{ animation: none; }} }}
.nc {{ display: flex; gap: 0.7rem; align-items: flex-start; }} .nc .pic {{ width: 2.4rem; height: 2.4rem; border-radius: {RAD}; background: {TINT}; color: {ACCENT_DARK}; display: grid; place-items: center; font-size: 1.35rem; flex: none; }}
.nc .h {{ font-weight: 700; color: {HEADING}; }} .nc .b {{ color: {SUBTLE}; font-size: 0.92rem; line-height: 1.45; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }}
/* ---- 이 화면에서 ORDO 가 본 것 ---- */
[class*="st-key-brief-"] {{ background: {SOFT}; border: 1px solid #A9B9CF; border-radius: {RAD}; padding: 0.95rem 1.2rem; gap: 0.5rem; }}
[class*="st-key-brief-"] button {{ flex: none; }} @media (max-width: 900px) {{ [class*="st-key-brief-"] {{ flex-wrap: wrap !important; }} }}
.brief {{ display: flex; gap: 0.75rem; }} .brief .mi {{ font-size: 1.45rem; color: {INK_LINE}; margin-top: 0.05rem; }}
.brief .h {{ font-size: 1.05rem; font-weight: 700; color: {HEADING}; line-height: 1.45; }} .brief .b {{ color: {SUBTLE}; line-height: 1.55; }}
/* ---- 월간 근무표: 이름·합계·날짜 고정, 휴무는 회색, 연차·대휴는 파랑 글자, 주말 열은 옅은 회색 ---- */
.roster-legend {{ display: flex; flex-wrap: wrap; align-items: center; gap: 0.35rem 0.5rem; font-size: 0.82rem; color: {SUBTLE}; }}
.roster-legend .k {{ display: inline-flex; align-items: center; justify-content: center; min-width: 2.6rem; height: 1.5rem; padding: 0 0.4rem; border: 1px solid {LINE}; border-radius: 6px; background: {SURFACE}; color: {HEADING}; font-weight: 600; margin-left: 0.5rem; }}
.roster-legend .k.off {{ background: #F2F4F6; color: #8B95A1; }} .roster-legend .k.leave {{ background: {SURFACE}; color: {ACCENT_DARK}; }}
.roster-legend .k.na {{ background: #F2F4F6; border-color: #F2F4F6; }}
.roster-legend em {{ font-style: normal; color: {FAINT}; margin-left: auto; }}
.roster {{ max-height: calc(100dvh - 20rem); min-height: 320px; overflow: auto; background: {SURFACE}; border: 1px solid {LINE}; border-radius: {RAD}; }}
.roster table {{ border-collapse: separate; border-spacing: 0; font-size: 0.84rem; min-width: 100%; }}
.roster th, .roster td {{ border-bottom: 1px solid #F2F4F6; border-right: 1px solid #F2F4F6; white-space: nowrap; }}
.roster thead th {{ position: sticky; top: 0; z-index: 2; background: {HEAD}; border-bottom: 1px solid #C3CEDD; border-right-color: #CBD5E3; font-weight: 650; color: {INK_LINE}; padding: 0.4rem 0.2rem; }}
.roster th.d {{ min-width: 3.4rem; text-align: center; line-height: 1.15; }}
.roster th.d b {{ display: block; font-size: 0.95rem; color: {INK_LINE}; }} .roster th.d span {{ font-size: 0.72rem; font-weight: 500; }}
.roster th.d.we span {{ color: {ACCENT_DARK}; }}
.roster thead th.now {{ background: {INK_LINE}; }} .roster th.now b, .roster th.now span {{ color: #FFFFFF !important; }}
.roster .nm {{ position: sticky; left: 0; z-index: 1; background: {SURFACE}; text-align: left; padding: 0.35rem 0.8rem; min-width: 7.5rem; border-right: 1px solid {LINE}; }}
.roster thead .nm, .roster thead .tot {{ z-index: 3; background: {HEAD}; }}
.roster .nm b {{ display: block; color: {HEADING}; font-weight: 600; }} .roster .nm span {{ font-size: 0.74rem; color: {FAINT}; }}
.roster .tot {{ position: sticky; right: 0; z-index: 1; background: {SURFACE}; text-align: right; padding: 0.35rem 0.8rem; border-left: 1px solid {LINE}; min-width: 4.5rem; }}
.roster .tot b {{ display: block; color: {HEADING}; }} .roster .tot span {{ font-size: 0.74rem; color: {FAINT}; }}
.roster td.c {{ text-align: center; padding: 0 0.25rem; height: 2.6rem; color: {HEADING}; font-weight: 500; font-variant-numeric: tabular-nums; }}
.roster td.c.we {{ background: #F9FAFB; }}
.roster td.c.now {{ background: #F4F8FF; }}
.roster td.c.off {{ color: #B0B8C1; font-weight: 400; }}
.roster td.c.leave {{ color: {ACCENT_DARK}; font-weight: 650; }}   /* 연차·대휴는 글자 색으로만 (칸을 칠하면 형광펜처럼 보인다) */
.roster td.c.na {{ background: #F7F8FA; }}
/* ORDO 가 바꾼 칸: 굵은 테두리 대신 글자 색 + 칸 아래 짧은 선 */
.roster td.c.ordo-add {{ color: {ACCENT_DARK}; font-weight: 700; box-shadow: inset 0 -2px 0 {ACCENT}; }}
.roster td.c.ordo-cut {{ color: {FAINT}; text-decoration: line-through; box-shadow: inset 0 -2px 0 #B0B8C1; }}
.roster-legend .k.ordo-add {{ color: {ACCENT_DARK}; box-shadow: inset 0 -2px 0 {ACCENT}; }} .roster-legend .k.ordo-cut {{ color: {FAINT}; text-decoration: line-through; box-shadow: inset 0 -2px 0 #B0B8C1; }}
.roster tbody tr:not(.sec):hover td {{ background-color: #F7F9FC; }}
.roster tr.sec td {{ background: #F2F4F6; color: {INK}; font-weight: 700; font-size: 0.82rem; height: auto; padding-block: 0.4rem; border-top: 1px solid {LINE}; border-bottom: 1px solid {LINE}; }}
.roster tr.pt .nm {{ background: #F9FAFB; }}   /* PT 묶음은 이름 칸을 옅은 회색으로 직원과 구분 */
.roster tfoot td {{ position: sticky; bottom: 0; z-index: 1; background: #F9FAFB; border-top: 1px solid {LINE}; font-weight: 700; color: {HEADING}; padding-block: 0.45rem; }}
.roster tfoot .nm, .roster tfoot .tot {{ z-index: 3; background: #F9FAFB; color: {MUTED}; font-size: 0.8rem; }}
/* (Streamlit 은 높이 칸의 바깥 래퍼에 flex: 0 0 <높이>px 를 박아 두므로 래퍼 쪽을 바꿔야 한다) */

/* ---- 모션: 차트는 새로 그려질 때 한 번 왼쪽부터 펼쳐진다. 숫자 모션은 MOTION_JS ---- */
@keyframes ordo-reveal {{ from {{ clip-path: inset(0 100% 0 0); }} to {{ clip-path: inset(0 0 0 0); }} }}
@media (prefers-reduced-motion: no-preference) {{
  .stMainBlockContainer [data-testid="stVegaLiteChart"] > :is(svg, canvas) {{ animation: ordo-reveal 0.7s cubic-bezier(0.16, 1, 0.3, 1); }}
}}

/* style 만 담은 st.html 이 빈 줄을 만들지 않게 */
[data-testid="stHtml"]:has(> style), [data-testid="stHtml"]:has(> script) {{ display: none; }}
[data-testid="stElementContainer"]:has(> [data-testid="stHtml"] > script) {{ display: none; }}
"""


LOGIN_CSS = f"""
/* ---- 로그인 전 첫 화면: 소개 홈페이지. 이 화면에서만 주입한다 ---- */
[data-testid="stHeader"] {{ display: none; }}
html {{ scroll-behavior: smooth; }}
.stApp {{ background: {SURFACE}; }}
.stMainBlockContainer {{ padding: 0 !important; max-width: none !important; }}
.stMainBlockContainer > [data-testid="stVerticalBlock"] {{ gap: 0; }}
.lp-wrap {{ max-width: 1180px; margin: 0 auto; padding: 0 2rem; }}

.lp-nav {{ background: {SURFACE}; border-bottom: 1px solid {LINE}; }}
.lp-nav .lp-wrap {{ display: flex; align-items: center; gap: 2.5rem; height: 4.25rem; }}
.lp-brand img {{ height: 3.5rem; display: block; }}
.lp-links {{ display: flex; gap: 1.75rem; margin-right: auto; }}
.lp-links a, .lp-foot a {{ color: {INK}; text-decoration: none; font-size: 0.95rem; font-weight: 600; }}
.lp-links a:hover {{ color: {ACCENT_DARK}; }}
.lp-cta {{ background: {HEADING}; color: #FFFFFF !important; text-decoration: none; font-weight: 700; font-size: 0.92rem; padding: 0.55rem 1.15rem; border-radius: 8px; }}
.lp-cta:hover {{ background: #333D4B; }}

.st-key-lp-hero {{ max-width: 1180px; margin: 0 auto; padding: clamp(3rem, 9vh, 6rem) 2rem clamp(3rem, 8vh, 5rem); box-sizing: border-box; }}
.lp-hero-copy h1 {{ margin: 0 0 1.25rem; padding: 0; color: {HEADING}; font-size: clamp(2.3rem, 4.2vw, 3.5rem); font-weight: 800; line-height: 1.22; letter-spacing: -0.03em; }}
.lp-lead {{ margin: 0 0 2rem; color: {SUBTLE}; font-size: 1.08rem; line-height: 1.75; max-width: 34rem; }}
.lp-who {{ display: grid; grid-template-columns: 1fr 1fr; gap: 0.9rem; max-width: 36rem; }}
.lp-who article {{ background: #F7F8FA; border: 1px solid {LINE}; border-radius: 14px; padding: 1.15rem 1.2rem 1.1rem; }}
.lp-who header {{ display: flex; align-items: center; gap: 0.75rem; padding-bottom: 0.85rem; margin-bottom: 0.8rem; border-bottom: 1px solid {LINE}; }}
.lp-who i {{ display: inline-flex; align-items: center; justify-content: center; width: 2.6rem; height: 2.6rem; flex: none; border-radius: 10px; background: {HEADING}; color: #FFFFFF; }}
.lp-who article:nth-child(2) i {{ background: {ACCENT}; }}
.lp-who b {{ display: block; color: {HEADING}; font-size: 1.08rem; font-weight: 700; }}
.lp-who span {{ color: {MUTED}; font-size: 0.84rem; }}
.lp-who ul {{ list-style: none; margin: 0; padding: 0; display: grid; gap: 0.45rem; }}
.lp-who li {{ position: relative; padding-left: 1.1rem; color: {INK}; font-size: 0.92rem; line-height: 1.45; }}
.lp-who li::before {{ content: ""; position: absolute; left: 0.1rem; top: 0.55em; width: 0.4rem; height: 0.4rem; border-radius: 2px; background: {ACCENT}; }}

@media (max-width: 640px) {{   /* 휴대폰: 로그인 상자를 맨 위로, 소개는 그 아래 짧게 */
  .lp-nav .lp-wrap {{ height: 3.5rem; padding: 0 1.1rem; }}
  .lp-links, .lp-cta {{ display: none !important; }}
  .lp-brand img {{ height: 44px; }}
  .st-key-lp-hero {{ padding: 1.1rem 1rem 2rem; }}
  .st-key-lp-hero [data-testid="stHorizontalBlock"] {{ flex-direction: column-reverse !important; gap: 1.75rem; }}
  .st-key-lp-hero [data-testid="stColumn"] {{ width: 100% !important; flex: 1 1 100% !important; min-width: 0; }}
  .st-key-login-box {{ max-width: none !important; margin: 0 !important; padding: 1.4rem 1.2rem 1.2rem !important; box-shadow: none !important; border-radius: 8px; }}
  .login-head h1 {{ font-size: 1.35rem !important; }}
  .lp-hero-copy h1 {{ font-size: 1.6rem; margin-bottom: 0.75rem; }}
  .lp-lead {{ font-size: 0.95rem !important; }}
  .lp-who {{ display: none; }}
  .lp-sec {{ padding: 2.5rem 1.1rem !important; }}
  .st-key-login-box [data-testid="stTextInputRootElement"] input {{ font-size: 16px; }}   /* iOS 가 입력할 때 화면을 확대하지 않게 */
}}
.st-key-login-box {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 8px; padding: 2rem 2rem 1.75rem; box-shadow: 0 12px 32px rgba(25,31,40,0.07); gap: 0.6rem; max-width: 26rem; margin-left: auto; }}
.login-head h1 {{ margin: 0 0 0.4rem; padding: 0; font-size: 1.7rem; font-weight: 700; color: {HEADING}; letter-spacing: -0.02em; }}
.st-key-login-box [data-testid="InputInstructions"] {{ display: none; }}
.st-key-login-box [data-testid="stForm"] {{ border: 0; padding: 0; background: transparent; }}
.st-key-login-box [data-testid="stForm"] [data-testid="stVerticalBlock"] {{ gap: 0.9rem; }}
.st-key-login-box [data-testid="stWidgetLabel"] p {{ font-size: 0.87rem; font-weight: 600; color: {INK}; }}
.st-key-login-box [data-testid="stTextInputRootElement"] {{ min-height: 2.9rem; }}
.st-key-login-box [data-baseweb="input"] {{ background: {PAPER}; border: 0; }}
.st-key-login-box [data-testid="stTextInputRootElement"]:focus-within {{ box-shadow: 0 0 0 2px {ACCENT}; }}
.st-key-login-box [data-testid="stFormSubmitButton"] button {{ min-height: 3rem; margin-top: 0.4rem; }}
.st-key-login-box [data-testid="stFormSubmitButton"] button p {{ font-size: 1rem; font-weight: 650; }}

.lp-sec {{ padding: clamp(3.5rem, 9vh, 5.5rem) 0; border-top: 1px solid {LINE}; scroll-margin-top: 4.25rem; }}
.lp-sec.alt {{ background: #F7F8FA; }}
.lp-sec h2 {{ margin: 0 0 2.25rem; padding: 0; color: {HEADING}; font-size: clamp(1.6rem, 2.6vw, 2.15rem); font-weight: 800; letter-spacing: -0.02em; }}
.lp-grid3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.25rem; }}
.lp-grid3 article {{ border-top: 2px solid {HEADING}; padding-top: 1.25rem; }}
.lp-grid3 h3 {{ margin: 0 0 0.6rem; padding: 0; color: {HEADING}; font-size: 1.25rem; font-weight: 700; }}
.lp-grid3 p {{ margin: 0; color: {SUBTLE}; line-height: 1.7; font-size: 0.97rem; }}
.lp-mods {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.25rem; }}
.lp-mods article {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: {RAD}; padding: 1.5rem 1.5rem 1.25rem; }}
.lp-mods header {{ border-bottom: 1px solid {LINE}; padding-bottom: 1rem; margin-bottom: 1rem; }}
.lp-mods header b {{ display: block; color: {HEADING}; font-size: 1.3rem; font-weight: 700; letter-spacing: -0.01em; }}
.lp-mods header span {{ color: {MUTED}; font-size: 0.85rem; }}
.lp-mods dl {{ margin: 0; padding: 0; display: grid; grid-template-columns: 2.6rem 1fr; row-gap: 0.75rem; }}
.lp-mods dt {{ margin: 0; padding-left: 0; color: {ACCENT_DARK}; font-weight: 700; font-size: 0.85rem; padding-top: 0.1rem; }}
.lp-mods dd {{ margin: 0; color: {INK}; font-size: 0.93rem; line-height: 1.65; }}
.lp-facts {{ display: grid; grid-template-columns: repeat(4, 1fr); border: 1px solid {LINE}; border-radius: {RAD}; overflow: hidden; }}
.lp-facts div {{ padding: 1.5rem 1.5rem 1.35rem; border-right: 1px solid {LINE}; }}
.lp-facts div:last-child {{ border-right: 0; }}
.lp-facts b {{ display: block; color: {HEADING}; font-size: 2rem; font-weight: 800; letter-spacing: -0.02em; font-variant-numeric: tabular-nums; }}
.lp-facts span {{ display: block; color: {HEADING}; font-weight: 700; margin: 0.2rem 0 0.35rem; }}
.lp-facts em {{ font-style: normal; color: {MUTED}; font-size: 0.87rem; line-height: 1.5; }}
.lp-foot {{ border-top: 1px solid {LINE}; padding: 1.75rem 0 2.25rem; }}
.lp-foot .lp-wrap {{ display: flex; align-items: center; gap: 1.5rem; }}
.lp-foot img {{ height: 3rem; }} .lp-foot span {{ color: {MUTED}; font-size: 0.85rem; margin-right: auto; }}

@media (max-width: 900px) {{
  .lp-links {{ display: none; }} .lp-nav .lp-wrap {{ justify-content: space-between; }}
  .st-key-lp-hero {{ padding: 2.25rem 1.25rem; }} .lp-wrap {{ padding: 0 1.25rem; }}
  .st-key-login-box {{ max-width: none; margin: 0; padding: 1.5rem 1.25rem; }}
  .st-key-lp-hero [data-testid="stHorizontalBlock"] {{ gap: 1.5rem; }} .lp-who {{ grid-template-columns: 1fr; }}
  .lp-grid3, .lp-mods {{ grid-template-columns: 1fr; }} .lp-facts {{ grid-template-columns: 1fr 1fr; }}
  .lp-facts div:nth-child(2n) {{ border-right: 0; }} .lp-facts div {{ border-bottom: 1px solid {LINE}; }}
  .lp-foot .lp-wrap {{ flex-wrap: wrap; }}
}}
"""


# 직원 시작 화면: 로그인한 뒤의 직원 앱(views/staff.py)과 같은 회색 바탕 · 먹색 인사 카드 · 흰 카드
STAFF_LOGIN_CSS = f"""
html {{ font-size: 13px !important; }}   /* 직원 앱과 같은 기준 크기 */
.stApp {{ background: #F2F4F6; }}
.st-key-staff-start {{ max-width: 480px; margin: 0 auto; padding: 1rem 1rem 2rem; box-sizing: border-box; gap: 0.8rem; }}
.ss-hero {{ position: relative; overflow: hidden; border-radius: 10px; background: {INK_LINE}; color: #FFFFFF; padding: 1.2rem 1.25rem; min-height: 10rem; box-sizing: border-box; }}
.ss-hero span {{ font-size: 1rem; font-weight: 600; }}
.ss-hero h1 {{ margin: 0.4rem 0 0; padding: 0; color: #FFFFFF; font-size: 1.75rem; font-weight: 800; line-height: 1.3; letter-spacing: -0.02em; }}
.ss-hero img {{ position: absolute; right: -0.4rem; bottom: -0.2rem; width: 9rem; }}
.st-key-staff-start .st-key-login-box {{ max-width: none !important; margin: 0 !important; border: 0; border-radius: 10px; box-shadow: none; padding: 1.3rem 1.2rem 1.1rem !important; }}
.st-key-staff-start [data-testid="stTextInputRootElement"] {{ min-height: 3.2rem; }}
.st-key-staff-start [data-testid="stTextInputRootElement"] input {{ font-size: 16px; }}
.st-key-staff-start [data-testid="stFormSubmitButton"] button {{ min-height: 3.3rem; }}
.ss-list {{ list-style: none; margin: 0; padding: 0.4rem 1.2rem !important; background: {SURFACE}; border-radius: 10px; }}
.ss-list li {{ display: flex; align-items: center; gap: 0.9rem; margin: 0; padding: 0.85rem 0; border-bottom: 1px solid #F2F4F6; }}
.ss-list li:last-child {{ border-bottom: 0; }}
.ss-list i {{ display: grid; place-items: center; width: 1.9rem; flex: none; }} .ss-list i svg {{ stroke: {INK_LINE}; }}
.ss-list b {{ display: block; color: {HEADING}; font-size: 1rem; font-weight: 700; }}
.ss-list span {{ color: {MUTED}; font-size: 0.87rem; }}
.st-key-to_admin {{ align-self: center; }}
"""


def inject_login(staff: bool = False):
    st.html(f"<style>{LOGIN_CSS}{STAFF_LOGIN_CSS if staff else ''}</style>")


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


# 지표 숫자는 처음 나타날 때 0 에서, 값이 바뀌면(기간·월을 바꿀 때) 이전 값에서 새 값으로 짧게 세어 올라간다.
# React 가 그린 글자 노드의 내용만 잠깐 바꾸고 끝나면 원래 글자로 돌려놓는다 — 원본 값·반올림·쉼표는 파이썬이 만든 그대로다.
# 움직임 줄이기 설정이거나 탭이 가려져 있으면 바로 최종 값을 보여 준다. 날짜·시각처럼 세면 이상한 값은 움직이지 않는다.
MOTION_JS = r"""<script>
(() => {
  if (window.__ordoCount) return; window.__ordoCount = true;
  const SEL = '.stMainBlockContainer [data-testid="stMetricValue"], .lp-facts b';
  const NUM = /^([+\-]?)(\d[\d,]*)(\.\d+)?(\s*(?:만원|억원|원|명|건|개월|개|일|%p|%|시간|곳|번|점|쪽|팩|박스|병)?)$/;
  const MS = 650, state = new WeakMap();
  const units = window.Highlight && CSS.highlights ? new Highlight() : null;
  if (units) CSS.highlights.set('ordo-unit', units);
  const textOf = el => { const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); return w.nextNode(); };
  const parse = t => { const m = NUM.exec(t.trim()); if (!m) return null;
    return {v: parseFloat((m[1] + m[2] + (m[3] || '')).replace(/,/g, '')), dec: m[3] ? m[3].length - 1 : 0, comma: m[2].includes(','), plus: m[1] === '+', unit: m[4]}; };
  const fmt = (v, p) => (p.plus && v >= 0 ? '+' : '') + v.toLocaleString('en-US', {minimumFractionDigits: p.dec, maximumFractionDigits: p.dec, useGrouping: p.comma || Math.abs(v) >= 1000 && p.comma}) + p.unit;
  const paint = (s, text) => {
    s.last = text; if (s.node.data !== text) s.node.data = text;
    if (!units) return;
    if (s.range) units.delete(s.range);
    const u = s.goal.unit.trim().length;
    if (u) { s.range = new Range(); s.range.setStart(s.node, text.length - u); s.range.setEnd(s.node, text.length); units.add(s.range); }
  };
  const run = (el, node, text) => {
    const goal = parse(text), old = state.get(el);
    if (old) { cancelAnimationFrame(old.raf); clearTimeout(old.timer); if (old.range && units) units.delete(old.range); }
    const label = el.closest('[data-testid="stMetric"]')?.querySelector('[data-testid="stMetricLabel"]')?.textContent || '';
    const s = {node, target: text, last: text, goal, label}; state.set(el, s);
    if (!goal) return;
    const from = old && old.goal && old.label === label && old.goal.unit === goal.unit ? old.goal.v : 0;
    if (document.hidden || matchMedia('(prefers-reduced-motion: reduce)').matches || from === goal.v) return paint(s, text);
    const t0 = performance.now(), mine = () => node.isConnected && node.data === s.last;
    const step = now => {
      if (!mine()) return;
      const k = Math.max(0, Math.min(1, (now - t0) / MS));
      if (k >= 1) return paint(s, text);
      paint(s, fmt(from + (goal.v - from) * (1 - Math.pow(1 - k, 4)), goal));
      s.raf = requestAnimationFrame(step);
    };
    paint(s, fmt(from, goal)); s.raf = requestAnimationFrame(step);
    s.timer = setTimeout(() => { if (mine()) paint(s, text); }, MS + 250);     // 프레임이 멈춰도 최종 값은 반드시 보인다
  };
  const scan = () => document.querySelectorAll(SEL).forEach(el => {
    const node = textOf(el); if (!node) return;
    const s = state.get(el);
    if (s && s.node === node && (node.data === s.last || node.data === s.target)) return;
    if (s && s.node !== node && node.data === s.target) { s.node = node; return paint(s, s.target); }
    run(el, node, node.data);
  });
  new MutationObserver(scan).observe(document.body, {childList: true, subtree: true, characterData: true}); scan();
})();
</script>"""


def inject():
    """모든 화면 맨 위에서 한 번 호출."""
    st.html(f"<style>{CSS}</style>")
    st.html(PANEL_JS, unsafe_allow_javascript=True)
    st.html(MOTION_JS, unsafe_allow_javascript=True)


def kpi_chip(label: str, index: int) -> str:
    """지표 라벨에서 어울리는 아이콘을 골라 회색 선 아이콘 HTML 로 만든다 (모르는 라벨은 일반 차트 아이콘)."""
    icon = next((ic for key, ic in ICONS if key in label), "analytics")
    fg, bg = CHIPS[index % len(CHIPS)]
    return f'<div class="kpi-chip" style="background:{bg};color:{fg}"><span>{icon}</span></div>'
