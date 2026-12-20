"""ORDO Team: 다음 달 배치안(초안) 화면 — 실제 스케줄이 끝난 다음 달을 예측 필요 근무시간·근무 가능 시간·교육 단계로 짠다."""
import pandas as pd
import streamlit as st

import approved_shift
import labor_data
import staffing_agent as sa
import store_db
import team_plan as tp
from menu import Leaf
from state import get_today
from views import register
from views.common import lead, kpis, no_data, y_axis
from views.hr import NO_FILES, _staffing_chart, roster_html

WARN_ICON = {"예산 초과": ":material/payments:", "책임자 없음": ":material/badge:", "인원 부족": ":material/group_remove:", "판단 불가": ":material/help:", "근무 과다": ":material/schedule:"}


def roster_rows(d: tp.Draft) -> tuple[list, list]:
    """배치안 → roster_html 입력. ORDO 가 넣은 칸은 ordo-add, 뺀 칸은 ordo-cut 표시."""
    r = approved_shift.apply(d.rows)
    days = sorted(pd.to_datetime(r["date"].unique()))
    marks = {}
    for c in d.changes:
        cls = "ordo-cut" if c["변경"].startswith("뺌") else "ordo-add"
        marks[(c["이름"], pd.Timestamp(c["날짜"]))] = (cls, f"ORDO: {c['변경']} — {c['이유']}")
    for _, x in r[r["변경"] != ""].iterrows():          # 관리자가 승인한 신청이 ORDO 표시보다 나중 일이다
        marks[(x["이름"], pd.Timestamp(x["date"]))] = ("ordo-add" if x["종류"] in approved_shift.WORKING else "", x["변경"])
    out = []
    for (rank, role, name, kind), g in r.groupby(["직급순위", "직급", "이름", "구분"], sort=True):
        work = g[g["종류"].isin(tp.WORK)]
        cells = {}
        for _, x in g.iterrows():
            ts = pd.Timestamp(x["date"])
            cells[ts] = (str(x["원문"]), str(x["종류"]), float(x["근무시간"]), *marks.get((name, ts), ()))
        out.append({"직급": role, "이름": name, "부서": "FOH", "구분": "직원" if kind == "직원" else "PT", "rank": rank,
                    "근무일수": int(work["date"].nunique()), "근무시간": float(work["근무시간"].sum()), "cells": cells})
    out.sort(key=lambda x: (x["구분"] != "직원", x["rank"], x["이름"]))
    return days, out


def _need_chart(plan, ym: str):
    import altair as alt
    d = plan[plan["필요인원"].notna()].copy()
    d["날짜"] = pd.to_datetime(d["날짜"])
    x = alt.X("날짜:T", axis=alt.Axis(format="%m-%d", labelAngle=0, title=None))
    band = alt.Chart(d).mark_bar(size=22, color="#B0B8C1", opacity=0.35, cornerRadius=3).encode(
        x=x, y=alt.Y("필요인원_하한:Q", axis=y_axis("명")), y2="필요인원_상한:Q")
    bars = alt.Chart(d).mark_bar(size=9, cornerRadiusTopLeft=4, cornerRadiusTopRight=4, color="#3182F6").encode(
        x=x, y="인원:Q", tooltip=[alt.Tooltip("날짜:T", format="%Y-%m-%d"), "요일:N", alt.Tooltip("필요인원:Q", title="필요(명)"),
                                  alt.Tooltip("필요인원_하한:Q", title="최소(명)"), alt.Tooltip("필요인원_상한:Q", title="최대(명)"),
                                  alt.Tooltip("인원:Q", title="배치안(명)"), alt.Tooltip("예상매출:Q", format=",.0f", title="예상 매출(원)")])
    tick = alt.Chart(d).mark_tick(color="#1B64DA", thickness=2, size=14).encode(x=x, y="필요인원:Q")
    st.altair_chart((band + bars + tick).properties(height=300, background="#FFFFFF", title=alt.TitleParams(
        f"{ym} 날짜별 홀 인원 — 막대: 배치안 · 띠: 필요 범위 · 선: 필요 인원", anchor="start", fontSize=13, fontWeight=600, color="#333D4B")),
        width="stretch", alt=f"{ym} 날짜별 필요 인원과 배치안 인원")


def _need_table(plan, ym: str, sales_end):
    t = plan[plan["판단"] != "휴점"]
    rows = [{"날짜": r["날짜"], "요일": r["요일"], "예상 매출(원)": round(r["예상매출"]) if r["예상매출"] == r["예상매출"] else None,
             "필요 인원": f"{r['필요인원']:.0f}명 ({r['필요인원_하한']:.0f}~{r['필요인원_상한']:.0f})" if r["필요인원"] == r["필요인원"] else "—",
             "배치안(명)": r["인원"], "판단": r["판단"], "실제 매출(원)": r["실제매출"] if r["실제매출"] == r["실제매출"] else None,
             "예측 오차": f"{(r['예상매출'] / r['실제매출'] - 1) * 100:+.0f}%" if r["실제매출"] == r["실제매출"] and r["실제매출"] else ""}
            for _, r in t.iterrows()]
    df = pd.DataFrame(rows)
    if df["실제 매출(원)"].isna().all():
        df = df.drop(columns=["실제 매출(원)", "예측 오차"])        # 실제 매출이 들어오면 열이 생긴다
    st.dataframe(df, hide_index=True, width="stretch", alt=f"{ym} 날짜별 필요 인원표",
                 column_config={"예상 매출(원)": st.column_config.NumberColumn(format="localized"),
                                "실제 매출(원)": st.column_config.NumberColumn(format="localized")})
    passed = t[t["실제매출"].notna()]
    if passed.empty:
        st.caption(f":material/update: {ym} 실제 매출은 아직 없어요. 매출 자료를 넣으면 지난 날은 실제와 예측 오차를 보여 주고, 남은 날은 새 자료로 다시 예측해요.")
    else:
        err = (passed["예상매출"] - passed["실제매출"]).abs().sum() / passed["실제매출"].sum() * 100
        st.caption(f":material/update: 지난 {len(passed)}일 매출 예측 오차 {err:.1f}% · 남은 날은 {sales_end:%m/%d}까지의 매출로 다시 예측했어요.")


@register("hr.draft")
def draft(leaf: Leaf):
    if not labor_data.available():
        return no_data(NO_FILES)
    d = tp.current()
    ym, end = d.ym, tp.data_end()
    sales_end = sa.sales_history().index.max()
    lead(f"{ym} 배치안은 매출 예측으로 짠 초안이에요. 확정은 관리자가 해요.",
         f"실제 스케줄은 **{end:%Y-%m-%d}**까지예요. ORDO가 날짜마다 매출을 예측하고 **그날 홀에 몇 명이 필요한지** 낸 뒤 그 인원에 맞춰 짰어요. "
         f"예측은 **{sales_end:%m/%d}까지의 매출**로 냈고, 매출·스케줄 자료가 새로 들어오면 남은 날 예측과 배치안을 자동으로 다시 계산해요. "
         "누가 들어갈지는 평소 근무 패턴으로 채운 참고안이에요.", ":material/calendar_view_week:", key="draft")
    plan = sa.apply_adjust(sa.month_plan(ym), store_db.adjustments())        # 승인한 신청까지 반영
    v = plan["판단"].value_counts()
    b = tp.budget(ym)
    cost = tp.pt_cost(d.rows)
    subs = store_db.availability_updated(ym)
    kpis([("필요 범위 안", f"{int(v.get('적정', 0))}일", f"부족 {int(v.get('부족', 0))}일 · 여유 {int(v.get('여유', 0))}일"),
          ("PT 인건비(추정)", f"{cost / 1e4:,.0f}만 원", f"기준 {b['기준'] / 1e4:,.0f}만 원" if b else "기준 없음"),
          ("ORDO가 고친 칸", f"{len(d.changes)}개", "평소 패턴 대비"),
          ("근무 가능 시간 제출", f"{len(subs)}명", "직원 휴대폰")])
    if d.warnings:
        for w in d.warnings:
            when = f"{w['날짜']:%m/%d} " if w["날짜"] else ""
            st.warning(f"**{w['종류']}** · {when}{w['내용']}", icon=WARN_ICON.get(w["종류"], ":material/warning:"))
    else:
        st.success("예산·책임자·인원 경고가 없어요.", icon=":material/check_circle:")
    tab_need, tab_roster, tab_chart, tab_changes, tab_how = st.tabs(
        [":material/groups: 날짜별 필요 인원", ":material/calendar_month: 사람별 배치안", ":material/bar_chart: 필요 시간 대비",
         ":material/edit_note: 바꾼 이유", ":material/fact_check: 만드는 법과 검증"])
    with tab_need:
        _need_chart(plan, ym)
        _need_table(plan, ym, sales_end)
    with tab_roster:
        st.html('<div class="roster-legend"><span class="k">B20.5</span> 근무 코드 <span class="k ordo-add">C20.5</span> ORDO가 넣은 근무 '
                '<span class="k off ordo-cut">휴</span> ORDO가 뺀 근무 <span class="k leave">교육</span> Guide 수료 전 동반 근무(필요 시간에 안 셈)'
                '<em>칸에 마우스를 올리면 바꾼 이유가 보여요.</em></div>')
        days, rows = roster_rows(d)
        st.html(roster_html(days, rows, get_today()))
    with tab_chart:
        _staffing_chart(plan, f"{ym} 배치안")
    with tab_changes:
        if d.changes:
            st.dataframe([{"날짜": c["날짜"], "이름": c["이름"], "변경": c["변경"], "이유": c["이유"]} for c in d.changes],
                         hide_index=True, width="stretch", alt=f"{ym} 배치안에서 ORDO가 바꾼 근무")
        else:
            st.info("평소 패턴 그대로 필요 범위 안이라 바꾼 곳이 없어요.", icon=":material/check_circle:")
        if subs:
            st.caption("근무 가능 시간 마지막 제출: " + " · ".join(f"{n} {t}" for n, t in sorted(subs.items())))
    with tab_how:
        st.markdown((
            f"1. **평소 패턴**: 같은 요일 유형(월~토, 일·공휴일)의 최근 {tp.PATTERN_LOOKBACK}번 중 {tp.PATTERN_MIN}번 이상 일한 사람을 그 요일에 가장 자주 쓴 근무 코드로 넣어요. "
            "쉬는 요일이 돌아가는 사람이 있어서, 주마다 최근 4주 주당 근무일 수를 넘으면 덜 일한 요일·평일부터 빼요.\n"
            "2. **근무 가능 시간**: 못 나오는 날은 빼고, 더 나올 수 있다고 낸 날은 채울 때 먼저 써요.\n"
            "3. **필요 근무시간**: 매출 예측으로 낸 필요 범위보다 모자라면 그날 쉬는 사람을 주휴·OT·연속 근무 문제가 적고 비용이 적은 순으로 넣고, "
            "넘치면 그 주 근무가 많은 PT를 하한 아래로 내려가지 않는 만큼만 빼요.\n"
            "4. **책임자·근무 과다**: 지난 자료에서 모든 영업일에 정직원이 1명 이상 있었어요. 정직원이 없는 날은 정직원부터 넣어요. 한 사람의 월 근무시간이 본인의 최근 3개월 최대보다 8시간 넘게 많으면 경고해요.\n"
            "5. **교육 단계**: 지난달 스케줄에 없던 신입·복귀자는 Guide를 수료하기 전까지 혼자 맡지 않도록 '교육' 동반 근무로만 넣고, 필요 시간과 대체 후보에서 빼요.\n"
            + (f"6. **예산**: 최근 {len(b['기준월'])}개월({', '.join(b['기준월'])}) PT 인건비 ÷ 매출 = {b['비율'] * 100:.1f}% × {ym} 예상 매출 "
               f"{b['예상매출'] / 1e8:,.2f}억 원 = 기준 {b['기준'] / 1e4:,.0f}만 원. 배치안 PT 인건비(시급 × 시간 + 주휴)가 넘으면 경고해요.\n" if b else "")
            + "\n**필요 인원** = 필요 근무시간 ÷ 직전 12개월 같은 묶음(평일·토·일·공휴일)의 1인 평균 근무시간, 반올림.\n\n"
            "**검증** — 2024-10~2026-10의 732일을 그날 2주 전 자료만으로 예측해 실제 근무 인원과 비교했어요. "
            "**±1명 안에 맞은 날 85%** (같은 요일 최근 4주 그대로는 80%). 일·공휴일 70% vs 50%, 토 75% vs 62%, 평일 91% vs 92%예요. "
            "매출 예측 오차는 2주 전 예측 14.9%, 전날 예측 14.6%라 새 자료를 넣을수록 조금 나아져요. "
            "사람별 배치는 참고안이에요 — 같은 방법으로 2026-08~11을 짜 보면 날짜별 근무시간 오차는 7.3~14.9%지만, 누가 일하는지는 56~67%만 같아요. "
            "개인 사정은 자료에 없어서 직원이 휴대폰으로 낸 근무 가능 시간으로 메워요.").replace("~", "\\~"))        # ~ 두 개 사이가 취소선이 되지 않게
