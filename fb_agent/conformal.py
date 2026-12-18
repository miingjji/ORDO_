"""예측 구간 (split conformal prediction) — 점 예측 하나 대신 '실제가 이 안에 들어올 범위'를 낸다.

방법
  1. 지난 예측의 오차 점수를 모은다(보정 자료). 점수는 둘 중 하나:
       ratio  = 실제 / 예측                    → 구간 [예측 × q_lo, 예측 × q_hi]       (매출·근무시간·발주 1건)
       scaled = (실제 − 예측) / 규모(최근 평균) → 구간 [예측 + q_lo·규모, 예측 + q_hi·규모] (주간 필요량: 0 이 많아 비율을 못 씀)
  2. 목표 포함률 1−α 에 대해 아래·위 꼬리를 α/2 씩 자른 분위수를 유한 표본 보정과 함께 구한다
       q_hi = 점수를 작은 순으로 놓았을 때 ⌈(n+1)(1−α/2)⌉ 번째,  q_lo = ⌊(n+1)·α/2⌋ 번째.
     보정 자료와 새 예측이 같은 분포(교환 가능)면 새 실제값이 구간에 들어올 확률이 1−α 이상이다.
  3. 보정 자료는 '그 예측을 하는 시점에 이미 지난' 예측 오차만 쓴다(rolling). 그래서 검증 숫자는
     미래 자료를 보지 않고 낸 구간이 실제로 몇 % 맞았는지다.

모델의 점 예측 오차(WAPE)는 자료 한계로 더 줄이기 어렵다. 대신 구간이 약속한 포함률을 지키는지(보정이 맞는지)와
구간 폭이 얼마나 좁은지를 함께 본다. 검증 숫자: python conformal.py (실행 결과는 data/model/예측구간.json).
"""
from __future__ import annotations

import math
from typing import Iterable

import numpy as np
import pandas as pd

COVERAGE = 0.8                     # 기본 목표 포함률 80% (아래·위 10% 씩)
MIN_CAL = 30                       # 보정 점수가 이보다 적으면 구간을 내지 않는다


def bounds(scores: Iterable[float], coverage: float = COVERAGE) -> tuple[float, float] | None:
    """보정 점수 → (q_lo, q_hi). 유한 표본 보정 분위수. 점수가 모자라면 None."""
    s = np.sort(np.asarray([x for x in scores if np.isfinite(x)], float))
    n = len(s)
    if n < MIN_CAL:
        return None
    a = round((1 - coverage) / 2, 9)              # 0.2/2 가 0.0999… 로 되어 순위가 하나 밀리지 않게
    k_hi = math.ceil((n + 1) * (1 - a))           # 1-based
    k_lo = math.floor((n + 1) * a)
    hi = s[min(k_hi, n) - 1] if k_hi <= n else np.inf
    lo = s[k_lo - 1] if k_lo >= 1 else -np.inf
    return float(lo), float(hi)


def ratio_interval(pred: float, q: tuple[float, float]) -> tuple[float, float]:
    return pred * max(q[0], 0.0), pred * q[1]


def scaled_interval(pred: float, scale: float, q: tuple[float, float]) -> tuple[float, float]:
    return max(0.0, pred + q[0] * scale), max(0.0, pred + q[1] * scale)


def scores(df: pd.DataFrame, kind: str, actual: str = "actual", pred: str = "pred", scale: str = "scale") -> pd.Series:
    if kind == "ratio":
        ok = df[pred] > 0
        return (df[actual] / df[pred]).where(ok)
    return ((df[actual] - df[pred]) / df[scale]).where(df[scale] > 0)


def rolling(df: pd.DataFrame, kind: str, period: str = "month", window: int = 12, group: str | None = "group",
            coverage: float = COVERAGE, time: str = "date", **cols) -> pd.DataFrame:
    """기간(달·주)마다, 그 기간 시작 전 window 개 기간의 예측 오차만으로 구간을 만들어 붙인다.
    df: 예측 하나당 한 줄 (time, actual, pred[, scale][, group]). 반환: lo·hi·inside 열을 더한 df (구간을 못 낸 줄 제외)."""
    actual, pred, scale = cols.get("actual", "actual"), cols.get("pred", "pred"), cols.get("scale", "scale")
    d = df.copy()
    t = pd.to_datetime(d[time])
    d["_p"] = t.dt.to_period("M" if period == "month" else "W-SUN")
    d["_s"] = scores(d, kind, actual, pred, scale)
    out = []
    periods = sorted(d["_p"].unique())
    for i, p in enumerate(periods):
        if i < window:
            continue
        past = d[d["_p"].isin(periods[i - window:i])]
        cur = d[d["_p"] == p]
        keys = [None] if group is None else cur[group].unique()
        for g in keys:
            c = cur if g is None else cur[cur[group] == g]
            q = bounds((past if g is None else past[past[group] == g])["_s"], coverage)
            if q is None:
                continue
            if kind == "ratio":
                lo, hi = c[pred] * max(q[0], 0.0), c[pred] * q[1]
            else:
                lo = (c[pred] + q[0] * c[scale]).clip(lower=0); hi = (c[pred] + q[1] * c[scale]).clip(lower=0)
            out.append(c.assign(lo=lo, hi=hi))
    if not out:
        return d.iloc[0:0].assign(lo=[], hi=[], inside=[])
    r = pd.concat(out).drop(columns=["_p", "_s"])
    r["inside"] = (r[actual] >= r["lo"] - 1e-9) & (r[actual] <= r["hi"] + 1e-9)
    return r


def summary(r: pd.DataFrame, actual: str = "actual", pred: str = "pred") -> dict:
    """포함률(%)·구간 폭(실제 합 대비 %, 예측 대비 중앙 배율)."""
    if r.empty:
        return {}
    width = (r["hi"] - r["lo"])
    return dict(n=int(len(r)), 포함률=round(float(r["inside"].mean() * 100), 1),
                폭_실제대비=round(float(width.sum() / r[actual].sum() * 100), 1),
                아래로_벗어남=round(float((r[actual] < r["lo"]).mean() * 100), 1),
                위로_벗어남=round(float((r[actual] > r["hi"]).mean() * 100), 1))


# ── 검증·현재 구간 계산 (python conformal.py [--orders]) ──────────────────────
from datetime import date            # noqa: E402
import json                          # noqa: E402
from pathlib import Path             # noqa: E402

PATH = Path(__file__).resolve().parent / "data" / "model" / "예측구간.json"
WINDOW_MONTHS = 12                    # 매출·근무시간: 직전 12개월 오차로 그달 구간
WINDOW_WEEKS = 8                      # 주간 필요량: 직전 8주 오차로 그 주 구간
ORDER_WINDOW = 3                      # 발주 1건: 직전 3개월 오차로 그달 구간
ORDER_TEST = "2026-04-01"             # 발주 수량 모델의 학습이 2025-12 까지라 보정 자료도 2026 만 쓴다


def load() -> dict | None:
    return json.loads(PATH.read_text(encoding="utf-8")) if PATH.exists() else None


def current(df: pd.DataFrame, kind: str, last: int, period: str = "month", group: str = "group", coverage: float = COVERAGE, **cols) -> dict:
    """가장 최근 last 개 기간의 오차로 지금 쓸 구간 배율 {묶음: (q_lo, q_hi)}."""
    d = df.copy()
    d["_p"] = pd.to_datetime(d[cols.get("time", "date")]).dt.to_period("M" if period == "month" else "W-SUN")
    keep = sorted(d["_p"].unique())[-last:]
    d = d[d["_p"].isin(keep)]
    s = scores(d, kind, cols.get("actual", "actual"), cols.get("pred", "pred"), cols.get("scale", "scale"))
    out = {}
    for g, x in s.groupby(d[group]):
        q = bounds(x, coverage)
        if q is not None:
            out[str(g)] = [round(q[0], 3), round(q[1], 3)]
    return out


def _report(name: str, r: pd.DataFrame, by: str | None = "group", **cols) -> dict:
    out = summary(r, cols.get("actual", "actual"))
    if by:
        out["묶음별"] = {str(g): round(float(x["inside"].mean() * 100), 1) for g, x in r.groupby(by)}
    out["기간"] = f"{pd.to_datetime(r[cols.get('time', 'date')]).min():%Y-%m-%d}~{pd.to_datetime(r[cols.get('time', 'date')]).max():%Y-%m-%d}"
    print(f"■ {name}: {out['기간']} {out['n']:,}건 — 실제가 80% 구간 안 {out['포함률']}% (아래 {out['아래로_벗어남']}% · 위 {out['위로_벗어남']}%), "
          f"구간 폭 = 실제의 {out['폭_실제대비']}%" + (f"  묶음별 {out['묶음별']}" if by else ""))
    return out


def sales_hours() -> dict:
    import sales_forecast as SF
    import staffing_agent as sa
    h = SF.load_history()
    start = date(2024, 10, 1)
    res = {}
    bt = SF.backtest(h, start, max(h.index), horizon=sa.HORIZON, season_weight=0.5)
    r = rolling(bt, "ratio", window=WINDOW_MONTHS)
    res["매출"] = _report("매출 (2주 전 예측)", r) | {"현재": current(bt, "ratio", WINDOW_MONTHS)}
    sb = sa.backtest(start, max(sa.daily_hours().index))
    r = rolling(sb, "ratio", window=WINDOW_MONTHS)
    res["근무시간"] = _report("하루 홀 근무시간", r) | {"현재": current(sb, "ratio", WINDOW_MONTHS)}
    # 인원: 근무시간 구간 ÷ 그달 1인 평균 근무시간 → 반올림
    hb = sa.headcount_backtest(r.assign(pred=r["pred"]))
    pp = {}
    lo_n, hi_n = [], []
    for _, x in r.iterrows():
        first = date(x["date"].year, x["date"].month, 1)
        p = pp.setdefault(first, sa.per_person(sa.daily_hours(), first))[x["group"]]
        lo_n.append(round(x["lo"] / p)); hi_n.append(round(x["hi"] / p))
    rn = hb.assign(lo=lo_n, hi=hi_n)
    rn["inside"] = (rn["actual"] >= rn["lo"]) & (rn["actual"] <= rn["hi"])
    res["인원"] = _report("하루 홀 근무 인원", rn)
    # 지금 화면이 쓰는 고정 배율(staffing_agent.BANDS)도 같은 날들로 확인
    lo = r["group"].map(lambda g: sa.BANDS[g][0]); hi = r["group"].map(lambda g: sa.BANDS[g][1])
    res["근무시간"]["고정배율_포함률"] = round(float(((r["actual"] >= r["pred"] * lo) & (r["actual"] <= r["pred"] * hi)).mean() * 100), 1)
    print(f"  (참고) 지금 판단에 쓰는 고정 배율 {sa.BANDS} 은 같은 날들에서 {res['근무시간']['고정배율_포함률']}% 포함")
    return res


def weekly_need() -> dict:
    import sales_forecast as SF
    import weekly_plan as WP
    cfg = WP.load_plan()
    table, _ = WP.daily_series()
    wk = WP.weekly(table)
    hist = SF.load_history()
    start = pd.Timestamp(cfg["학습끝"]) + pd.Timedelta(days=1)
    start += pd.Timedelta(days=(7 - start.weekday()) % 7)
    rows = []
    for ws in wk.index[wk.index >= start]:
        p = WP.plan(ws.date(), cfg, wk[wk.index < ws], WP.sales_signal(ws.date(), hist))
        for x in p.to_dict("records"):
            rows.append(dict(date=ws, 코드=x["코드"], group=x["군"], pred=x["예상발주"], actual=float(wk.at[ws, x["코드"]])))
    d = pd.DataFrame(rows).sort_values(["코드", "date"])
    # 규모 = 그 품목의 직전 8주 예측 오차 평균 (품목마다 흔들림이 달라 같은 배율을 쓰지 않는다)
    d["scale"] = (d["actual"] - d["pred"]).abs()
    d["scale"] = d.groupby("코드")["scale"].transform(lambda s: s.shift(1).rolling(WINDOW_WEEKS, min_periods=4).mean())
    d = d.dropna(subset=["scale"])
    r = rolling(d, "scaled", period="week", window=WINDOW_WEEKS)
    return {"주간필요량": _report("주간 필요량 (품목-주)", r) | {"현재": current(d, "scaled", WINDOW_WEEKS, period="week")}}


def orders(R: pd.DataFrame | None = None) -> dict:
    """R = reorder_engine.replay 결과(2026-01 부터). 없으면 새로 돈다(약 15분)."""
    import reorder_engine as RE
    if R is None:
        e = RE.Engine()
        R = RE.replay(e, date(2026, 1, 1), e.data_end)
    h = R[R["상태"].isin(["발주", "보류"]) & R["실제발주"]].dropna(subset=["실제수량"])
    d = pd.DataFrame(dict(date=pd.to_datetime(h["날짜"]), group=h["거래처"].where(h["거래처"] == "CK", "외부 업체"),
                          pred=h["권장수량"].astype(float), actual=h["실제수량"].astype(float)))
    d = d[d["date"] >= "2026-01-01"]
    r = rolling(d, "ratio", window=ORDER_WINDOW)
    r = r[r["date"] >= ORDER_TEST]
    return {"발주1건": _report("발주 1건 수량", r) | {"현재": current(d, "ratio", ORDER_WINDOW)}}


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--orders", action="store_true", help="발주 1건 수량도 다시 잰다 (엔진 재생 약 15분)")
    ap.add_argument("--replay", help="미리 저장한 replay 결과(pickle)")
    a = ap.parse_args()
    old = load() or {}
    res = {"목표포함률": COVERAGE * 100, "만든날": str(date.today())} | sales_hours() | weekly_need()
    if a.orders or a.replay:
        res |= orders(pd.read_pickle(a.replay) if a.replay else None)
    elif "발주1건" in old:
        res["발주1건"] = old["발주1건"]
    PATH.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"저장: {PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
