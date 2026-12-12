"""발주 수량 모델 선택·학습·검증. statsmodels 등이 필요하다 (requirements-fit.txt) — 앱 실행에는 필요 없다.

    cd fb_agent
    python qty_fit.py --fit-weekly            # data/model/주간계획.json  (주간 필요량, weekly_plan.py 가 사용)
    python qty_fit.py --fit-orders            # data/model/수량모델.json  (발주 1건 수량, reorder_engine 이 사용)
    python qty_fit.py --eval-weekly           # 학습 끝 다음 주부터 자료 끝까지 주별 검증
    FB_MASTER=real python qty_fit.py --eval-orders   # 엔진 재생으로 발주 1건 수량 검증 (약 15분)

학습은 TRAIN_END(2025-12-31)까지의 자료만 쓴다. 2026 자료는 검증에만 쓴다.

주간 필요량 (--fit-weekly)
  대상: 학습 끝까지 발주한 날 100일 이상, 첫 발주가 학습 끝 78주 이전, 학습 끝 60일 안에 발주가 있는 품목 + CK 반제품(소·샤오마이·쩡짜오).
  모델: 진단(ts_diagnose)으로 정한다 — 주별 수요 유형이 간헐·덩어리면 TSB, 연간 패턴이 있으면 AR(1)+1년 주기 곡선,
        추세(증가·감소) 또는 비정상이면 감쇠 추세 Holt, 그 밖은 ARMA(1,1)+상수. 품목마다 검증 성적으로 고르지 않는다
        (검증 구간이 짧아 고른 결과가 우연에 흔들렸다: 품목별 선택 34.0% vs 고정 규칙 26.2%).
  매출 반응: 품목군마다 log((주 발주+0.5)/(직전 4주 평균+0.5)) = b0·(이번 주 매출 변화) + b1·(다음 주 매출 변화) 를 최소제곱으로.
발주 1건 수량 (--fit-orders)
  품목마다 진단에 맞는 후보(SES·Croston, 요일 계절이 있으면 HW7, 추세·비정상이면 Holt, 둘 다면 HW7_trend)를
  2025-06 까지로 학습해 2025 하반기 실제 발주일에 맞혀 보고, '같은 요일 최근 5회 중앙값'보다 나은 후보가 있으면 그 모델을 쓴다.
  고른 모델은 학습 끝까지로 다시 학습한다.
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from datetime import date, timedelta
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
from statsmodels.tsa.holtwinters import ExponentialSmoothing          # noqa: E402
from statsmodels.tsa.statespace.sarimax import SARIMAX                 # noqa: E402

import ts_diagnose as TD                                               # noqa: E402
import ts_models as TM                                                 # noqa: E402
import weekly_plan as WP                                               # noqa: E402

ROOT = Path(__file__).resolve().parent
ORDER_PATH = ROOT / "data" / "model" / "수량모델.json"
TRAIN_END = pd.Timestamp("2025-12-31")
VAL_START = pd.Timestamp("2025-07-01")
MIN_WEEKS = 78


# ── statsmodels 로 모수 학습 → ts_models 의 모수 형식 ──────────────────────
def _es(y, trend=None, seasonal=None):
    m = ExponentialSmoothing(np.asarray(y, float), trend=trend, damped_trend=bool(trend), seasonal=seasonal,
                             seasonal_periods=7 if seasonal else None, initialization_method="estimated").fit()
    return m.params


def fit_params(name: str, y, t_years=None) -> dict:
    y = np.asarray(y, float)
    if name == "SES":
        p = _es(y); return dict(alpha=float(p["smoothing_level"]), l0=float(p["initial_level"]))
    if name == "Holt":
        p = _es(y, "add")
        return dict(alpha=float(p["smoothing_level"]), beta=float(p["smoothing_trend"]), phi=float(p["damping_trend"]),
                    l0=float(p["initial_level"]), b0=float(p["initial_trend"]))
    if name in ("HW7", "HW7_trend"):
        p = _es(y, "add" if name == "HW7_trend" else None, "add")
        out = dict(alpha=float(p["smoothing_level"]), gamma=float(p["smoothing_seasonal"]), l0=float(p["initial_level"]),
                   s0=[float(v) for v in p["initial_seasons"]])
        if name == "HW7_trend":
            out |= dict(beta=float(p["smoothing_trend"]), phi=float(p["damping_trend"]), b0=float(p["initial_trend"]))
        return out
    if name == "ARMA11":
        r = SARIMAX(y, order=(1, 0, 1), trend="c").fit(disp=False).params
        return dict(c=float(r[0]), phi=float(r[1]), theta=float(r[2]))
    if name == "AR1_year":
        X = np.c_[np.ones(len(y)), TM.fourier(t_years[:len(y)])]
        coef = np.linalg.lstsq(X, y, rcond=None)[0]
        u = y - X @ coef
        phi = float(np.clip(np.corrcoef(u[:-1], u[1:])[0, 1], -0.95, 0.95))
        return dict(c=float(coef[0]), beta=[float(v) for v in coef[1:]], phi=phi)
    if name == "Croston":
        grid = [0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5]
        def loss(a):
            f = TM.croston(y, a)[:-1]; m = (y > 0) & ~np.isnan(f); return np.abs(y[m] - f[m]).sum()
        return dict(alpha=min(grid, key=loss))
    if name == "TSB":
        grid = list(product([0.05, 0.1, 0.2, 0.3, 0.5], [0.05, 0.1, 0.2, 0.3, 0.5]))
        a, b = min(grid, key=lambda ab: np.nansum(np.abs(y - TM.tsb(y, *ab)[:-1])))
        return dict(alpha=a, beta=b)
    raise ValueError(name)


def weekly_model(diag: dict) -> tuple[str, str]:
    """(모델 이름, 이유)."""
    if diag["수요유형_주"] in ("간헐", "덩어리"):
        return "TSB", f"주별 수요가 {diag['수요유형_주']} → 발주 확률×1회 크기(TSB)"
    if diag["연간패턴"] == "있음":
        return "AR1_year", "달마다 다른 연간 패턴 → AR(1)+1년 주기 곡선"
    if diag["추세"] in ("증가", "감소") or diag["정상성"] == "비정상":
        why = f"추세 {diag['추세']}" if diag["추세"] in ("증가", "감소") else "비정상(수준이 움직임)"
        return "Holt", f"{why} → 감쇠 추세 지수평활(Holt)"
    return "ARMA11", "추세·연간 패턴 없음, 평균 근처에서 움직임 → ARMA(1,1)"


# ── 주간 필요량 ───────────────────────────────────────────────────────────
def select_weekly_items(table: pd.DataFrame, group: dict, end: pd.Timestamp) -> list[str]:
    t = table[table.index <= end]
    out = []
    for c in t.columns:
        s = t[c]; on = s.index[s > 0]
        if len(on) == 0 or on[0] > end - pd.Timedelta(weeks=MIN_WEEKS) or on[-1] < end - pd.Timedelta(days=60):
            continue
        if group.get(c) == "CK" or (s > 0).sum() >= 100:
            out.append(c)
    return out


def item_names() -> dict:
    d = WP.DATA
    p = pd.concat([pd.read_csv(f, dtype={"품목코드_RMS": str}) for f in sorted(d.glob("20*/구매청구_정제.csv"))])
    p["code"] = p["품목코드_RMS"].replace(WP.MERGE)
    names = p.sort_values("청구일자").groupby("code").agg(품목=("품명", "last"), 단위=("발주단위", "last")).to_dict("index")
    for f in sorted(d.glob("수불부/*/*/입고내역_정제.csv")):
        t = pd.read_csv(f, low_memory=False, dtype={"품목코드_RMS": str}, usecols=["품목코드_RMS", "품명", "거래처명"])
        for code, nm in t[t["거래처명"] == "CK"][["품목코드_RMS", "품명"]].values:
            names[code] = dict(품목=str(nm).split("_")[0].strip(), 단위="팩")
    return names


def weekly_sales_actual() -> pd.Series:
    import sales_forecast as SF
    h = SF.load_history()
    s = pd.Series(h.values, index=pd.to_datetime(list(h.index)))
    return s.groupby(s.index - pd.to_timedelta(s.index.weekday, unit="D")).sum()


def fit_weekly(end: pd.Timestamp = TRAIN_END) -> dict:
    table, group = WP.daily_series()
    wk = WP.weekly(table)
    names = item_names()
    items = []
    for code in select_weekly_items(table, group, end):
        d = table[code]; first = d.index[d > 0][0]
        d = d[(d.index >= first) & (d.index <= end)]
        diag = TD.diagnose(d)
        model, why = weekly_model(diag)
        start = first - pd.Timedelta(days=first.weekday())
        y = wk[code][(wk.index >= start) & (wk.index + pd.Timedelta(days=6) <= end)]
        idx = list(y.index) + [y.index[-1] + pd.Timedelta(weeks=1)]
        try:
            params = fit_params(model, y.values, WP.years(idx))
        except Exception as ex:                                        # 학습 실패 → SES
            model, why, params = "SES", f"{why} (학습 실패: {type(ex).__name__} → SES)", fit_params("SES", y.values)
        nm = names.get(code, {"품목": code, "단위": ""})
        items.append(dict(코드=code, 품목=nm["품목"], 단위=nm["단위"], 군=group.get(code, "기타"), 시작=str(start.date()),
                          진단=diag, 모델=model, 이유=why, 모수=params))
    # 매출 반응 (품목군별)
    S = weekly_sales_actual()
    S4 = S.shift(1).rolling(4).mean(); chg = S / S4 - 1
    coef = {}
    for g in sorted({it["군"] for it in items}):
        X, Y = [], []
        for it in [i for i in items if i["군"] == g]:
            y = wk[it["코드"]][wk.index >= pd.Timestamp(it["시작"])]
            m4 = y.shift(1).rolling(4).mean()
            for ws in y.index:
                nxt = ws + pd.Timedelta(weeks=1)
                if ws + pd.Timedelta(days=6) > end or not m4.get(ws, 0) > 0 or ws not in chg.index or nxt not in chg.index:
                    continue
                if np.isnan(chg[ws]) or np.isnan(chg[nxt]):
                    continue
                X.append([chg[ws], chg[nxt]]); Y.append(np.log((y[ws] + 0.5) / (m4[ws] + 0.5)))
        if len(Y) >= 100:
            A = np.c_[np.ones(len(Y)), np.array(X)]
            coef[g] = [float(v) for v in np.linalg.lstsq(A, np.array(Y), rcond=None)[0][1:]]
    return {"학습끝": str(end.date()), "범위": list(WP.CLIP), "매출반응": coef, "품목": items}


def weekly_rule(table: pd.DataFrame, code: str, ws: pd.Timestamp) -> float:
    """비교 기준: 그 주 각 요일 = 같은 요일 최근 3주 일별 발주량 중앙값의 합."""
    s = table[code]
    return float(sum(np.median([s.get(ws + pd.Timedelta(days=k) - pd.Timedelta(weeks=j), 0.0) for j in (1, 2, 3)]) for k in range(7)))


def eval_weekly(cfg: dict) -> pd.DataFrame:
    import sales_forecast as SF
    table, _ = WP.daily_series()
    wk = WP.weekly(table)
    hist = SF.load_history()
    start = pd.Timestamp(cfg["학습끝"]) + pd.Timedelta(days=1)
    start += pd.Timedelta(days=(7 - start.weekday()) % 7)
    rows = []
    for ws in wk.index[wk.index >= start]:
        sig = WP.sales_signal(ws.date(), hist)
        p = WP.plan(ws.date(), cfg, wk[wk.index < ws], sig)
        for r in p.to_dict("records"):
            rows.append(r | dict(주=ws, 실제=float(wk.at[ws, r["코드"]]), 기준=weekly_rule(table, r["코드"], ws)))
    return pd.DataFrame(rows)


# ── 발주 1건 수량 ─────────────────────────────────────────────────────────
def order_candidates(diag: dict) -> list[str]:
    c = ["SES", "Croston"]
    seas = diag["주간계절성"] >= 0.1
    if seas:
        c += ["HW7"]
    if diag["추세"] in ("증가", "감소") or diag["정상성"] == "비정상":
        c += ["Holt"] + (["HW7_trend"] if seas else [])
    return c


def key_str(key: tuple) -> str:
    return "|".join(str(k) for k in key)


def fit_orders(end: pd.Timestamp = TRAIN_END, val_start: pd.Timestamp = VAL_START) -> dict:
    import reorder_engine as RE
    b = RE.load_book()
    out = {}
    for key, g in b.by_item.items():
        d = g.assign(d=pd.to_datetime(g["청구일자"])).groupby("d")["수량"].sum()
        first = d.index.min()
        if (val_start - first).days < 180:
            continue
        s = d.reindex(pd.date_range(first, end), fill_value=0.0)
        val_days = [x for x in d.index if val_start <= x <= end]
        if len(val_days) < 10:
            continue
        n_tr = int((s.index < val_start).sum())
        try:
            diag = TD.diagnose(s)
        except Exception:
            continue
        act = np.array([d[x] for x in val_days])
        base = np.array([RE.usual_qty(g[g["청구일자"] < x.date()], x.date()) for x in val_days])
        w_base = np.abs(act - base).sum() / act.sum()
        best, w_best = None, w_base
        for name in order_candidates(diag):
            try:
                path = TM.run(name, fit_params(name, s.values[:n_tr]), s.values)
            except Exception:
                continue
            pos = [(x - first).days for x in val_days]
            pr = np.maximum(0, np.nan_to_num(path[pos]))
            w = np.abs(act - pr).sum() / act.sum()
            if w < w_best:
                best, w_best = name, w
        if best is None:
            continue
        try:
            params = fit_params(best, s.values)
        except Exception:
            continue
        out[key_str(key)] = dict(모델=best, 모수=params, 시작=str(first.date()), 진단=diag,
                                 검증=dict(모델=round(float(w_best), 4), 같은요일=round(float(w_base), 4), 건수=len(val_days)))
    return {"학습끝": str(end.date()), "검증시작": str(val_start.date()), "품목": out}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fit-weekly", action="store_true")
    ap.add_argument("--fit-orders", action="store_true")
    ap.add_argument("--eval-weekly", action="store_true")
    ap.add_argument("--eval-orders", action="store_true")
    a = ap.parse_args()
    if a.fit_weekly:
        cfg = fit_weekly()
        WP.PLAN_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"주간계획: 품목 {len(cfg['품목'])}개, 모델 {pd.Series([i['모델'] for i in cfg['품목']]).value_counts().to_dict()}, 매출반응 {cfg['매출반응']}")
    if a.fit_orders:
        cfg = fit_orders()
        ORDER_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"수량모델: 시계열을 쓰는 품목 {len(cfg['품목'])}개, {pd.Series([v['모델'] for v in cfg['품목'].values()]).value_counts().to_dict()}")
    if a.eval_weekly:
        R = eval_weekly(WP.load_plan())
        w = lambda x, c: float(np.abs(x["실제"] - x[c]).sum() / x["실제"].sum())
        print(f"주별 검증 {R['주'].min():%Y-%m-%d}~{R['주'].max():%Y-%m-%d}, 품목 {R['코드'].nunique()}개, 품목-주 {len(R)}")
        print(f"  같은 요일 최근 3주 {w(R, '기준'):.1%} | 모델만 {w(R, '모델예측'):.1%} | 모델×매출 {w(R.assign(x=R['모델예측'] * R['매출보정']), 'x'):.1%} | 최종(범위 막기) {w(R, '예상발주'):.1%}")
        for g, x in R.groupby("군"):
            print(f"  {g:4s} {x['코드'].nunique():2d}개  기준 {w(x, '기준'):.1%} → 최종 {w(x, '예상발주'):.1%}")
    if a.eval_orders:
        import reorder_engine as RE
        e = RE.Engine()
        R = RE.replay(e, date(2026, 1, 1), e.data_end)
        reg = R[R["상태"].isin(["발주", "보류"])]
        h = reg[reg["실제발주"]].dropna(subset=["실제수량"]).copy()
        h["날짜"] = pd.to_datetime(h["날짜"])
        w = lambda x, c: float((x["실제수량"] - x[c]).abs().sum() / x["실제수량"].sum())
        for lab, x in [("2026-01~09", h[h["날짜"] <= "2026-09-30"]), ("2026-10~", h[h["날짜"] >= "2026-10-01"])]:
            print(f"{lab}: 실제 발주 {len(x):,}건 | 권장수량 {w(x, '권장수량'):.1%} | 같은 요일 3회(이전) {w(x, '이전기준수량'):.1%} | 직전 4회 {w(x, '직전4회수량'):.1%}"
                  f" | 시계열 쓴 건 {int((x['수량모델'] != '같은 요일').sum())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
