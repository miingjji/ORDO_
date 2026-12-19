"""화면 맨 위 'ORDO 한마디': 지금 이 화면에서 무엇을 봐야 하는지 결론 한 줄, 이유 한 줄, 다음에 할 행동 버튼.
값은 모두 매장 자료로 계산한다. 할 말이 없으면 아무것도 그리지 않는다."""
import logging
from datetime import timedelta
from html import escape

import streamlit as st

import agent_run
import ops_agent as oa
import sales_data as sd
import store_db
from text_ko import josa, short
from state import get_recs, get_today

ss = st.session_state


def _go(leaf_id: str):
    ss.nav_target = leaf_id


def _supply():
    reqs = [r for r in ss.purchase_requests if r["상태"] == "청구"]
    pos = [p for p in ss.purchase_orders if p["상태"] == "입고대기"]
    return reqs, pos, [p for p in agent_run.plans() if p.goal == "stock" and p.action]


def _auto():
    reqs, pos, plans = _supply()
    if plans:
        n = sum(len(p.payload["items"]) for p in plans)
        return f"오늘 발주할 품목이 {n}개 있어요", "거래처별로 묶어 수량과 입고일까지 정해 뒀어요. 확인하고 승인만 하면 돼요.", [("에이전트가 묶은 발주 보기", "agent"), ("직접 골라 청구하기", "po-request")]
    if reqs:
        return f"오늘 급한 발주는 없고, 청구 {len(reqs)}건이 발주를 기다려요", "청구 내역에서 발주로 바꾸면 입고 대기로 넘어가요.", [("청구 내역 보기", "po-request-detail")]
    return "오늘 급하게 발주할 품목은 없어요", "아래에서 곧 떨어질 품목을 미리 확인할 수 있어요.", [("소진 예측 보기", "stock-forecast")]


def _request():
    reqs, pos, plans = _supply()
    return (f"발주를 기다리는 청구가 {len(reqs)}건 있어요" if reqs else "거래처를 고르고 필요한 수량을 담으세요",
            "담기 → 청구 등록 → 발주 전환 → 입고 처리 순서예요. 추천 수량은 최근 사용량과 입고까지 걸리는 날로 계산했어요.",
            [("청구 내역 보기", "po-request-detail")] if reqs else [("추천 품목부터 보기", "po-auto")])


def _detail():
    reqs, pos, _ = _supply()
    if reqs:
        return f"아직 발주하지 않은 청구가 {len(reqs)}건 있어요", "구매청구 화면의 '청구 목록'에서 골라 발주로 바꿀 수 있어요.", [("발주로 바꾸러 가기", "po-request")]
    if pos:
        return f"청구를 모두 발주했고, {len(pos)}건이 들어오길 기다려요", "물건이 오면 입고 처리에서 수량을 확인하세요.", [("입고 처리로 가기", "recv-by-po")]
    return None


def _receive():
    today = get_today()
    pos = [p for p in ss.purchase_orders if p["상태"] == "입고대기"]
    due = [p for p in pos if p["입고예정"] and p["입고예정"] <= today]
    if due:
        return f"오늘까지 들어와야 할 발주가 {len(due)}건 있어요", "물건을 받으면 실제 수량을 적어 주세요. 모자라면 남은 수량을 따로 관리해요.", []
    if pos:
        first = min(p["입고예정"] for p in pos if p["입고예정"])
        return f"다음 입고는 {oa.when(first)}이에요", f"기다리는 발주가 {len(pos)}건 있어요.", []
    return "기다리는 입고가 없어요", "발주를 넣으면 여기에 입고 예정으로 나타나요.", [("발주 추천 보기", "po-auto")]


def _forecast():
    rows = sorted((r for r in get_recs() if r.days_left is not None and r.status in ("URGENT", "ORDER_NOW", "ORDER_SOON")), key=lambda r: r.days_left)
    if not rows:
        return None
    names = ", ".join(f"{short(r.item)}({oa.when(r.stockout_date)})" for r in rows[:3])
    return f"가장 먼저 떨어질 품목은 {short(rows[0].item)}예요" if len(rows) == 1 else f"{len(rows)}개 품목이 곧 떨어져요", f"{names} 순서예요. 추정값이라 실제와 다르면 고쳐 주세요.", [("발주 추천 보기", "po-auto"), ("실제 재고 입력", "stock-input")]


def _sales():
    end = sd.latest_day(get_today())
    if end is None:
        return None
    cur, prev = sd.daily(end - timedelta(days=6), end), sd.daily(end - timedelta(days=13), end - timedelta(days=7))
    if cur.empty or prev.empty or not prev["sales"].sum():
        return None
    a, b, ga, gb = cur["sales"].sum(), prev["sales"].sum(), cur["customers"].sum(), prev["customers"].sum()
    up = (a - b) / b * 100
    g, t = (ga - gb) / gb * 100, (a / ga - b / gb) / (b / gb) * 100
    main = ("손님 수", g) if abs(g) >= abs(t) else ("한 사람이 쓴 금액", t)
    best = cur.loc[cur["sales"].idxmax()]
    return (f"최근 7일 매출이 그 전주보다 {abs(up):.1f}% {'늘었어요' if up >= 0 else '줄었어요'}",
            f"{josa(main[0], '이가')} {abs(main[1]):.1f}% {'늘어난' if main[1] >= 0 else '줄어든'} 영향이 가장 커요. 가장 바빴던 날은 {oa.when(best['date'].date())}이에요. ({end:%m/%d}까지 자료)",
            [("메뉴별로 보기", "menu-status"), ("마감 리포트", "home-closing")])


def _menu():
    end = sd.latest_day(get_today())
    for back in range(0, 60, 7):
        e = end - timedelta(days=back)
        a, b = sd.menu_table(e - timedelta(days=6), e), sd.menu_table(e - timedelta(days=13), e - timedelta(days=7))
        if not a.empty and not b.empty:
            break
    else:
        return None
    key = next(c for c in a.columns if "메뉴" in c or "상품" in c)
    m = a[a[key] != "기타"].merge(b[[key, "판매수량"]], on=key, suffixes=("", "_전주"))
    m["차이"] = m["판매수량"] - m["판매수량_전주"]
    if m.empty:
        return None
    up, down = m.loc[m["차이"].idxmax()], m.loc[m["차이"].idxmin()]
    return (f"{up[key]} 판매가 가장 많이 늘었어요 (+{up['차이']:,.0f}개)", f"가장 많이 준 메뉴는 {down[key]}({down['차이']:,.0f}개)예요. {e - timedelta(days=6):%m/%d}~{e:%m/%d}을 그 전주와 비교했어요.", [("재료 재고 확인", "stock-forecast")])


def _staffing():
    plans = [p for p in agent_run.plans() if p.goal == "staff"]
    lack = [p for p in plans if p.key.startswith("lack") or "부족" in p.title]
    if lack:
        return lack[0].title, lack[0].why, [("근무 신청 보기", "hr-swap"), ("스케줄표 보기", "hr-schedule")]
    return "앞으로 7일은 짜 둔 근무가 예상 매출에 맞아요", "매출 예측으로 필요한 시간을 내고 스케줄과 비교했어요.", [("다음 달 배치안", "hr-draft")]


def _guide():
    plans = [p for p in agent_run.plans() if p.goal == "edu"]
    if plans:
        return plans[0].title, plans[0].why, [("시험지 인쇄하기", "hr-exam")]
    return None


def _closing():
    """마감 리포트: 고른 날의 결론."""
    end = sd.latest_day(get_today())
    d = ss.get("close_day")
    if d is None:
        from views.finance import last_full_day
        d = last_full_day(end) if end else None
    day, prev = (sd.day_sales(d), sd.day_sales(d - timedelta(days=7))) if d else (None, None)
    if not day or not prev:
        return None
    up = (day["sales"] - prev["sales"]) / prev["sales"] * 100
    g, t = (day["customers"] - prev["customers"]) / prev["customers"] * 100, (day["ticket"] - prev["ticket"]) / prev["ticket"] * 100
    name, v = ("손님 수", g) if abs(g) >= abs(t) else ("객단가", t)
    month = sd.daily(d.replace(day=1), d)
    avg = month[month["date"].dt.weekday == d.weekday()]["sales"].mean()
    return (f"{oa.when(d)} 매출은 지난주 같은 요일보다 {abs(up):.1f}% {'높아요' if up >= 0 else '낮아요'}",
            f"{josa(name, '이가')} {abs(v):.1f}% {'늘어난' if v >= 0 else '줄어든'} 영향이 더 커요. 이달 {oa.DOW[d.weekday()]}요일 평균({avg / 1e4:,.0f}만원)보다는 {'높아요' if day['sales'] >= avg else '낮아요'}. 보고 문구는 아래에서 복사하세요.",
            [("내일 준비할 일 보기", "agent"), ("메뉴별로 보기", "menu-status")])


BRIEFS = {"home.closing": _closing, "po.auto": _auto, "po.request": _request, "po.request_detail": _detail, "recv.by_po": _receive, "stock.forecast": _forecast, "sales.daily": _sales,
          "menu.status": _menu, "hr.staffing": _staffing, "hr.guide": _guide}


def draw(key: str, head: str, body: str, links: list = ()):
    with st.container(key=f"brief-{key}", horizontal=True, vertical_alignment="center"):
        st.html(f'<div class="brief"><span class="mi">smart_toy</span><div><div class="h">{escape(head)}</div><div class="b">{escape(body)}</div></div></div>', width="stretch")
        for i, (label, leaf) in enumerate(links):
            st.button(label, key=f"brief_go_{key}_{i}", type="primary" if i == 0 else "secondary", on_click=_go, args=(leaf,))


def show(view: str):
    make = BRIEFS.get(view)
    if not make:
        return
    try:
        got = make()
    except Exception:           # 안내 줄 때문에 화면이 멈추지 않게 한다
        logging.getLogger(__name__).exception("안내 줄을 만들지 못함: %s", view)
        got = None
    if got:
        draw(view.replace(".", "-"), *got)
