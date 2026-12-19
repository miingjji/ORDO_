"""주간 필요량 예측: 품목별로 다음 주(월~일) 발주 합계를 예측한다.

방식 (모수는 qty_fit.py --fit-weekly 가 만든 data/model/주간계획.json)
  1. 품목마다 진단(추세·계절성·정상성·간헐성)으로 정한 시계열 모델의 한 걸음 앞 예측
       간헐·덩어리 수요 → TSB / 연간 패턴 → AR(1)+1년 주기 곡선 / 추세 또는 비정상 → 감쇠 추세 Holt / 그 밖 → ARMA(1,1)
  2. 매출 예측 반응: 품목군마다 '이번 주·다음 주 매출이 평소(직전 4주)보다 x% 많을 때 발주가 몇 % 움직이나'를 학습해 곱한다.
       농산물·공산품·수산물은 다음 주 매출에(미리 발주), CK 는 이번 주 매출에 반응한다. 곱하는 폭은 ±40%(exp ±0.5)로 자른다.
  3. 범위 막기: 최근 8주 평균의 0.5~2배를 넘지 않게 한다 (추세를 과하게 이어 가는 사고 방지).
검증(2026-01-05~11-23 주, 학습 ~2025-12, 품목 47개 2,209 품목-주, qty_fit.py --eval-weekly): 주별 오차 WAPE
'같은 요일 최근 3주' 28.8% → 모델만 25.1% → 매출 반응 24.7% → 범위 막기 24.6%. 상세는 experiments/README.md.

발주 기록이 있는 품목은 구매청구의 청구일 기준, CK 반제품(소·샤오마이·쩡짜오)은 구매청구에 없어 수불부 입고내역의 입고일 기준이다
(CK 는 매장이 올린 마감 재고로 CK 가 수량을 정해 보내므로 입고량을 발주량으로 본다).
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

import ts_models as TM

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "cleaned"
PLAN_PATH = ROOT / "data" / "model" / "주간계획.json"
EPOCH = pd.Timestamp("2024-01-01")              # 1년 주기 곡선의 시각 기준
MERGE = {"0104010021": "0104010026", "0101010021": "0101010118", "0104010011": "0104010004"}   # 같은 품목인데 코드가 바뀐 것 {옛: 지금}
CK_PATTERN = r"\(소\)|샤오마이|쩡짜오"
CLIP = (0.5, 2.0)
ADJ_CAP = 0.5


def years(idx) -> np.ndarray:
    return ((pd.DatetimeIndex(idx) - EPOCH).days / 365.25).to_numpy()


@lru_cache(maxsize=2)
def daily_series(data_dir: str = str(DATA)) -> tuple[pd.DataFrame, dict]:
    """(일별 발주량 표 [날짜 × 코드], {코드: 품목군}). 날짜는 자료 첫날~마지막 날 달력일, 없는 날 0."""
    d = Path(data_dir)
    p = pd.concat([pd.read_csv(f, dtype={"품목코드_RMS": str}) for f in sorted(d.glob("20*/구매청구_정제.csv"))], ignore_index=True)
    p["code"] = p["품목코드_RMS"].replace(MERGE)
    p["d"] = pd.to_datetime(p["청구일자"])
    reg = p.groupby(["d", "code"])["발주수량"].sum().unstack()
    r = pd.concat([pd.read_csv(f, dtype={"품목코드_RMS": str}) for f in sorted(d.glob("20*/입고_정제.csv"))], ignore_index=True)
    r["code"] = r["품목코드_RMS"].replace(MERGE)
    group = r.sort_values("입고일자", kind="stable").groupby("code")["중분류명"].last().to_dict()
    parts = []
    for f in sorted(d.glob("수불부/*/*/입고내역_정제.csv")):
        t = pd.read_csv(f, low_memory=False, dtype={"품목코드_RMS": str})
        t = t[(t["거래처명"] == "CK") & t["품명"].str.contains(CK_PATTERN)]
        if t.empty:
            continue
        m = f.parent.name
        long = t.melt(id_vars=["품목코드_RMS"], value_vars=[c for c in t.columns if c.endswith("일_수량") and c[:-4].isdigit()], var_name="일", value_name="q")
        long = long[long["q"].fillna(0) != 0]
        long["d"] = pd.to_datetime(m + "-" + long["일"].str[:-4].str.zfill(2))
        parts.append(long)
    ck = pd.concat(parts).groupby(["d", "품목코드_RMS"])["q"].sum().unstack() if parts else pd.DataFrame()
    for c in ck.columns:
        group[c] = "CK"
    end = max(reg.index.max(), ck.index.max() if len(ck) else reg.index.max())
    days = pd.date_range(min(reg.index.min(), ck.index.min() if len(ck) else reg.index.min()), end)
    table = pd.concat([reg, ck.drop(columns=[c for c in ck.columns if c in reg.columns])], axis=1).reindex(days).fillna(0.0)
    return table, group


def weekly(table: pd.DataFrame) -> pd.DataFrame:
    """월요일 시작 주별 합계, 7일이 다 있는 주만."""
    key = table.index - pd.to_timedelta(table.index.weekday, unit="D")
    g = table.groupby(key)
    return g.sum()[g.size() == 7]


def load_plan(path: Path = PLAN_PATH) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def week_sales(history: pd.Series, ws: date, before: date) -> float:
    """ws 주(월~일) 매출 예측 합계. before 전날까지의 자료만 쓴다. 휴점일은 0."""
    import sales_forecast as SF
    h = history[history.index < before]
    tot = 0.0
    for k in range(7):
        d = ws + timedelta(days=k)
        if SF.sc.is_closed(d):
            continue
        f = SF.forecast(h, d, horizon=(d - before).days + 1)
        tot += f or 0.0
    return tot


def sales_signal(ws: date, history: pd.Series | None = None) -> tuple[float, float]:
    """(이번 주, 다음 주) 매출 예측이 직전 4주 평균 주 매출보다 몇 % 많은가. ws 전날까지의 자료만 쓴다."""
    import sales_forecast as SF
    h = SF.load_history() if history is None else history
    h = h[h.index < ws]
    last = h.index.max()
    past = []
    for j in range(1, 5):
        a, b = ws - timedelta(weeks=j), ws - timedelta(weeks=j - 1)
        tot = float(h[(h.index >= a) & (h.index < b)].sum())
        for k in range((b - a).days):                     # 실제 매출 자료가 끝난 뒤의 날은 예측으로 채운다 (0 으로 두면 기준이 낮아져 신호가 부풀려진다)
            d = a + timedelta(days=k)
            if d > last and not SF.sc.is_closed(d):
                tot += SF.forecast(h, d, horizon=(d - last).days) or 0.0
        past.append(tot)
    base = float(np.mean(past))
    if base <= 0:
        return 0.0, 0.0
    return week_sales(h, ws, ws) / base - 1, week_sales(h, ws + timedelta(weeks=1), ws) / base - 1


def forecast_item(it: dict, y: pd.Series) -> float:
    """y = 예측하는 주 이전까지의 주별 발주량(품목 시작 주부터). 모델의 다음 주 예측(보정 전)."""
    if len(y) == 0:
        return float("nan")
    idx = list(y.index) + [y.index[-1] + pd.Timedelta(weeks=1)]
    path = TM.run(it["모델"], it["모수"], y.to_numpy(float), t_years=years(idx))
    return float(path[-1])


def plan(ws: date, cfg: dict | None = None, wk: pd.DataFrame | None = None, signal: tuple | None = None) -> pd.DataFrame:
    """ws(월요일) 주의 품목별 예상 발주 합계. ws 이전 주까지의 실제와 ws 전날까지의 매출 자료만 쓴다."""
    cfg = cfg or load_plan()
    if cfg is None:
        return pd.DataFrame()
    if wk is None:
        wk = weekly(daily_series()[0])
    ws_t = pd.Timestamp(ws)
    f0, f1 = signal if signal is not None else sales_signal(ws)
    rows = []
    for it in cfg["품목"]:
        code = it["코드"]
        if code not in wk.columns:
            continue
        y = wk[code][(wk.index >= pd.Timestamp(it["시작"])) & (wk.index < ws_t)]
        if len(y) < 8:
            continue
        raw = max(0.0, forecast_item(it, y))
        b0, b1 = cfg["매출반응"].get(it["군"], [0.0, 0.0])
        adj = float(np.exp(np.clip(b0 * f0 + b1 * f1, -ADJ_CAP, ADJ_CAP)))
        m8 = float(y.tail(8).mean())
        lo, hi = CLIP[0] * m8, CLIP[1] * m8
        final = float(np.clip(raw * adj, lo, hi)) if m8 > 0 else raw * adj
        rows.append(dict(코드=code, 품목=it["품목"], 군=it["군"], 단위=it["단위"], 모델=it["모델"], 이유=it["이유"],
                         모델예측=raw, 매출보정=adj, 최근8주평균=m8, 예상발주=final, 범위적용=bool(m8 > 0 and not lo <= raw * adj <= hi)))
    return pd.DataFrame(rows)


@lru_cache(maxsize=4)
def plan_ahead(target_ws: date, weeks: int = 2) -> dict:
    """target_ws(월요일)부터 weeks 주의 품목별 예상 발주. 실제 발주 자료가 끝난 뒤의 주는 앞 주 예측을 실제 자리에 넣어 한 주씩 굴린다
    (자료가 들어오면 그만큼 실제로 바뀐다). {월요일: plan 표}."""
    cfg = load_plan()
    if cfg is None:
        return {}
    wk = weekly(daily_series()[0]).copy()
    ws = (wk.index.max() + pd.Timedelta(weeks=1)).date()
    out = {}
    last = target_ws + timedelta(weeks=weeks - 1)
    while ws <= last:
        p = plan(ws, cfg, wk)
        if ws >= target_ws:
            out[ws] = p
        if len(p):
            wk.loc[pd.Timestamp(ws)] = p.set_index("코드")["예상발주"].reindex(wk.columns).fillna(0.0)
        ws += timedelta(weeks=1)
    return out
