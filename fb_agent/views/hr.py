"""인력 및 스케줄 관리: 월간 근무 스케줄표 · 일자별 적정 인력 판단 · 매출 대비 인건비율. 근태·교대·시간대별 인력은 원본 데이터가 없어 안내만 보여 준다.
스케줄은 실제 스케줄 엑셀(2024-01~)을 `python -m labor` 로 정제한 값이다. 직원은 연봉이라 근무시간만, PT·PT리더는 시급×시간(+주휴)으로 비용을 낸다."""
import re
from html import escape

import streamlit as st

import labor_data
from labor import START
from labor_data import DOW
import sales_data
import staffing_agent as sa
import team_plan
import accounts
import store_db
from menu import Leaf
from views import register
from state import get_today
from views.common import lead, axis_chart, kpis, no_data, num_cols, won_short, y_axis

NOTE = ("수원점 실제 스케줄 엑셀(FOH·BK·FK, {a}~{b})을 읽은 값입니다. 평일 '+'는 휴게 2시간으로 계산했고, 대휴·연차·반차는 근무시간에 넣지 않았어요.")
NO_FILES = "스케줄 정제 데이터(data/cleaned/스케줄)가 없어요. `python -m labor` 로 만들 수 있어요."


def _month_picker(key: str, upto: str | None = None) -> str:
    """월 선택. upto 를 주면 기본 선택을 그 달(없으면 그 이전 마지막 달)로 둔다 — 매출이 있는 마지막 달 같은 때."""
    ms = labor_data.months()
    default = max((i for i, m in enumerate(ms) if upto is None or m <= upto), default=len(ms) - 1)
    with st.container(key="filterbar"):
        return st.selectbox("월", ms, index=default, key=key)


SHIFT_RX = re.compile(r"^([A-K])(S?)(\d{2}(?:\.\d)?)?(\+?)$")
OFF_LABEL = {"휴무": "휴", "대휴": "대휴", "연차": "연차", "반차": "반차", "무급": "무급", "경조": "경조", "교육": "교육", "훈련": "훈련"}


def shift_time(code: str) -> str:
    """근무 코드 → '10:00–20:30'. 알파벳 = 출근(A=9시 …), S = 30분 늦게, 숫자 = 퇴근(없으면 20.5). 못 읽으면 ''."""
    m = SHIFT_RX.match(code.strip().upper())
    if not m:
        return ""
    start = START[m.group(1)] + (0.5 if m.group(2) else 0)
    end = float(m.group(3) or 20.5)
    hm = lambda h: f"{int(h)}:{'30' if h % 1 else '00'}"
    return f"{hm(start)}–{hm(end)}"


def roster_html(days, rows, today) -> str:
    """월간 근무표 HTML. 왼쪽(이름)·오른쪽(합계)·위(날짜)는 고정, 직원/PT 구역, 맨 아래 날짜별 근무 인원."""
    head = "".join(f'<th class="d{" we" if d.weekday() >= 5 else ""}{" now" if d.date() == today else ""}">'
                   f'<b>{d.day}</b><span>{DOW[d.weekday()]}</span></th>' for d in days)
    body, count = [], {d: 0 for d in days}
    for group in ("직원", "PT"):
        part = [r for r in rows if r["구분"] == group]
        if not part:
            continue
        body.append(f'<tr class="sec"><td class="nm">{group} {len(part)}명</td><td colspan="{len(days)}"></td><td class="tot"></td></tr>')
        for r in part:
            cells = []
            for d in days:
                code, kind, hours, *mark = r["cells"].get(d, ("", "", 0.0))      # mark = (css 클래스, 설명) — 배치안에서 ORDO 가 바꾼 칸
                cls = ["c"] + (["we"] if d.weekday() >= 5 else []) + (["now"] if d.date() == today else []) + ([mark[0]] if mark else [])
                if not code:
                    cls.append("na"); txt, tip = "", "입사 전·퇴사 후"
                elif kind == "근무":
                    count[d] += 1
                    txt, tip = escape(code), f"{shift_time(code)} · {hours:g}시간"
                elif kind == "휴무":
                    cls.append("off"); txt, tip = "휴", "휴무"
                else:
                    cls.append("leave"); txt, tip = OFF_LABEL.get(kind, escape(kind)), kind + (f" {code} · {hours:g}시간" if hours else "")
                if mark:
                    tip += f" · {mark[1]}"
                cells.append(f'<td class="{" ".join(cls)}" title="{escape(r["이름"])} {d:%m/%d} · {escape(tip)}">{txt}</td>')
            body.append(f'<tr{" class=\"pt\"" if group == "PT" else ""}><td class="nm"><b>{escape(r["이름"])}</b><span>{escape(str(r["직급"]))} · {escape(r["부서"])}</span></td>'
                        + "".join(cells) + f'<td class="tot"><b>{r["근무시간"]:,.0f}h</b><span>{r["근무일수"]}일</span></td></tr>')
    foot = "".join(f'<td class="c{" we" if d.weekday() >= 5 else ""}{" now" if d.date() == today else ""}">{count[d]}</td>' for d in days)
    return (f'<div class="roster"><table><thead><tr><th class="nm">이름</th>{head}<th class="tot">합계</th></tr></thead>'
            f'<tbody>{"".join(body)}</tbody><tfoot><tr><td class="nm">근무 인원</td>{foot}<td class="tot"></td></tr></tfoot></table></div>')


@register("hr.schedule")
def schedule(leaf: Leaf):
    if not labor_data.available():
        return no_data(NO_FILES)
    ms = labor_data.months()
    st.caption(":material/database: " + NOTE.format(a=ms[0], b=ms[-1]))
    import team_plan
    draft_ym = team_plan.draft_month()
    opts = ms + ([draft_ym] if draft_ym not in ms else [])
    now_ym = f"{get_today():%Y-%m}"
    label = lambda m: f"{m} (배치안)" if m == draft_ym and m not in ms else m
    with st.container(key="filterbar", horizontal=True, vertical_alignment="bottom"):    # 월·부서를 한 줄로 (표가 위로 올라오게)
        ym = st.selectbox("월", opts, index=opts.index(now_ym) if now_ym in opts else len(opts) - 1, key="hr_sch_month", width=190, format_func=label)
        dept = st.segmented_control("부서", labor_data.DEPTS, default="전체", key="hr_sch_dept") or "전체"
    if ym == draft_ym and ym not in ms:               # 실제 스케줄이 아직 없는 이번 달: 예측으로 짠 배치안을 같은 표로
        from views.team import roster_rows
        d = team_plan.current()
        st.caption(f":material/auto_awesome: {ym}은 실제 스케줄이 아직 없어 ORDO 배치안(홀·FOH)을 보여 줘요. 날짜별 필요 인원과 바꾼 이유는 '다음 달 배치안' 탭에 있어요.")
        work = d.rows[d.rows["종류"].isin(team_plan.WORK)]
        kpis([("근무 인원", f"{d.rows['이름'].nunique()}명", f"{ym} · FOH 배치안"), ("총 근무시간", f"{work['근무시간'].sum():,.1f}시간", "예측 기반")])
        days, rows = roster_rows(d)
        st.html('<div class="roster-legend"><span class="k">B20.5</span> 근무 코드 <span class="k ordo-add">C20.5</span> ORDO가 넣은 근무 '
                '<span class="k leave">교육</span> Guide 수료 전 동반 근무<em>칸에 마우스를 올리면 출퇴근 시각이 보여요.</em></div>')
        st.html(roster_html(days, rows, get_today()))
        return
    grid = labor_data.schedule_grid(ym, dept)
    if grid.empty:
        return no_data("이 달·부서에 스케줄이 없어요.")
    kpis([("근무 인원", f"{len(grid)}명", f"{ym} · {dept}"), ("총 근무시간", f"{grid['근무시간(시간)'].sum():,.1f}시간", None)])
    sched_tab, cand_tab = st.tabs([":material/calendar_month: 스케줄표", ":material/person_search: 입퇴사 후보"])
    with sched_tab:
        days, rows = labor_data.schedule_roster(ym, dept)
        st.html('<div class="roster-legend"><span class="k">B20.5</span> 근무 코드 (B = 10시 출근 · 20.5 = 20:30 퇴근 · S = 30분 늦게 · + = 주말 휴게 1시간)'
                '<span class="k off">휴</span> 휴무 <span class="k leave">연차</span> 연차·대휴 <span class="k na"></span> 입사 전·퇴사 후'
                '<em>칸에 마우스를 올리면 출퇴근 시각과 근무시간이 보여요.</em></div>')
        st.html(roster_html(days, rows, get_today()))
        with st.expander("표로 보기 · 내려받기"):
            st.dataframe(grid, hide_index=True, width="stretch", alt=f"{ym} 월간 근무 스케줄표", column_config=num_cols("근무시간(시간)"))
    with cand_tab:
        r = labor_data.roster(ym)
        st.caption("스케줄의 첫 기록·마지막 근무일로 추정한 후보예요. 다음 달에 다시 나오면 퇴사가 아니라 휴가로 보고, 최종 확정은 직접 해 주세요.")
        if r.empty:
            st.info("이 달에는 입퇴사 후보가 없어요.", icon=":material/check_circle:")
        else:
            st.dataframe(r, hide_index=True, width="stretch", alt=f"{ym} 입퇴사 후보표")


def _num(v, fmt: str, none: str = "—") -> str:
    return fmt.format(v) if v == v else none      # NaN 은 자기 자신과 다르다


@register("hr.labor_ratio")
def labor_ratio(leaf: Leaf):
    if not labor_data.available():
        return no_data(NO_FILES)
    ms = labor_data.months()
    st.caption(":material/database: " + NOTE.format(a=ms[0], b=ms[-1]))
    lead("인건비율 = PT·PT리더 변동 인건비 ÷ 순매출",
         "직원 급여는 연봉(고정)이라 비용에 넣지 않고 근무시간만 보여 줘요. 변동 인건비에는 주휴가 포함돼요. 순매출은 POS 기준이라 매출이 있는 달만 비율을 내요.",
         ":material/payments:", key="labor")
    ym = _month_picker("hr_lab_month", upto=f"{sales_data.last_date():%Y-%m}")
    sm = labor_data.month_summary(sales_data.monthly(sales_data.last_date(), 48))
    cur = sm[sm["월"] == ym].iloc[0]
    kpis([("변동 인건비", won_short(cur["합계(원)"]), f"PT {won_short(cur['PT(원)'])} · PT리더 {won_short(cur['PT리더(원)'])}"),
          ("순매출", won_short(cur["순매출(원)"]) if cur["순매출(원)"] == cur["순매출(원)"] else "데이터 없음", None),
          ("변동 인건비율", _num(cur["변동 인건비율(%)"], "{:.1f}%"), None),
          ("직원 근무시간", _num(cur["직원 근무시간(시간)"], "{:,.0f}시간"), None)])
    trend, who, staff_tab, tbl = st.tabs([":material/show_chart: 월별 추이", ":material/payments: PT·PT리더 인건비", ":material/badge: 직원 근무시간", ":material/table: 월별 표"])
    with trend:
        axis_chart("line", sm.dropna(subset=["변동 인건비율(%)"]), x="월", y="변동 인건비율(%)", x_label="월", y_label="변동 인건비율(%)", alt_text="월별 변동 인건비율 추이")
        axis_chart("bar", sm, x="월", y=["PT(원)", "PT리더(원)"], x_label="월", y_label="변동 인건비(원)", alt_text="월별 PT·PT리더 변동 인건비")
    with who:
        st.caption("인건비 = (근무시간 + 주휴시간) × 시급. 주휴는 그 주 일요일이 속한 달에 넣어요.")
        st.dataframe(labor_data.hourly_pay(ym), hide_index=True, width="stretch", alt=f"{ym} PT·PT리더 인건비표",
                     column_config=num_cols("근무시간(시간)", "주휴(시간)", "시급(원)", "인건비(원)"))
    with staff_tab:
        st.caption("월 소정 174시간(주5일·8시간) 기준이에요. '174시간 대비'가 +면 연장(OT) 추정이고, 유급휴가(대휴·연차·반차)는 근무시간에 넣지 않았어요.")
        st.dataframe(labor_data.staff_hours(ym), hide_index=True, width="stretch", alt=f"{ym} 직원 근무시간표",
                     column_config=num_cols("근무시간(시간)", "유급휴가(시간)", "174시간 대비(시간)"))
    with tbl:
        st.dataframe(sm, hide_index=True, width="stretch", alt="월별 변동 인건비·인건비율표",
                     column_config=num_cols("PT(원)", "PT리더(원)", "합계(원)", "순매출(원)", "직원 근무시간(시간)"))


MARK = {"부족": ":red-badge[:material/arrow_downward: 부족]", "여유": ":orange-badge[:material/arrow_upward: 여유]", "적정": "적정"}
STATUS_COLOR = {"적정": "#3182F6", "부족": "#D63A3F", "여유": "#C76A00"}


def _staffing_chart(p, ym: str):
    import altair as alt
    import pandas as pd
    d = p.copy()
    d["날짜"] = pd.to_datetime(d["날짜"])
    d = d[d["필요_중앙"].notna() | d["스케줄시간"].notna()]
    x = alt.X("날짜:T", axis=alt.Axis(format="%m-%d", labelAngle=0, title=None))
    band = alt.Chart(d).mark_area(color="#B0B8C1", opacity=0.35).encode(
        x=x, y=alt.Y("필요_하한:Q", axis=y_axis("시간")), y2="필요_상한:Q",
        tooltip=[alt.Tooltip("날짜:T", format="%Y-%m-%d"), alt.Tooltip("필요_하한:Q", format=",.0f", title="필요 하한"),
                 alt.Tooltip("필요_상한:Q", format=",.0f", title="필요 상한")])
    mid = alt.Chart(d).mark_line(color="#6E86A8", strokeWidth=2, strokeDash=[4, 3]).encode(x=x, y="필요_중앙:Q")
    bars = alt.Chart(d[d["스케줄시간"].notna()]).mark_bar(size=9, cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
        x=x, y="스케줄시간:Q",
        color=alt.Color("판단:N", scale=alt.Scale(domain=list(STATUS_COLOR), range=list(STATUS_COLOR.values())),
                        legend=alt.Legend(orient="top", title=None)),
        tooltip=[alt.Tooltip("날짜:T", format="%Y-%m-%d"), "요일:N", alt.Tooltip("스케줄시간:Q", format=",.1f", title="스케줄(시간)"),
                 alt.Tooltip("인원:Q", title="인원(명)"), alt.Tooltip("필요_중앙:Q", format=",.0f", title="필요(시간)"), "판단:N"])
    st.altair_chart((band + mid + bars).properties(height=320, background="#FFFFFF", title=alt.TitleParams(f"{ym} 홀 근무시간 — 막대: 스케줄 · 띠: 필요 범위 · 점선: 필요 중앙",
                                                                                     anchor="start", fontSize=13, fontWeight=600, color="#333D4B")),
                    width="stretch", alt=f"{ym} 일자별 홀 스케줄 근무시간과 필요 범위")


@register("hr.staffing")
def staffing(leaf: Leaf):
    if not labor_data.available():
        return no_data(NO_FILES)
    ms = sa.months()
    lead("2주 전 매출 예측으로 그날 홀에 필요한 근무시간을 내고, 부족·여유를 짚어요.",
         "스케줄상 근무시간이 필요 범위보다 적으면 '부족', 많으면 '여유'예요. 근무시간은 근무 코드의 실근무시간(휴게 제외) 합이고, "
         "휴게 시간대는 현장 재량이라 보지 않아요.", ":material/psychology:", key="staffing")
    with st.container(key="filterbar"):
        ym = st.selectbox("월", ms, index=len(ms) - 1, key="hr_staff_month")
    p = sa.apply_adjust(sa.month_plan(ym), store_db.adjustments())        # 승인한 신청까지 반영
    v = p["판단"].value_counts()
    need, sched = p["필요_중앙"].sum(skipna=True), p.loc[p["필요_중앙"].notna(), "스케줄시간"].sum(skipna=True)
    kpis([("부족", f"{int(v.get('부족', 0))}일", None), ("여유", f"{int(v.get('여유', 0))}일", None), ("적정", f"{int(v.get('적정', 0))}일", None),
          ("스케줄 근무시간", f"{sched:,.0f}시간", f"필요 {need:,.0f}시간 대비 {(sched / need - 1) * 100:+.1f}%" if need else None)])
    chart_tab, tbl_tab, how_tab = st.tabs([":material/bar_chart: 일자별", ":material/table: 표", ":material/fact_check: 기준과 검증"])
    with chart_tab:
        _staffing_chart(p, ym)
        flagged = p[p["판단"].isin(["부족", "여유"])]
        if flagged.empty:
            st.info("이 달은 모든 날이 평소 범위 안이에요.", icon=":material/check_circle:")
        else:
            st.markdown("**에이전트가 짚은 날**")
            for _, r in flagged.iterrows():
                gap = r["스케줄시간"] - (r["필요_하한"] if r["판단"] == "부족" else r["필요_상한"])
                st.markdown(f"- {MARK[r['판단']]} **{r['날짜']:%m/%d}({r['요일']})** 스케줄 {r['스케줄시간']:,.1f}시간 · {r['인원']:.0f}명 — "
                            f"필요 범위 {r['필요_하한']:,.0f}~{r['필요_상한']:,.0f}시간보다 {abs(gap):,.1f}시간 {'적어요' if gap < 0 else '많아요'} "
                            f"(예상 매출 {won_short(r['예상매출'])})")
    with tbl_tab:
        t = p.assign(**{"필요 범위(시간)": p.apply(lambda r: f"{r['필요_하한']:,.0f}~{r['필요_상한']:,.0f}" if r["필요_하한"] == r["필요_하한"] else "—", axis=1)})
        t = t.rename(columns={"예상매출": "예상 매출(원)", "실제매출": "실제 매출(원)", "스케줄시간": "스케줄(시간)", "인원": "인원(명)"})
        st.dataframe(t[["날짜", "요일", "예상 매출(원)", "필요 범위(시간)", "스케줄(시간)", "인원(명)", "판단", "실제 매출(원)"]], hide_index=True, width="stretch",
                     alt=f"{ym} 일자별 적정 인력 판단표", column_config=num_cols("예상 매출(원)", "실제 매출(원)", "스케줄(시간)"))
    with how_tab:
        st.markdown("- **필요 근무시간** = a + b × 예상 매출(백만 원). 평일·토·일·공휴일 묶음마다 직전 12개월 스케줄과 매출로 맞춰요.\n"
                    "- **범위** = 과거 2년 오차의 하위 10%~상위 10% 배율 (평일 0.81~1.25, 토 0.87~1.19, 일·공휴일 0.85~1.24).\n"
                    "- **검증** (2024-10~2026-10, 730일): 일 홀 근무시간 오차(WAPE) **12.2%**. '같은 요일 최근 4주 그대로'는 15.2%. "
                    "일·공휴일은 11.4% vs 21.5%로 크게 나아지고, 평일은 13.4% vs 13.3%로 같아요.\n"
                    "- 기준은 '이 매장이 평소 이 매출에 배치하던 수준'이에요. 대기 시간·불만 같은 서비스 품질 자료가 없어서, 평소 수준 자체가 적정한지는 판단하지 못해요.")


ACTION_BADGE = {"승인": ":green-badge[:material/check_circle: 승인 권장]", "승인+연장": ":blue-badge[:material/more_time: 대체 후 승인 (근무 연장)]",
                "대체 후 승인": ":blue-badge[:material/swap_horiz: 대체 후 승인]", "보류": ":red-badge[:material/pause_circle: 보류 권장]",
                "변경 없음": ":gray-badge[:material/remove: 변경 없음]"}


@st.cache_data(show_spinner=False)
def _plan_cached(ym: str, version: tuple):      # version = 정제 파일 수정 시각 → 새 자료면 다시 계산
    return sa.month_plan(ym)


def _plan(ym: str):
    """배치안 달은 근무 가능 시간 제출로 바뀌므로 캐시하지 않는다(배치안 자체는 team_plan 이 입력별로 캐시)."""
    import team_plan
    return sa.month_plan(ym) if ym == team_plan.draft_month() else _plan_cached(ym, sa.data_version())


def _goal_card(ym: str, adjust: dict, n_done: int):
    g = sa.goal_status(sa.apply_adjust(_plan(ym), adjust))
    with st.container(border=True):
        st.markdown(f"**:material/flag: 에이전트 목표** · {ym} — {sa.GOAL}")
        kpis([("목표 달성", "달성" if g["달성"] else "미달성", f"판단한 영업일 {g['판단']}일"),
              ("부족한 날", f"{g['부족']}일", "처리한 신청 반영"), ("여유 있는 날", f"{g['여유']}일", None),
              ("승인한 신청", f"{n_done}건", "이 달")], key=f"goal-{ym}-")


def _goal_effect(dec, ym: str, adjust: dict):
    """이 신청을 추천대로 처리할 때 / 그냥 승인할 때 이 달 부족한 날 수."""
    base = _plan(ym)
    now = sa.goal_status(sa.apply_adjust(base, adjust))["부족"]
    def after(follow):
        a = dict(adjust)
        a[dec.day] = a.get(dec.day, 0.0) + sa.delta_if(dec, follow)
        return sa.goal_status(sa.apply_adjust(base, a))["부족"]
    f, n = after(True), after(False)
    msg = f"추천대로 처리하면 이 달 부족한 날 **{now} → {f}일**"
    if n != f:
        msg += f" · 그냥 승인하면 **{n}일**"
    st.markdown(f":material/flag: {msg}")


def _decision_card(dec, ym: str | None = None, adjust: dict | None = None, key: str = ""):
    with st.container(border=True):
        st.markdown(f"**:material/psychology: 에이전트 판단** {ACTION_BADGE[dec.action]}")
        st.markdown(dec.reason)
        if ym and dec.action != "변경 없음" and dec.rng:
            _goal_effect(dec, ym, adjust or {})
        if dec.rng:
            _, lo, hi = dec.rng
            kpis([("근무 코드", dec.shift or "—", f"{dec.lost_hours:,.1f}시간 빠짐"), ("그날 홀 근무시간", f"{dec.before:,.1f} → {dec.after:,.1f}시간", None),
                  ("필요 범위", f"{lo:,.0f}~{hi:,.0f}시간", "2주 전 매출 예측 기준")], key=key)
        for n in dec.notes:
            st.caption(f":material/info: {n}")
        if dec.candidates:
            st.markdown("**대체 후보** (그날 쉬는 홀 인원 · 문제 표시가 적고 추가 비용이 적은 순)")
            st.dataframe([{"이름": c.name, "구분": c.kind, "그 주 근무(시간)": c.week_hours, "이번 달 근무(시간)": c.month_hours,
                           "추가 비용(원)": c.extra_cost, "주의": ", ".join(c.flags) or "없음"} for c in dec.candidates],
                         hide_index=True, width="stretch", column_config=num_cols("그 주 근무(시간)", "이번 달 근무(시간)", "추가 비용(원)"))
            st.caption("PT 추가 비용 = 시급 × 들어오는 시간 + 늘어나는 주휴. 직원은 연봉이라 월 174시간 전까지 0원, 넘으면 OT라 금액은 따로 확인해야 해요.")


@register("hr.request")
def requests(leaf: Leaf):
    if not labor_data.available():
        return no_data(NO_FILES)
    rows = sa._foh_rows()
    first, last = rows["date"].min(), rows["date"].max()
    lead("직원이 휴대폰으로 보낸 신청이에요. 에이전트가 추천하고, 확정은 관리자가 해요.",
         "에이전트는 그날 빠지는 시간과 필요 근무시간 범위를 보고 **승인 권장 / 대체 후 승인 / 보류 권장**을 이유와 함께 추천해요. "
         f"실제 스케줄은 {first:%Y-%m-%d}~{team_plan.data_end():%Y-%m-%d}, {team_plan.draft_month()}은 ORDO 배치안(초안) 기준이에요.",
         ":material/how_to_reg:", key="req")
    _queue()
    with st.expander("직원 대신 신청 넣기", icon=":material/edit_calendar:"):
        _manual_form(rows, first, last)
    with st.expander("직원 접속 번호 발급", icon=":material/key:"):
        _pin_form()


@st.fragment(run_every=5)       # 직원이 새로 보낸 신청이 새로고침 없이 뜬다
def _queue():
    rows = sa._foh_rows()
    last = rows["date"].max()
    pending, adjust = store_db.requests(store_db.PENDING), store_db.adjustments()
    approved = store_db.requests(store_db.APPROVED)
    st.markdown(f"#### 대기 중인 신청 {len(pending)}건")
    if not pending:
        st.info("대기 중인 신청이 없어요.", icon=":material/inbox:")
    months = sorted({f"{r['day']:%Y-%m}" for r in pending if r["day"] <= last})
    for ym in months:
        _goal_card(ym, adjust, sum(f"{r['day']:%Y-%m}" == ym for r in approved))
    for r in pending:
        _request_card(r, last, adjust)
    done = [r for r in store_db.requests() if r["status"] != store_db.PENDING]
    if done:
        st.markdown("**처리한 신청**")
        st.dataframe([{"날짜": r["day"], "이름": r["name"], "종류": r["kind"], "상태": r["status"], "에이전트 추천": r["agent_action"] or "",
                       "대체": r["substitute"], "처리": r["decided_at"] or ""} for r in done], hide_index=True, width="stretch")


def _request_card(r: dict, last, adjust: dict):
    st.markdown(f"**{r['name']}** · {r['day']:%m/%d}({'월화수목금토일'[r['day'].weekday()]}) {r['kind']}"
                + (f" {r['cut_hours']:g}시간" if r["kind"] == "단축" else "") + f" · {r['created_at']} 접수" + (f" · {r['note']}" if r["note"] else ""))
    dec = None
    person = accounts.find_staff(r["name"])
    if person and person["dept"] != "FOH":
        st.caption(f":material/info: {person['dept']} 인원은 필요 근무시간 모델이 없어 추천 없이 직접 판단해 주세요.")
    elif r["day"] > last:
        st.caption(":material/info: 이 날짜의 스케줄이 아직 없어 추천할 수 없어요.")
    else:
        if r["day"] > team_plan.data_end():
            st.caption(":material/auto_awesome: 이 날짜는 실제 스케줄이 아니라 ORDO 배치안(초안) 기준으로 판단했어요.")
        dec = sa.evaluate_request(r["name"], r["day"], r["kind"], r["cut_hours"], adjust=adjust,
                                  unavailable=store_db.unavailable(r["day"]) | team_plan.trainees())
        _decision_card(dec, f"{r['day']:%Y-%m}", adjust, key=f"req{r['id']}-")
    b1, b2, _ = st.columns([1, 1, 3])
    for col, label, approve in ((b1, "승인", True), (b2, "반려", False)):
        col.button(label, key=f"hr_req_{label}_{r['id']}", width="stretch", icon=":material/check:" if approve else ":material/close:",
                   on_click=_decide, args=(r["id"], approve, dec))
    st.divider()


def _decide(request_id: int, approve: bool, dec):
    action = dec.action if dec else ""
    sub = dec.candidates[0].name if dec and dec.action == "대체 후 승인" else ""
    delta = sa.delta_if(dec, follow=dec.action != "보류") if dec else 0.0      # 보류 추천을 승인하면 그냥 승인과 같다
    store_db.decide(request_id, approve, st.session_state.user["name"] if st.session_state.get("user") else "", action, sub, delta)


def _manual_form(rows, first, last):
    c1, c2, c3, c4 = st.columns([2, 2, 2, 1.4])
    day = c1.date_input("날짜", value=min(max(get_today(), first), last), min_value=first, max_value=last, key="hr_req_day")
    names = sorted(rows[(rows["월"] == f"{day:%Y-%m}") & rows["집계"]]["이름"].unique())
    name = c2.selectbox("이름", names, key="hr_req_name", help="고른 날짜가 속한 달의 홀 명단이에요.")
    kind = c3.selectbox("종류", sa.REQUEST_KINDS, key="hr_req_kind")
    cut = c4.number_input("단축(시간)", 0.5, 8.0, 2.0, 0.5, key="hr_req_cut", disabled=kind != "단축")
    if st.button("대기열에 넣기", icon=":material/add:", key="hr_req_add") and name:
        if store_db.add_request(name, day, kind, cut, "관리자 입력"):
            st.rerun()
        st.warning("그 날짜에는 이미 대기 중이거나 승인된 신청이 있어요.")


def _pin_form():
    roster = accounts.staff_roster()
    have = store_db.names_with_pin()
    st.caption("아르바이트·사원이 휴대폰에서 로그인할 때 쓰는 번호예요. 다시 발급하면 이전 번호는 쓸 수 없어요.")
    c1, c2 = st.columns([2, 2])
    name = c1.selectbox("직원", [s["name"] for s in roster], key="hr_pin_name",
                        format_func=lambda n: f"{n} (발급됨)" if n in have else n)
    pin = c2.text_input("새 접속 번호 (숫자 4~8자리)", type="password", key="hr_pin_value")
    if st.button("발급", icon=":material/key:", key="hr_pin_set") and name:
        try:
            store_db.set_pin(name, pin)
            st.success(f"{name}님의 접속 번호를 발급했어요.")
        except ValueError as e:
            st.error(str(e))
