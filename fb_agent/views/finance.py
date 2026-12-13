"""손익·마감 화면: 원가·인건비(FL 코스트) 월별 화면과 일일 마감 리포트. 모두 실제 자료(POS·수불부·스케줄)만 쓴다."""
from datetime import date, timedelta

import pandas as pd
import streamlit as st

import fl_cost
import labor_data
import sales_data as sd
from insights import build_alerts
from menu import Leaf
from state import get_recs, get_store, get_today
from views import register
from views.common import axis_chart, kpis, no_data, num_cols, pct_delta, won, won_short

DOW = "월화수목금토일"


def _head(key: str, title: str, note: str = ""):
    """흰 면의 머리 띠 (style.py 의 st-key-head-* 규칙)."""
    with st.container(horizontal=True, vertical_alignment="center", key=f"head-{key}"):
        st.html(f'<h4>{title}' + (f'<span class="head-count">{note}</span>' if note else "") + "</h4>", width="content")


def _pp(now, before) -> str | None:
    return f"{now - before:+.1f}%p 전월" if now is not None and before is not None and pd.notna(now) and pd.notna(before) else None


# ---------------- 원가·인건비 (FL 코스트) ----------------
@register("sales.fl")
def fl(leaf: Leaf):
    m = fl_cost.monthly()
    if m.empty:
        return no_data("수불부(월별 수불마감) 자료가 없어요.")
    months = list(m["월"])
    with st.container(key="filterbar", horizontal=True, vertical_alignment="center"):
        ym = st.selectbox("기준 월", months[::-1], key="fl_month", width=180)
        span = st.segmented_control("기간", ["12개월", "24개월", "전체"], default="12개월", key="fl_span")
    i = months.index(ym)
    cur, prev = m.iloc[i], (m.iloc[i - 1] if i > 0 else None)
    p = (lambda c: prev[c] if prev is not None else None)
    kpis([("순매출 (POS)", won_short(cur["순매출"]), pct_delta(cur["순매출"], p("순매출")) + " 전월" if prev is not None else None),
          ("식재료 원가율", f"{cur['원가율']:.1f}%", _pp(cur["원가율"], p("원가율"))),
          ("인건비율 (PT)", f"{cur['인건비율']:.1f}%" if pd.notna(cur["인건비율"]) else "—", _pp(cur["인건비율"], p("인건비율"))),
          ("FL 비율", f"{cur['FL율']:.1f}%" if pd.notna(cur["FL율"]) else "—", _pp(cur["FL율"], p("FL율"))),
          ("폐기 손실", won_short(cur["폐기손실"]), f"매출의 {cur['폐기손실'] / cur['순매출'] * 100:.1f}%")], key="fl")

    n = {"12개월": 12, "24개월": 24, "전체": len(m)}[span or "12개월"]
    view = m.iloc[max(0, i - n + 1): i + 1]
    left, right = st.columns([3, 2], gap="small")
    with left, st.container(key="panel-flchart"):
        _head("flchart", "월별 원가율 · 인건비율", f"{view['월'].iloc[0]} ~ {ym}")
        chart = view.set_index("월")[["원가율", "인건비율"]].rename(columns={"원가율": "식재료 원가율(%)", "인건비율": "인건비율 PT(%)"})
        axis_chart("bar", chart, y_label="매출 대비 %", alt_text="월별 식재료 원가율과 PT 인건비율 누적 막대", height=320)
    with right, st.container(key="panel-flcost"):
        _head("flcost", f"{ym} 비용 구성")
        rows = [("순매출 (POS)", cur["순매출"], 100.0), ("식재료 원가", cur["식재료원가"], cur["원가율"]),
                ("　└ 폐기 손실 포함", cur["폐기손실"], cur["폐기손실"] / cur["순매출"] * 100),
                ("PT 인건비 (주휴 포함)", cur["인건비"], cur["인건비율"]), ("FL 합계", cur["FL"], cur["FL율"])]
        st.dataframe(pd.DataFrame([{"항목": a, "금액(원)": b, "매출 대비(%)": c} for a, b, c in rows]), hide_index=True, width="stretch",
                     column_config={"금액(원)": st.column_config.NumberColumn(format="localized"),
                                    "매출 대비(%)": st.column_config.NumberColumn(format="%.1f")})
        st.caption("식재료 원가 = 수불부 수불마감의 원재료비 + 잡비 + 폐기손실 (실사 기준 실제 사용분, 소모품 제외). "
                   "인건비는 PT·PT리더 시급 인건비만이고 정직원 급여는 자료가 없어 빠져 있어요.")

    with st.container(key="panel-fltable"):
        _head("fltable", "월별 상세", f"{len(view)}개월")
        st.dataframe(view.iloc[::-1].rename(columns={"순매출": "순매출(원)", "식재료원가": "식재료 원가(원)", "폐기손실": "폐기손실(원)",
                                                   "원가율": "원가율(%)", "인건비": "PT 인건비(원)", "인건비율": "인건비율(%)",
                                                   "FL": "FL(원)", "FL율": "FL율(%)"}),
                     hide_index=True, width="stretch",
                     column_config=num_cols("순매출(원)", "식재료 원가(원)", "폐기손실(원)", "PT 인건비(원)", "FL(원)"))


# ---------------- 일일 마감 리포트 ----------------
def day_labor(d: date) -> pd.DataFrame:
    """그날 근무한 사람의 부서·구분별 인원과 근무시간 (스케줄 기준). PT 는 그 달 시급으로 인건비를 어림한다(주휴 제외)."""
    if not labor_data.available():
        return pd.DataFrame()
    t = labor_data._t("근무일별")
    t = t[(t["날짜"] == f"{d:%Y-%m-%d}") & t["집계"] & (t["근무시간"] > 0)]
    if t.empty:
        return pd.DataFrame()
    pay = labor_data.hourly_pay(f"{d:%Y-%m}").set_index("이름")["시급(원)"]
    t = t.assign(비용=t.apply(lambda r: r["근무시간"] * pay.get(r["이름"], 0) if r["구분"] != "직원" else 0, axis=1))
    g = t.groupby(["부서", "구분"]).agg(인원=("이름", "count"), 근무시간=("근무시간", "sum"), 인건비=("비용", "sum")).reset_index()
    return g


def closing_text(store: str, d: date, day: dict, prev: dict | None, labor: pd.DataFrame, alerts: list) -> str:
    """메신저로 보내는 마감 보고 문구."""
    lines = [f"[{store} 마감 보고] {d:%m/%d}({DOW[d.weekday()]})",
             f"- 순매출 {won(day['sales'])}" + (f" (전주 같은 요일 {pct_delta(day['sales'], prev['sales'])})" if prev else ""),
             f"- 객수 {day['customers']:,}명 · 객단가 {won(day['ticket'])}"]
    if not labor.empty:
        pt = labor[labor["구분"] != "직원"]
        lines.append(f"- 근무 {int(labor['인원'].sum())}명 · {labor['근무시간'].sum():,.1f}시간"
                     + (f" (PT {int(pt['인원'].sum())}명, PT 인건비 약 {won(pt['인건비'].sum())} · 매출의 {pt['인건비'].sum() / day['sales'] * 100:.1f}%)"
                        if not pt.empty and day["sales"] else ""))
    lines += [f"- 확인: {a.title}" for a in alerts[:5]] or ["- 특이사항 없음"]
    return "\n".join(lines)


@st.cache_data(ttl=600)
def last_full_day(end: date) -> date:
    """시간대별 매출까지 있는 가장 최근 영업일 (POS 일자 자료보다 시간대 자료가 늦게 들어온다)."""
    for i in range(90):
        d = end - timedelta(days=i)
        if sd.day_sales(d) and not sd.hourly(d).empty:
            return d
    return end


@register("home.closing")
def closing(leaf: Leaf):
    end = sd.latest_day(get_today())
    if end is None:
        return no_data("매출 데이터가 없어요.")
    full = last_full_day(end)
    with st.container(key="filterbar", horizontal=True, vertical_alignment="center"):
        d = st.date_input("마감 날짜", value=full, max_value=end, min_value=sd.first_date(), key="close_day", width=200)
        st.caption(f"일 매출·객수는 {end:%m/%d}까지, 시간대별 매출은 {full:%m/%d}까지 자료가 있어요.")
    day = sd.day_sales(d)
    if day is None:
        return no_data(f"{d:%m/%d}({DOW[d.weekday()]})은 영업 기록이 없어요 (휴무일이거나 자료 없음).")
    prev = sd.day_sales(d - timedelta(days=7))
    labor = day_labor(d)
    alerts = [a for a in build_alerts(get_store(), d, get_recs()) if a.level != "info"]
    hours = labor["근무시간"].sum() if not labor.empty else 0
    pt_cost = labor.loc[labor["구분"] != "직원", "인건비"].sum() if not labor.empty else 0

    kpis([("순매출", won_short(day["sales"]), (pct_delta(day["sales"], prev["sales"]) + " 전주") if prev else None),
          ("객수", f"{day['customers']:,}명", (pct_delta(day["customers"], prev["customers"]) + " 전주") if prev else None),
          ("객단가", won(day["ticket"]), (pct_delta(day["ticket"], prev["ticket"]) + " 전주") if prev else None),
          ("근무 인원·시간", f"{int(labor['인원'].sum())}명 · {hours:,.0f}시간" if not labor.empty else "—", None),
          ("인시당 매출", won(day["sales"] / hours) if hours else "—", f"PT 인건비율 {pt_cost / day['sales'] * 100:.1f}%" if pt_cost else None)],
         key="close")

    left, right = st.columns([3, 2], gap="small")
    with left:
        with st.container(key="panel-closehour"):
            _head("closehour", "시간대별 매출", f"{d:%m/%d}" + (f" · 전주 {d - timedelta(days=7):%m/%d} 비교" if prev else ""))
            h = sd.hourly(d).set_index("hour")[["sales"]].rename(columns={"sales": "이날"})
            if prev:
                h = h.join(sd.hourly(d - timedelta(days=7)).set_index("hour")[["sales"]].rename(columns={"sales": "전주 같은 요일"}), how="outer").fillna(0)
            if h.empty:
                st.caption("이날 시간대별 자료가 없어요.")
            else:
                h.index = [f"{i}시" for i in h.index]
                axis_chart("bar", h, y_label="순매출(원)", stack=False, alt_text="시간대별 순매출, 전주 같은 요일과 비교", height=260)
        with st.container(key="panel-closemenu"):
            menu = sd.menu_table(d, d)
            _head("closemenu", "메뉴 판매 상위", "10개")
            if menu.empty:
                st.caption("이날 메뉴별 자료가 아직 없어요 (메뉴 일자 자료는 POS 일자 자료보다 늦게 들어와요).")
            else:
                st.dataframe(menu.head(10), hide_index=True, width="stretch", column_config=num_cols("단가", "판매수량", "매출"))
    with right:
        with st.container(key="panel-closelabor"):
            _head("closelabor", "근무 현황", "스케줄 기준")
            if labor.empty:
                st.caption("이날 스케줄 자료가 없어요.")
            else:
                st.dataframe(labor.rename(columns={"근무시간": "근무시간(시간)", "인건비": "PT 인건비(원, 주휴 제외)"}), hide_index=True,
                             width="stretch", column_config=num_cols("PT 인건비(원, 주휴 제외)"))
        with st.container(key="panel-closealert"):
            _head("closealert", "지금 확인할 일", f"{len(alerts)}건")
            st.html("".join(f'<div class="alert-row"><b class="{"hot" if a.level == "high" else "warn"}">'
                            f'{"긴급" if a.level == "high" else "주의"}</b> {a.title}</div>' for a in alerts[:6])
                    or '<div class="alert-row"><span>특이사항이 없어요.</span></div>')
            if len(alerts) > 6:
                st.caption(f"외 {len(alerts) - 6}건 · 에이전트 작업공간에서 전체를 볼 수 있어요.")
        with st.container(key="panel-closetext"):
            _head("closetext", "보고용 문구", "복사해서 단톡방에 붙여 넣기")
            st.code(closing_text(get_store(), d, day, prev, labor, alerts), language=None, wrap_lines=True)
