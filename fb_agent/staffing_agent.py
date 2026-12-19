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


# ---------------- 새 자료가 들어오면 다시 계산 ----------------
def data_version() -> tuple:
    """매출·스케줄 정제 파일의 (이름, 수정 시각). 파일을 새로 넣으면 바뀐다."""
    import labor_data
    files = sorted((_sf().DATA / "cleaned").glob("20*/매출일자별_정제.csv")) + sorted(labor_data.DIR.glob("*.csv"))
    return tuple((f.name, f.stat().st_mtime_ns) for f in files)


_SEEN: list = []


def refresh() -> bool:
    """정제 파일이 바뀌었으면 캐시를 비워 예측·배치안을 새 자료로 다시 계산하게 한다. 비웠으면 True."""
    v = data_version()
    if _SEEN and _SEEN[0] == v:
        return False
    first = not _SEEN
    _SEEN[:] = [v]
    if first:
        return False
    import labor_data
    import team_plan
    for f in (daily_hours, sales_history, _actual_rows, labor_data._read, team_plan._cached, team_plan._forecast):
        f.cache_clear()
    return True


def forecast_for(d: date) -> float | None:
    """그날 매출 예측. 실제 스케줄이 있는 날은 스케줄을 짤 때(2주 전) 알 수 있던 자료만,
    배치안 날짜(스케줄 자료가 끝난 뒤)는 지금 있는 가장 최근 매출까지 써서 자료가 들어올 때마다 다시 낸다."""
    sales = sales_history()
    sched_end = daily_hours().index.max()
    h = HORIZON if d <= sched_end else max(1, (d - sales.index.max()).days)
    return _sf().forecast(sales, d, horizon=h)


def per_person(hours: pd.DataFrame, before: date) -> dict:
    """{묶음: 1인 평균 근무시간} — before 직전 12개월. 필요 근무시간 ÷ 이 값 = 필요 인원."""
    start = date(before.year - 1, before.month, 1)
    h = hours[(hours.index >= start) & (hours.index < before)]
    return {g: float(x["시간"].sum() / x["인원"].sum()) for g, x in h.groupby([group_of(i) for i in h.index]) if x["인원"].sum()}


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
    """그 달 날짜별: 예상 매출(forecast_for)·필요 근무시간 범위·필요 인원·스케줄 근무시간·판단, 실제 매출이 있으면 함께."""
    import store_calendar as sc
    y, m = map(int, ym.split("-"))
    first = date(y, m, 1)
    last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    hours, sales = daily_hours(dept), sales_history()
    model = fit(hours, sales, first)
    sched_h = schedule_hours(dept)
    drafted = first > hours.index.max() if len(hours) else False
    pp = per_person(hours, first)
    rows = []
    for i in range((last - first).days + 1):
        d = first + timedelta(days=i)
        closed = sc.is_closed(d)
        sched = sched_h["시간"].get(d)
        fc = None if closed else forecast_for(d)
        rng = need(model, d, fc) if fc else None
        per = pp.get(group_of(d))
        ppl = [max(1, round(x / per)) for x in rng] if rng and per else [None] * 3
        rows.append({
            "날짜": d, "요일": "월화수목금토일"[d.weekday()], "묶음": group_of(d),
            "예상매출": fc, "실제매출": sales.get(d),
            "필요_중앙": rng[0] if rng else None, "필요_하한": rng[1] if rng else None, "필요_상한": rng[2] if rng else None,
            "필요인원": ppl[0], "필요인원_하한": ppl[1], "필요인원_상한": ppl[2],
            "스케줄시간": sched, "인원": sched_h["인원"].get(d), "초안": drafted,
            "판단": "휴점" if closed else "스케줄 없음" if sched is None else (judge(sched, rng) if rng else "판단 불가"),
        })
    return pd.DataFrame(rows)


def months() -> list[str]:
    """스케줄이 있는 달 + 배치안 달."""
    h = schedule_hours()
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


def headcount_backtest(bt: pd.DataFrame, dept: str = "FOH") -> pd.DataFrame:
    """backtest() 결과를 인원으로: 필요 근무시간 ÷ 직전 12개월 1인 평균 근무시간 → 반올림 인원, 실제 근무 인원과 비교."""
    hours = daily_hours(dept)
    out, pps = [], {}
    for _, r in bt.iterrows():
        first = date(r["date"].year, r["date"].month, 1)
        pp = pps.setdefault(first, per_person(hours, first))
        out.append({"date": r["date"], "group": r["group"], "actual": int(hours["인원"][r["date"]]),
                    "pred": round(r["pred"] / pp[r["group"]]), "habit": round(r["habit"] / pp[r["group"]])})
    return pd.DataFrame(out)


def within(hb: pd.DataFrame, col: str = "pred", k: int = 1) -> float:
    """±k명 안에 맞은 날 비율(%)."""
    return float(((hb[col] - hb["actual"]).abs() <= k).mean() * 100)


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
    hb = headcount_backtest(bt)
    print(f"필요 인원 ±1명 안: 모델 {within(hb):.0f}%  요일 습관 {within(hb, 'habit'):.0f}%  인원 오차 모델 {wape(hb):.1f}% 습관 {wape(hb, 'habit'):.1f}%")
    for g, x in hb.groupby("group"):
        print(f"  {g}: ±1명 모델 {within(x):.0f}%  습관 {within(x, 'habit'):.0f}%  (실제 평균 {x['actual'].mean():.1f}명)")


# ---------------- 신청 처리 (휴무·연차·대휴·근무 단축) ----------------
from dataclasses import dataclass, field   # noqa: E402

REQUEST_KINDS = ("휴무", "연차", "대휴", "단축")
SMALL_GAP = 4.0            # 범위보다 이 시간 미만으로 모자라면 '약간 부족' — 근무 연장으로 메울 수 있는 정도(한 사람 근무의 절반 미만)
WAGE = {"PT": 10400, "PT리더": 12000}
BASE_HOURS = 174
MAX_STREAK = 6             # 이 일수 이상 연속 근무가 되면 표시


@dataclass
class Candidate:
    name: str
    kind: str              # 직원·PT·PT리더
    week_hours: float      # 그 주(월~일) 스케줄 근무시간
    month_hours: float
    add_hours: float
    extra_cost: float | None   # 추가 인건비 추정(원). 직원은 연봉이라 OT 전까지 0, OT 는 금액 미상이라 None
    flags: list = field(default_factory=list)


@dataclass
class Decision:
    action: str            # 변경 없음 · 승인 · 승인+연장 · 대체 후 승인 · 보류
    reason: str
    name: str
    day: date
    kind: str
    shift: str = ""
    lost_hours: float = 0.0
    before: float | None = None
    after: float | None = None
    rng: tuple | None = None
    candidates: list = field(default_factory=list)
    notes: list = field(default_factory=list)


@lru_cache(maxsize=4)
def _actual_rows(dept: str = "FOH") -> pd.DataFrame:
    """실제 스케줄(정제 자료)의 그 부서 행. 캐시를 공유하니 고치지 말고 걸러서만 쓴다."""
    import labor_data
    d = labor_data._t("근무일별")
    d = d[d["부서"] == dept].copy()
    d["date"] = [date.fromisoformat(x) for x in d["날짜"].astype(str)]
    return d


def _foh_rows(dept: str = "FOH") -> pd.DataFrame:
    """실제 스케줄 + 그 다음 달 ORDO 배치안(초안, team_plan). 초안 행은 '초안' 열이 True."""
    d = _actual_rows(dept).assign(초안=False)
    if dept != "FOH":
        return d
    import team_plan
    return pd.concat([d, team_plan.current(dept).rows.assign(초안=True)], ignore_index=True)


def schedule_hours(dept: str = "FOH") -> pd.DataFrame:
    """daily_hours(실제) + 배치안 달의 날짜별 근무시간·인원. 필요 시간 모델을 맞출 때는 실제(daily_hours)만 쓴다."""
    h = daily_hours(dept)
    if dept != "FOH":
        return h
    import team_plan
    r = team_plan.current(dept).rows
    r = r[r["종류"].isin(["근무", "훈련"])]
    dh = r.groupby("date").agg(시간=("근무시간", "sum"), 인원=("이름", "nunique"))
    return pd.concat([h, dh[~dh.index.isin(h.index)]]).sort_index()


def _paid_holiday(h: float) -> float:
    return min(h, 40) / 40 * 8 if h >= 15 else 0.0


def _streak(dates_worked: set, day: date) -> int:
    n, d = 1, day - timedelta(days=1)
    while d in dates_worked:
        n, d = n + 1, d - timedelta(days=1)
    d = day + timedelta(days=1)
    while d in dates_worked:
        n, d = n + 1, d + timedelta(days=1)
    return n


def assess(kind: str, week: float, month_hours: float, streak: int, add_hours: float) -> tuple[float | None, list]:
    """그날 add_hours 를 더 넣을 때 (추가 비용, 문제 표시). week·month_hours = 넣기 전 그 주·그 달 근무시간, streak = 넣으면 연속 근무일."""
    flags, cost = [], None
    if kind in WAGE:
        w = WAGE[kind]
        cost = add_hours * w + (_paid_holiday(week + add_hours) - _paid_holiday(week)) * w
        if week < 15 <= week + add_hours:
            flags.append("주휴 새로 생김")
    else:
        cost = 0.0
        if month_hours + add_hours > BASE_HOURS:
            flags.append(f"월 {BASE_HOURS}시간 초과(OT {month_hours + add_hours - BASE_HOURS:.1f}시간)")
            cost = None
    if streak >= MAX_STREAK:
        flags.append(f"{streak}일 연속 근무")
    return cost, flags


def candidates(day: date, add_hours: float, exclude: str, rows: pd.DataFrame | None = None) -> list[Candidate]:
    """그날 '휴무'인 사람에게 add_hours 를 넣었을 때의 부담. 문제 표시가 적고 추가 비용이 적은 순."""
    d = _foh_rows() if rows is None else rows
    month = f"{day:%Y-%m}"
    off = d[(d["date"] == day) & (d["종류"] == "휴무") & (d["이름"] != exclude) & d["집계"]]
    mon = day - timedelta(days=day.weekday())
    out = []
    for _, r in off.iterrows():
        mine = d[(d["이름"] == r["이름"]) & d["종류"].isin(["근무", "훈련"]) & d["집계"]]
        week = float(mine[(mine["date"] >= mon) & (mine["date"] <= mon + timedelta(days=6))]["근무시간"].sum())
        mh = float(mine[mine["월"] == month]["근무시간"].sum())
        cost, flags = assess(r["구분"], week, mh, _streak(set(mine["date"]), day), add_hours)
        out.append(Candidate(r["이름"], r["구분"], week, mh, add_hours, cost, flags))
    out.sort(key=lambda c: (len(c.flags), c.extra_cost if c.extra_cost is not None else 1e12, c.week_hours))
    return out


def evaluate_request(name: str, day: date, kind: str, cut_hours: float = 0.0, dept: str = "FOH", adjust: dict | None = None,
                     unavailable: set | None = None) -> Decision:
    """신청을 관찰하고 행동을 고른다: 그 사람이 빠지면(또는 줄이면) 그날 홀 근무시간이 필요 범위 안인지 → 승인 / 연장 제안 / 대체 / 보류.
    adjust = 앞서 처리한 신청으로 바뀐 근무시간(날짜 → ±시간). 그날 상태에 먼저 반영한다."""
    rows = _foh_rows(dept)
    me = rows[(rows["이름"] == name) & (rows["date"] == day)]
    dec = Decision("변경 없음", "", name, day, kind)
    if len(me) and me.iloc[0]["종류"] == "교육":            # 배치안의 Guide 수료 전 동반 근무
        dec.action, dec.shift = "승인", str(me.iloc[0]["원문"])
        dec.reason = (f"{day:%m/%d} {name}님 근무는 Guide 수료 전 '교육' 동반 근무라 필요 근무시간에 들어가지 않아요. "
                      "빠져도 홀 인원은 그대로예요. 교육 일정만 다른 날로 다시 잡아 주세요.")
        return dec
    if me.empty or me.iloc[0]["종류"] not in ("근무", "훈련"):
        dec.reason = f"{day:%m/%d}에 {name}님은 근무가 없어요 (스케줄: {me.iloc[0]['종류'] if len(me) else '기록 없음'}). 바꿀 게 없어요."
        return dec
    r = me.iloc[0]
    dec.shift = str(r["원문"])
    dec.lost_hours = float(r["근무시간"]) if kind != "단축" else min(float(cut_hours), float(r["근무시간"]))
    hours, sales = daily_hours(dept), sales_history()
    dec.before = float(schedule_hours(dept)["시간"].get(day, 0.0)) + float((adjust or {}).get(day, 0.0))
    dec.after = dec.before - dec.lost_hours
    model = fit(hours, sales, date(day.year, day.month, 1))
    fc = forecast_for(day)
    dec.rng = need(model, day, fc) if fc else None
    if kind in ("연차", "대휴"):
        dec.notes.append(f"{kind} 잔여 일수는 스케줄 자료에 없어 직접 확인해 주세요.")
    if dec.rng is None:
        dec.action, dec.reason = "보류", "그날 필요 근무시간을 계산할 수 없어요(매출 예측 불가). 직접 판단해 주세요."
        return dec
    _, lo, hi = dec.rng
    if judge(dec.before, dec.rng) == "부족":
        dec.notes.append(f"신청 전에도 이미 필요 범위({lo:,.0f}시간~)보다 {lo - dec.before:,.1f}시간 모자란 날이에요.")
    gap = lo - dec.after
    if gap <= 0:
        dec.action = "승인"
        dec.reason = f"빠져도 {dec.after:,.1f}시간으로 필요 범위 {lo:,.0f}~{hi:,.0f}시간 안이에요."
        return dec
    if gap < SMALL_GAP:
        dec.action = "승인+연장"
        dec.reason = (f"빠지면 {dec.after:,.1f}시간으로 범위보다 {gap:,.1f}시간 모자라요. 한 사람 근무의 절반이 안 되는 차이라, "
                      f"그날 근무자 중 한두 명이 {gap:,.1f}시간 정도 연장하면 돼요.")
        return dec
    dec.candidates = [c for c in candidates(day, dec.lost_hours, name, rows) if c.name not in (unavailable or set())]
    clean = [c for c in dec.candidates if not c.flags]
    if clean:
        dec.action = "대체 후 승인"
        c = clean[0]
        dec.reason = (f"빠지면 {dec.after:,.1f}시간으로 범위보다 {gap:,.1f}시간 모자라요. 그날 쉬는 {c.name}({c.kind}, 그 주 {c.week_hours:,.1f}시간)이 "
                      f"{dec.shift}로 들어오면 문제 없이 메울 수 있어요" + (f" (추가 비용 약 {c.extra_cost:,.0f}원)." if c.extra_cost else "."))
    else:
        dec.action = "보류"
        dec.reason = (f"빠지면 {dec.after:,.1f}시간으로 범위보다 {gap:,.1f}시간 모자라고, 그날 쉬는 사람이 "
                      + ("없어요." if not dec.candidates else "모두 주휴·OT·연속 근무 문제가 생겨요.") + " 다른 날로 조정을 권해요.")
    return dec


# ---------------- 목표: 이 달 모든 영업일을 필요 범위 안으로 ----------------
GOAL = "이 달 모든 영업일의 홀 근무시간을 필요 범위 안으로 유지"


def apply_adjust(plan: pd.DataFrame, adjust: dict | None) -> pd.DataFrame:
    """처리한 신청으로 바뀐 근무시간(날짜 → ±시간)을 스케줄에 반영해 판단을 다시 매긴다."""
    p = plan.copy()
    for d, delta in (adjust or {}).items():
        m = p["날짜"] == d
        if m.any() and p.loc[m, "스케줄시간"].notna().all():
            p.loc[m, "스케줄시간"] = p.loc[m, "스케줄시간"] + delta
    ok = p["필요_하한"].notna() & p["스케줄시간"].notna() & ~p["판단"].isin(["휴점", "스케줄 없음"])
    p.loc[ok, "판단"] = [judge(h, (mid, lo, hi)) for h, mid, lo, hi in
                        p.loc[ok, ["스케줄시간", "필요_중앙", "필요_하한", "필요_상한"]].itertuples(index=False)]
    return p


def goal_status(plan: pd.DataFrame) -> dict:
    """{'부족': n, '여유': n, '적정': n, '판단': n, '달성': bool}."""
    v = plan["판단"].value_counts()
    judged = int(sum(v.get(k, 0) for k in STATUS))
    return {"부족": int(v.get("부족", 0)), "여유": int(v.get("여유", 0)), "적정": int(v.get("적정", 0)),
            "판단": judged, "달성": int(v.get("부족", 0)) == 0}


def delta_if(dec: "Decision", follow: bool = True) -> float:
    """이 신청을 처리했을 때 그날 홀 근무시간 변화. follow=True 면 에이전트 추천대로, False 면 '그냥 승인'."""
    if dec.action == "변경 없음":
        return 0.0
    if not follow:
        return -dec.lost_hours
    if dec.action == "승인":
        return -dec.lost_hours
    if dec.action == "승인+연장":
        return -dec.lost_hours + (dec.rng[1] - dec.after)       # 하한까지 연장
    if dec.action == "대체 후 승인":
        return 0.0                                              # 같은 근무 코드로 대체
    return 0.0                                                  # 보류: 바뀌지 않음


# ---------------- 검증: 추천을 따르면 목표를 지키는가 ----------------
def request_backtest(ym: str, kind: str = "연차", dept: str = "FOH") -> pd.DataFrame:
    """그 달 근무가 있는 사람·날마다 '그날 연차를 쓰겠다'는 가상의 신청을 하나씩 넣어 본다(한 번에 하나).
    에이전트 추천대로 처리했을 때와 무조건 승인했을 때, 그날이 필요 범위 아래로 떨어지는지 비교한다."""
    rows = _foh_rows(dept)
    on = rows[(rows["월"] == ym) & rows["종류"].isin(["근무", "훈련"]) & rows["집계"]]
    out = []
    for _, r in on.iterrows():
        dec = evaluate_request(r["이름"], r["date"], kind)
        if dec.rng is None or dec.before is None:
            continue
        _, lo, hi = dec.rng
        follow, naive = dec.before + delta_if(dec, True), dec.before + delta_if(dec, False)
        out.append({"날짜": r["date"], "이름": r["이름"], "추천": dec.action, "신청 전 부족": dec.before < lo,
                    "추천대로 부족": follow < lo - 1e-9, "그냥 승인 부족": naive < lo - 1e-9,
                    "대체 비용": dec.candidates[0].extra_cost if dec.action == "대체 후 승인" else 0.0,
                    "대체 주의": bool(dec.candidates[0].flags) if dec.action == "대체 후 승인" else False})
    return pd.DataFrame(out)


