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
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * {{ color: {SUBTLE}; opacity: 1 !important; }}   /* 기본 캡션은 투명도 0.6이라 대비가 낮다. 회색 바탕 위에서도 4.5:1 이 넘게 진한 회색 */
/* 안내·완료 상자는 정상 상태라 파랑·초록을 입히지 않는다(흰 면 + 회색 글자). 주의·오류만 색을 쓴다 */
[data-testid="stAlertContainer"]:has(> [data-testid="stAlertContentInfo"]),
[data-testid="stAlertContainer"]:has(> [data-testid="stAlertContentSuccess"]) {{ background: {SURFACE}; color: {INK}; border: 1px solid {LINE}; }}
[data-testid="stAlertContentInfo"] [data-testid="stIconMaterial"], [data-testid="stAlertContentSuccess"] [data-testid="stIconMaterial"] {{ color: {FAINT}; }}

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
[class*="st-key-head-"] h4 {{ padding: 0; margin: 0; font-size: 1.05rem; font-weight: 700; color: {HEADING}; line-height: 1.6; }}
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
/* 묶음 화면의 탭 줄 = 화면 안 이동 막대: 흰 띠 + 고른 탭은 파란 칠 (화면 속 작은 탭과 구분) */
[class*="st-key-hubtab_"] > div > [role="tablist"] {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 12px; padding: 0.35rem 0.45rem; gap: 0.2rem; }}
[class*="st-key-hubtab_"] > div > [role="tablist"] [role="tab"] {{ padding: 0.5rem 1rem; border-radius: 8px; font-weight: 600; color: {MUTED}; min-height: 0; }}
[class*="st-key-hubtab_"] > div > [role="tablist"] [role="tab"] p {{ font-size: 0.95rem; }}
[class*="st-key-hubtab_"] > div > [role="tablist"] [role="tab"][aria-selected="true"] {{ background: {TINT}; color: {ACCENT_DARK}; }}
[class*="st-key-hubtab_"] > div > [role="tablist"] [role="tab"]:hover {{ background: {PAPER}; }}
[class*="st-key-hubtab_"] > div > [role="tablist"] > :not([role="tab"]) {{ display: none; }}
/* 면 밖에 놓인 차트도 흰 카드 위에 (회색 바탕에 그대로 뜨지 않게) */
.stMainBlockContainer [data-testid="stElementContainer"]:has([data-testid="stVegaLiteChart"]):not([class*="st-key-panel-"] *):not(.is-panel *) {{
  background: {SURFACE}; border: 1px solid {LINE}; border-radius: 12px; padding: 0.9rem 1rem 0.6rem; }}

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
[data-testid="stSidebar"] [class*="st-key-rail_"] button {{ min-height: 2.6rem; }}
[data-testid="stSidebar"] [class*="st-key-rail_"] button span[role="img"] {{ font-size: 1.3rem; line-height: 1; vertical-align: middle !important; }}   /* 아이콘만으로 찾는 레일이라 크게 */
[data-testid="stSidebar"] [class*="st-key-rail_"] button[kind="tertiary"] {{ color: {SUBTLE}; }}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"], [data-testid="stSidebar"] [data-testid="stCaptionContainer"] * {{ color: {SIDE_MUTED}; }}
[data-testid="stSidebar"] .nav-sec {{ font-size: 0.74rem; font-weight: 700; color: {SIDE_MUTED}; margin: 0.9rem 0 0.15rem 0.7rem; letter-spacing: 0.02em; }}
[data-testid="stSidebar"] button {{ min-height: 2.2rem; padding-block: 0.25rem; }}
[data-testid="stSidebar"] button [data-testid="stIconMaterial"] {{ font-size: 1.15rem; color: {SUBTLE}; margin-right: 0.15rem; }}
[data-testid="stSidebar"] button[kind="primary"] [data-testid="stIconMaterial"] {{ color: {ACCENT_DARK}; }}
[class*="st-key-leadrow"] {{ gap: 0.4rem !important; align-items: center; }}
[class*="st-key-leadrow"] [data-testid="stCaptionContainer"] p {{ color: {INK}; font-size: 0.9rem; }}
[class*="st-key-leadrow"] [data-testid="stPopover"] button {{ min-height: 1.6rem; padding: 0 0.5rem; font-size: 0.8rem; color: {ACCENT_DARK}; }}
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
[data-testid="stLayoutWrapper"]:has(> .st-key-chatbox-home) {{ height: max(90px, calc(100dvh - 44.25rem)) !important; flex: 0 0 max(90px, calc(100dvh - 44.25rem)) !important; }}   /* 아래 끝을 왼쪽 할 일 칸과 맞춘다 */
.st-key-chatbox-home {{ height: 100% !important; }}
[data-testid="stLayoutWrapper"]:has(> .st-key-toc-body) {{ height: max(260px, calc(100dvh - 34.4rem)) !important; flex: 0 0 max(260px, calc(100dvh - 34.4rem)) !important; }}
.st-key-toc-body {{ height: 100% !important; }}
table.toc {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; }}
table.toc th {{ position: sticky; top: 0; background: #F9FAFB; color: {MUTED}; font-size: 0.8rem; font-weight: 600; text-align: left; padding: 0.45rem 0.6rem; border-bottom: 1px solid {LINE}; }}
table.toc td {{ padding: 0.5rem 0.6rem; border-bottom: 1px solid #F2F4F6; color: {HEADING}; }}
table.toc td.pg {{ width: 7rem; color: {MUTED}; white-space: nowrap; font-variant-numeric: tabular-nums; }}
table.toc td.rl {{ width: 9rem; color: {SUBTLE}; white-space: nowrap; }}
.side-label {{ font-size: 0.8rem; font-weight: 600; color: {MUTED}; padding-top: 0.4rem; border-top: 1px solid {LINE}; margin-top: 0.2rem; }}
.st-key-panel-topics [data-testid="stRadio"] label {{ padding: 0.35rem 0.5rem; border-radius: 8px; width: 100%; }}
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
/* ---- 월간 근무표: 이름·합계·날짜 고정, 휴무는 회색, 연차·대휴는 파랑 글자, 주말 열은 옅은 회색 ---- */
.roster-legend {{ display: flex; flex-wrap: wrap; align-items: center; gap: 0.35rem 0.5rem; font-size: 0.82rem; color: {SUBTLE}; }}
.roster-legend .k {{ display: inline-flex; align-items: center; justify-content: center; min-width: 2.6rem; height: 1.5rem; padding: 0 0.4rem; border: 1px solid {LINE}; border-radius: 6px; background: {SURFACE}; color: {HEADING}; font-weight: 600; margin-left: 0.5rem; }}
.roster-legend .k.off {{ background: #F2F4F6; color: #8B95A1; }} .roster-legend .k.leave {{ background: {SURFACE}; color: {ACCENT_DARK}; }}
.roster-legend .k.na {{ background: #F2F4F6; border-color: #F2F4F6; }}
.roster-legend em {{ font-style: normal; color: {FAINT}; margin-left: auto; }}
.roster {{ max-height: calc(100dvh - 20rem); min-height: 320px; overflow: auto; background: {SURFACE}; border: 1px solid {LINE}; border-radius: 12px; }}
.roster table {{ border-collapse: separate; border-spacing: 0; font-size: 0.84rem; min-width: 100%; }}
.roster th, .roster td {{ border-bottom: 1px solid #F2F4F6; border-right: 1px solid #F2F4F6; white-space: nowrap; }}
.roster thead th {{ position: sticky; top: 0; z-index: 2; background: #F9FAFB; border-bottom: 1px solid {LINE}; font-weight: 600; color: {MUTED}; padding: 0.4rem 0.2rem; }}
.roster th.d {{ min-width: 3.4rem; text-align: center; line-height: 1.15; }}
.roster th.d b {{ display: block; font-size: 0.95rem; color: {HEADING}; }} .roster th.d span {{ font-size: 0.72rem; font-weight: 500; }}
.roster th.d.we span {{ color: {ACCENT_DARK}; }}
.roster th.now {{ background: {TINT}; box-shadow: inset 0 -2px 0 {ACCENT}; }} .roster th.now b {{ color: {ACCENT_DARK}; }}
.roster .nm {{ position: sticky; left: 0; z-index: 1; background: {SURFACE}; text-align: left; padding: 0.35rem 0.8rem; min-width: 7.5rem; border-right: 1px solid {LINE}; }}
.roster thead .nm, .roster thead .tot {{ z-index: 3; background: #F9FAFB; }}
.roster .nm b {{ display: block; color: {HEADING}; font-weight: 600; }} .roster .nm span {{ font-size: 0.74rem; color: {FAINT}; }}
.roster .tot {{ position: sticky; right: 0; z-index: 1; background: {SURFACE}; text-align: right; padding: 0.35rem 0.8rem; border-left: 1px solid {LINE}; min-width: 4.5rem; }}
.roster .tot b {{ display: block; color: {HEADING}; }} .roster .tot span {{ font-size: 0.74rem; color: {FAINT}; }}
.roster td.c {{ text-align: center; padding: 0 0.25rem; height: 2.6rem; color: {HEADING}; font-weight: 500; font-variant-numeric: tabular-nums; }}
.roster td.c.we {{ background: #FAFBFC; }}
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
  .st-key-login-box {{ max-width: none !important; margin: 0 !important; padding: 1.4rem 1.2rem 1.2rem !important; box-shadow: none !important; border-radius: 14px; }}
  .login-head h1 {{ font-size: 1.35rem !important; }}
  .lp-hero-copy h1 {{ font-size: 1.6rem; margin-bottom: 0.75rem; }}
  .lp-lead {{ font-size: 0.95rem !important; }}
  .lp-who {{ display: none; }}
  .lp-sec {{ padding: 2.5rem 1.1rem !important; }}
  .st-key-login-box [data-testid="stTextInputRootElement"] input {{ font-size: 16px; }}   /* iOS 가 입력할 때 화면을 확대하지 않게 */
}}
.st-key-login-box {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 16px; padding: 2rem 2rem 1.75rem; box-shadow: 0 12px 32px rgba(25,31,40,0.07); gap: 0.6rem; max-width: 26rem; margin-left: auto; }}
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
.st-key-login-box [data-testid="stTabs"] [role="tablist"] {{ background: {PAPER}; border-radius: 10px; padding: 0.25rem; gap: 0.25rem; border: 0; }}
.st-key-login-box [data-testid="stTabs"] [role="tab"] {{ flex: 1; justify-content: center; border-radius: 8px; padding: 0.5rem; font-weight: 600; color: {MUTED}; }}
.st-key-login-box [data-testid="stTabs"] [role="tab"][aria-selected="true"] {{ background: {SURFACE}; color: {HEADING}; box-shadow: 0 1px 2px rgba(0,0,0,0.06); }}
.st-key-login-box [data-testid="stTabs"] [role="tablist"] > :not([role="tab"]) {{ display: none; }}

.lp-sec {{ padding: clamp(3.5rem, 9vh, 5.5rem) 0; border-top: 1px solid {LINE}; scroll-margin-top: 4.25rem; }}
.lp-sec.alt {{ background: #F7F8FA; }}
.lp-sec h2 {{ margin: 0 0 2.25rem; padding: 0; color: {HEADING}; font-size: clamp(1.6rem, 2.6vw, 2.15rem); font-weight: 800; letter-spacing: -0.02em; }}
.lp-grid3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.25rem; }}
.lp-grid3 article {{ border-top: 2px solid {HEADING}; padding-top: 1.25rem; }}
.lp-grid3 h3 {{ margin: 0 0 0.6rem; padding: 0; color: {HEADING}; font-size: 1.25rem; font-weight: 700; }}
.lp-grid3 p {{ margin: 0; color: {SUBTLE}; line-height: 1.7; font-size: 0.97rem; }}
.lp-mods {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.25rem; }}
.lp-mods article {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 14px; padding: 1.5rem 1.5rem 1.25rem; }}
.lp-mods header {{ border-bottom: 1px solid {LINE}; padding-bottom: 1rem; margin-bottom: 1rem; }}
.lp-mods header b {{ display: block; color: {HEADING}; font-size: 1.3rem; font-weight: 700; letter-spacing: -0.01em; }}
.lp-mods header span {{ color: {MUTED}; font-size: 0.85rem; }}
.lp-mods dl {{ margin: 0; padding: 0; display: grid; grid-template-columns: 2.6rem 1fr; row-gap: 0.75rem; }}
.lp-mods dt {{ margin: 0; padding-left: 0; color: {ACCENT_DARK}; font-weight: 700; font-size: 0.85rem; padding-top: 0.1rem; }}
.lp-mods dd {{ margin: 0; color: {INK}; font-size: 0.93rem; line-height: 1.65; }}
.lp-facts {{ display: grid; grid-template-columns: repeat(4, 1fr); border: 1px solid {LINE}; border-radius: 14px; overflow: hidden; }}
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
