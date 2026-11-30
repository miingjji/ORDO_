"""스케줄(인력) 에이전트의 판단 기준 — 일자별 홀 적정 근무시간 (Streamlit 비의존).

평소 수준 = 하루 홀 근무시간 ≈ a + b × 순매출(백만 원), 일유형 묶음(평일·토·일·공휴일)별로 직전 12개월에 맞춘 직선.
판단할 때는 그날의 2주 전 매출 예측(sales_forecast, horizon=14)을 넣는다 — 스케줄을 짤 때 알 수 있는 값만 쓴다.
범위 = 예측 × 과거 오차 배율(P10~P90). 스케줄상 근무시간이 범위 밖이면 '부족' / '여유'.

휴게 시간은 현장 재량이라 넣지 않는다(사용자 결정 2026-11-30). 근무시간은 스케줄 근무 코드의 실근무시간(휴게 제외) 합.

검증(python staffing_agent.py, 2026-11-30): 2024-10~2026-10 730일, 일 홀 근무시간 WAPE 12.2%
(같은 요일 최근 4주 그대로 15.2%; 평일 13.4 vs 13.3 으로 같음, 일·공휴일 11.4 vs 21.5).
"""
from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache

import numpy as np
import pandas as pd

HORIZON = 14                 # 스케줄을 짜는 시점 = 그날 2주 전
FIT_MONTHS = 12
MIN_FIT_DAYS = 250
# 실제/예측 배율의 P10·P90 (위 검증의 '예측매출 모델' 잔차, 2024-10~2026-10). 다시 구하려면 backtest() 결과로 bands_from().
BANDS = {"평일": (0.81, 1.25), "토": (0.87, 1.19), "일·공휴일": (0.85, 1.24)}
STATUS = ("부족", "적정", "여유")


def _sf():
    import sales_forecast
    return sales_forecast


def group_of(d: date) -> str:
    sf = _sf()
    return sf.GROUPS[sf.day_type(d)]


@lru_cache(maxsize=4)
def daily_hours(dept: str = "FOH") -> pd.DataFrame:
    """날짜별 스케줄상 근무시간·근무 인원 (근무·훈련, 부서 중복은 주 부서만). index=date."""
    import labor_data
    if not labor_data.available():
        return pd.DataFrame(columns=["시간", "인원"])
    d = labor_data._t("근무일별")
    d = d[(d["부서"] == dept) & d["집계"] & d["종류"].isin(["근무", "훈련"])]
    h = d.groupby("날짜").agg(시간=("근무시간", "sum"), 인원=("이름", "nunique"))
    h.index = [date.fromisoformat(x) for x in h.index]
    return h.sort_index()


@lru_cache(maxsize=1)
def sales_history() -> pd.Series:
    return _sf().load_history()


def fit(hours: pd.DataFrame, sales: pd.Series, before: date) -> dict:
    """before 직전 12개월로 {묶음: (a, b)}. 근무시간 = a + b × 매출(백만 원)."""
    start = date(before.year - 1, before.month, 1) if before.day == 1 else before - timedelta(days=365)
    df = hours.join(sales.rename("매출"), how="inner")
    df = df[(df.index >= start) & (df.index < before)]
    if len(df) < MIN_FIT_DAYS:
        return {}
    out = {}
    for g, x in df.groupby([group_of(i) for i in df.index]):
        if len(x) >= 10:
            b, a = np.polyfit(x["매출"] / 1e6, x["시간"], 1)
            out[g] = (float(a), float(b))
    return out


def need(model: dict, d: date, sales: float) -> tuple[float, float, float] | None:
    """(필요 근무시간 중앙, 하한, 상한)."""
    g = group_of(d)
    if g not in model or sales is None:
        return None
    a, b = model[g]
    mid = a + b * sales / 1e6
    lo, hi = BANDS[g]
    return mid, mid * lo, mid * hi


def judge(hours: float, rng: tuple[float, float, float]) -> str:
    _, lo, hi = rng
    return "부족" if hours < lo else "여유" if hours > hi else "적정"


def month_plan(ym: str, dept: str = "FOH") -> pd.DataFrame:
    """그 달 날짜별: 예상 매출(2주 전 예측)·필요 근무시간 범위·스케줄 근무시간·판단, 실제 매출이 있으면 함께."""
    import store_calendar as sc
    y, m = map(int, ym.split("-"))
    first = date(y, m, 1)
    last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    hours, sales = daily_hours(dept), sales_history()
    model = fit(hours, sales, first)
    rows = []
    for i in range((last - first).days + 1):
        d = first + timedelta(days=i)
        closed = sc.is_closed(d)
        sched = hours["시간"].get(d)
        fc = None if closed else _sf().forecast(sales, d, horizon=HORIZON)
        rng = need(model, d, fc) if fc else None
        rows.append({
            "날짜": d, "요일": "월화수목금토일"[d.weekday()], "묶음": group_of(d),
            "예상매출": fc, "실제매출": sales.get(d),
            "필요_중앙": rng[0] if rng else None, "필요_하한": rng[1] if rng else None, "필요_상한": rng[2] if rng else None,
            "스케줄시간": sched, "인원": hours["인원"].get(d),
            "판단": "휴점" if closed else "스케줄 없음" if sched is None else (judge(sched, rng) if rng else "판단 불가"),
        })
    return pd.DataFrame(rows)


def months() -> list[str]:
    h = daily_hours()
    return sorted({f"{d:%Y-%m}" for d in h.index})


# ---------------- 검증 ----------------
def backtest(start: date, end: date, dept: str = "FOH") -> pd.DataFrame:
    """[start, end] 날마다: 직전 12개월 모델 + 2주 전 매출 예측으로 필요 근무시간을 내고 실제 스케줄과 비교.
    기준선 = 같은 요일 최근 4주 실제 근무시간 중앙값(달 시작 전까지)."""
    hours, sales = daily_hours(dept), sales_history()
    rows, models = [], {}
    for d, r in hours[(hours.index >= start) & (hours.index <= end)].iterrows():
        if d not in sales.index:
            continue
        key = (d.year, d.month)
        if key not in models:
            models[key] = fit(hours, sales, date(d.year, d.month, 1))
        fc = _sf().forecast(sales, d, horizon=HORIZON)
        rng = need(models[key], d, fc) if fc else None
        prev = hours[(hours.index < date(d.year, d.month, 1)) & [i.weekday() == d.weekday() for i in hours.index]]["시간"].tail(4)
        if rng and len(prev):
            rows.append({"date": d, "group": group_of(d), "actual": r["시간"], "pred": rng[0], "habit": float(prev.median())})
    return pd.DataFrame(rows)


def wape(bt: pd.DataFrame, col: str = "pred") -> float:
    return float((bt["actual"] - bt[col]).abs().sum() / bt["actual"].sum() * 100)


def bands_from(bt: pd.DataFrame, lo=0.1, hi=0.9) -> dict:
    r = (bt["actual"] / bt["pred"]).groupby(bt["group"])
    return {g: (round(float(x.quantile(lo)), 2), round(float(x.quantile(hi)), 2)) for g, x in r}


if __name__ == "__main__":
    bt = backtest(date(2024, 10, 1), date(2026, 10, 31))
    print(f"{bt['date'].min()} ~ {bt['date'].max()} {len(bt)}일  WAPE 모델 {wape(bt):.1f}%  요일 습관 {wape(bt, 'habit'):.1f}%")
    for g, x in bt.groupby("group"):
        print(f"  {g}: 모델 {wape(x):.1f}%  습관 {wape(x, 'habit'):.1f}%")
    print("범위(P10~P90 배율):", bands_from(bt))
