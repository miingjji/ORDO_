"""첫 화면(home.start): 한 화면에서 오늘 상황을 본다.

위: 지표 4칸(매출 · 객수 · 인건비율 · 이상징후, 각각 비교값과 최근 추이)
아래 왼쪽: 오늘 할 일 목록(긴급 발주 → 근무 신청 → 지금 발주 → 입고 → 이상징후), 줄마다 처리할 화면으로 가는 버튼
아래 오른쪽: 이번 주 7일(날마다 발주·입고 건수, 휴무)과 에이전트가 준비한 일
"""
from dataclasses import dataclass
from datetime import date, timedelta
from html import escape

import streamlit as st

import agent_run
import labor_data
import notify
import ops_agent as oa
import sales_data as sd
import store_db
import style
from calendar_data import ORDER_STATUSES
from insights import build_alerts
from menu import Leaf
from state import get_calendar, get_plan, get_recs, get_store, get_today
from unit_info import qty_for
from views import register
from views.common import won_short

ss = st.session_state
DOW = "월화수목금토일"
TASK_LIMIT = 30         # 목록에 보이는 줄 수 (나머지는 '외 N건')
PANEL_HEIGHT = 470      # 할 일 목록과 오른쪽 열의 높이를 맞춘다


@dataclass(frozen=True)
class Task:
    kind: str       # 발주 | 근무 | 입고 | 이상징후
    tag: str        # 줄 왼쪽 상태 글자
    tone: str       # hot | warn | ask | "" (정상은 색 없음)
    title: str
    who: str        # 거래처 또는 직원
    qty: str
    when: str       # 입고일·신청일
    meta: str       # 제목 아래 보조 줄 (없으면 "")
    leaf: str
    action: str


def task_rows(today: date, recs: list, waiting: list[dict], alerts: list) -> list[Task]:
    """오늘 처리할 일을 급한 순서로. 긴급 발주 → 근무 신청 → 지금 발주 → 오늘 입고 → 이상징후."""
    order = [r for r in recs if r.status in ORDER_STATUSES and (r.order_date == today or r.status in ("URGENT", "ORDER_NOW"))]
    urgent = sorted((r for r in order if r.status == "URGENT"), key=lambda r: (r.supplier, r.item))
    now = sorted((r for r in order if r.status != "URGENT"), key=lambda r: (r.supplier, r.item))
    arriving = sorted((r for r in recs if r.status in ORDER_STATUSES and r.arrival_date == today), key=lambda r: (r.supplier, r.item))

    def po(r, tag, tone):
        return Task("발주", tag, tone, r.item, r.supplier, qty_for(r.item, r.order_packs), f"{r.arrival_date:%m/%d} 입고", "", "po-auto", "발주")

    rows = [po(r, "긴급", "hot") for r in urgent]
    rows += [Task("근무", "신청", "ask", f"{w['kind']} 신청", w["name"], f"−{w['cut_hours']:g}시간" if w.get("cut_hours") else "",
                  f"{w['day']:%m/%d}({DOW[w['day'].weekday()]})", w["note"], "hr-swap", "검토") for w in waiting]
    rows += [po(r, "지금" if r.status == "ORDER_NOW" else "발주", "warn" if r.status == "ORDER_NOW" else "") for r in now]
    rows += [Task("입고", "입고", "", r.item, r.supplier, qty_for(r.item, r.order_packs), "오늘", "", "recv-by-po", "입고 처리") for r in arriving]
    rows += [Task("이상징후", "확인", "hot" if a.level == "high" else "warn", a.title, "", "", "", a.detail, a.leaf, "보기")
             for a in alerts if a.level != "info"]
    return rows


def week_days(today: date, recs: list, is_open, plan: list = ()) -> list[dict]:
    """오늘이 든 주(월~일) 7일: 날마다 발주·입고 건수, 휴무 여부. 건수는 지금 추천 + 발주 예측(plan)."""
    start = today - timedelta(days=today.weekday())
    days = []
    for i in range(7):
        d = start + timedelta(days=i)
        due = [r for r in recs if r.status in ORDER_STATUSES
               and (r.order_date == d or (d == today and r.status in ("URGENT", "ORDER_NOW")))]   # 오늘은 기한 지난 급한 발주도 센다 (할 일 목록과 같은 기준)
        days.append({"day": d, "open": is_open(d), "today": d == today, "order": len(due) + sum(p.order_date == d for p in plan),
                     "urgent": sum(r.status == "URGENT" for r in due),
                     "recv": sum(r.status in ORDER_STATUSES and r.arrival_date == d for r in recs) + sum(p.arrival_date == d for p in plan)})
    return days


def _open(leaf_id: str):
    ss.nav_target = leaf_id         # nav_ui.apply_pending_navigation 이 다음 실행에서 이동


# ---------------- 지표 ----------------
def _sales_kpis(today: date) -> list[tuple]:
    if today > sd.last_date():                    # 실제 자료가 끝난 뒤: 오늘·이번 달은 예측으로 (화면 기준을 '오늘'로 맞춘다)
        return _forecast_kpis(today)
    ref = sd.latest_day(today)
    if ref is None:
        return [("매출", "데이터 없음", None, None, None), ("객수", "데이터 없음", None, None, None)]
    now, prev = sd.day_sales(ref), sd.day_sales(ref - timedelta(days=7))
    hist = sd.daily(ref - timedelta(days=27), ref)
    when = "오늘" if ref == today else f"{ref:%m/%d}({DOW[ref.weekday()]})"

    def delta(a, b):
        return f"{(a - b) / b * 100:+.1f}% 전주" if b else None
    return [
        (f"{when} 매출", won_short(now["sales"]), delta(now["sales"], prev["sales"]) if prev else None, list(hist["sales"]), None),
        (f"{when} 객수 · 객단가 {won_short(now['ticket'])}", f"{now['customers']:,}명", delta(now["customers"], prev["customers"]) if prev else None,
         list(hist["customers"]), "객단가 = 순매출 ÷ 객수"),
    ]


def _forecast_kpis(today: date) -> list[tuple]:
    import calendar
    end = today.replace(day=calendar.monthrange(today.year, today.month)[1])
    fc = sd.forecast_daily(end).assign(d=lambda t: t["date"].dt.date).set_index("d")["sales"]
    hist = sd.daily(sd.last_date() - timedelta(days=27), sd.last_date())
    spark = list(hist["sales"]) + [float(v) for k, v in fc.items() if k <= today]
    week = fc.get(today - timedelta(days=7)) or sd.day_sales(today - timedelta(days=7)) and sd.day_sales(today - timedelta(days=7))["sales"]
    now = fc.get(today)
    first = today.replace(day=1)
    month = float(sd.daily(first, sd.last_date())["sales"].sum()) + float(fc[[k >= first for k in fc.index]].sum())
    pm_end = first - timedelta(days=1)
    prev = float(sd.daily(pm_end.replace(day=1), pm_end)["sales"].sum())
    tip = f"실제 자료는 {sd.last_date():%m/%d}까지라 그 뒤는 매출 예측 모델 값이에요 (평균 오차 약 {sd.FORECAST_ERR}%)."
    return [
        ("오늘 예상 매출", won_short(now) if now else "휴점", f"{(now - week) / week * 100:+.1f}% 전주" if now and week else None, spark, tip),
        (f"{today.month}월 예상 매출", won_short(month), f"{(month - prev) / prev * 100:+.1f}% 전월" if prev else None, spark, tip),
    ]


def _labor_kpi() -> tuple:
    if not labor_data.available():
        return ("인건비율", "데이터 없음", None, None, None)
    sm = labor_data.month_summary(sd.monthly(sd.last_date(), 12)).dropna(subset=["변동 인건비율(%)"])
    if sm.empty:
        return ("인건비율", "데이터 없음", None, None, None)
    cur = sm.iloc[-1]
    prev = sm.iloc[-2] if len(sm) > 1 else None
    d = f"{cur['변동 인건비율(%)'] - prev['변동 인건비율(%)']:+.1f}%p 전월" if prev is not None else None
    return (f"{cur['월'][-2:]}월 인건비율", f"{cur['변동 인건비율(%)']:.1f}%", d, list(sm["변동 인건비율(%)"]), "PT·PT리더 변동 인건비 ÷ 순매출")


def _kpi_row(today: date, alerts: list):
    n_high = sum(a.level == "high" for a in alerts)
    items = _sales_kpis(today) + [_labor_kpi(),
                                  ("확인할 이상징후", f"{len(alerts)}건", f"긴급 {n_high}건" if n_high else "긴급 없음", None, None)]
    with st.container(horizontal=True, key="kpis-home"):
        for i, (label, value, delta, chart, note) in enumerate(items):
            with st.container(key=f"kpi-home{i}"):
                st.html(style.kpi_chip(label, i))
                inverse = "인건비" in label           # 인건비율은 오르면 나쁜 쪽
                hot = label.startswith("확인할") and n_high
                st.metric(label, value, delta, delta_color=("inverse" if inverse else "normal") if delta and delta[0] in "+-" else ("red" if hot else "off"),
                          delta_arrow="auto" if delta and delta[0] in "+-" else "off",
                          help=note)   # 추이 선은 빼고 숫자와 비교값만 (사용자: 눈이 피로하다)


# ---------------- 오늘 할 일 ----------------
KINDS = ["전체", "발주", "근무", "입고", "이상징후"]
COLS = [1.15, 4.0, 1.45, 1.3, 1.3, 1.2]   # 상태 | 내용 | 거래처·직원 | 수량 | 날짜 | 이동


def _tasks_panel(rows: list[Task]):
    with st.container(key="panel-tasks", border=False):
        counts = {k: sum(t.kind == k for t in rows) for k in KINDS[1:]}
        with st.container(horizontal=True, vertical_alignment="center", key="head-tasks"):
            st.html(f'<h4>오늘 할 일<span class="head-count">{len(rows)}건</span></h4>', width="content")
            st.space("stretch")
            pick = st.segmented_control("종류", KINDS, default="전체", key="home_task_kind", label_visibility="collapsed",
                                        format_func=lambda k: k if k == "전체" else f"{k} {counts[k]}")
        shown = [t for t in rows if pick in (None, "전체") or t.kind == pick]
        if shown:
            with st.container(key="task-headrow"):
                head = st.columns(COLS, gap="small")
                for c, h in zip(head, ["상태", "내용", "거래처·직원", "수량", "날짜", ""]):
                    c.html(f'<span class="task-head">{h}</span>')
        else:
            st.caption("지금 처리할 일이 없어요.")
        body = st.container(height=PANEL_HEIGHT, border=False, key="task-body")
    with body:
        for i, t in enumerate(shown[:TASK_LIMIT]):   # 목록 칸 안에서 스크롤
            tag, body, who, qty, when, act = st.columns(COLS, vertical_alignment="center", gap="small")
            tag.html(f'<span class="task-tag {t.tone}">{t.tag}</span>')
            body.html(f'<div class="task-title">{t.title}</div>' + (f'<div class="task-meta">{t.meta}</div>' if t.meta else ""))
            who.html(f'<span class="task-cell">{t.who}</span>')
            qty.html(f'<span class="task-cell num">{t.qty}</span>')
            when.html(f'<span class="task-cell">{t.when}</span>')
            act.button(f"{t.action} ›", key=f"task_go_{i}", type="tertiary", width="stretch", on_click=_open, args=(t.leaf,))
        if len(shown) > TASK_LIMIT:
            st.caption(f"외 {len(shown) - TASK_LIMIT}건 · 종류를 골라 좁혀 보세요.")


# ---------------- 이번 주 + 에이전트 ----------------
def _week_panel(days: list[dict], forecast: bool = False):
    with st.container(key="panel-week", border=False):
        with st.container(horizontal=True, vertical_alignment="center", key="head-week"):
            st.html(f'<h4>이번 주<span class="head-count">{days[0]["day"]:%m/%d}–{days[-1]["day"]:%m/%d}{" · 예측 포함" if forecast else ""}</span></h4>', width="content")
            st.space("stretch")
            st.button("달력 보기 ›", key="home_cal", type="tertiary", on_click=_open, args=("home-dashboard",))
        cells = []
        for d in days:
            cls = " ".join(c for c in ("d", "today" if d["today"] else "", "off" if not d["open"] else "",
                                       ) if c)
            body = ('<div class="note">휴무</div>' if not d["open"] else
                    f'<div class="row">발주<b class="{"hot" if d["urgent"] else ""}">{d["order"]}</b></div>'
                    f'<div class="row">입고<b>{d["recv"]}</b></div>')
            cells.append(f'<div class="{cls}"><div class="dn"><b>{d["day"].day}</b><span>{DOW[d["day"].weekday()]}'
                         f'</span></div>{body}</div>')
        st.html(f'<div class="week">{"".join(cells)}</div>')


def _agent_panel():
    """에이전트가 준비해 둔 일: 승인만 하면 되는 것부터 세 개."""
    todo = [p for p in agent_run.plans() if p.action]
    with st.container(key="panel-agent", border=False):
        with st.container(horizontal=True, vertical_alignment="center", key="head-agent"):
            st.html(f'<h4>ORDO가 준비한 일<span class="head-count">{len(todo)}건</span></h4>', width="content")
            st.space("stretch")
            st.button("모두 보기 ›", key="home_agent", type="tertiary", on_click=_open, args=("agent",))
        if not todo:
            st.caption("지금 결정할 일이 없어요.")
        for i, p in enumerate(todo[:3]):
            with st.container(horizontal=True, vertical_alignment="center", key=f"hplan-{i}"):
                st.html(f'<div class="plan {"hot" if p.urgent else ""}"><span class="mi">{oa.ICONS[p.goal]}</span><div><div class="pt">{escape(p.title)}</div><div class="pw">{escape(p.why)}</div></div></div>', width="stretch")
                st.button(p.action, key=f"home_ok_{i}", type="primary" if i == 0 else "secondary", on_click=agent_run.approve, args=(p.key,))


def _chat_strip():
    """안 읽은 채팅이 있으면 첫 화면 맨 위에 알려 준다."""
    rows = notify.waiting()
    if not rows:
        return
    st.session_state.home_seen = rows[0]["id"]
    with st.container(key="brief-chat", horizontal=True, vertical_alignment="center"):
        more = f" 외 {len(rows) - 1}명" if len(rows) > 1 else ""
        st.html(f'<div class="brief"><span class="mi">forum</span><div><div class="h">{escape(rows[0]["room"])}님{more}에게서 채팅이 왔어요</div>'
                f'<div class="b">{escape(rows[0]["body"][:70])}</div></div></div>', width="stretch")
        st.button("답장하러 가기", key="home_chat", type="primary", icon=":material/chat:", on_click=notify.open_room, args=(rows[0]["room"], rows[0]["id"]))


@register("home.start")
def start(leaf: Leaf):
    today, cal, recs = get_today(), get_calendar(), get_recs()
    alerts = [a for a in build_alerts(get_store(), sd.anchor(today), recs) if a.level != "info"]
    try:
        waiting = store_db.requests(store_db.PENDING)
    except Exception:   # 신청 DB 를 못 열어도 첫 화면은 떠야 한다
        waiting = []

    _chat_strip()
    _kpi_row(today, alerts)
    left, right = st.columns([7, 5], gap="small")
    with left:
        done = oa.covered_items(st.session_state.purchase_requests, st.session_state.purchase_orders)     # 이미 청구·발주한 품목은 할 일에서 뺀다
        listed = {f"{r.item} 재고 긴급" for r in recs}                                                     # 발주 줄에 있는 품목을 이상징후로 또 적지 않는다
        _tasks_panel(task_rows(today, [r for r in recs if r.item not in done], waiting, [a for a in alerts if a.title not in listed]))
    with right:
        plan = get_plan(recs)
        _week_panel(week_days(today, recs, cal.is_open, plan), bool(plan))
        _agent_panel()
