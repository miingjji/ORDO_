"""품목별 발주량 시계열 진단 (추세·계절성·정상성·간헐성). 모델 선택(qty_fit.py)에서만 쓴다 — 앱 실행에는 필요 없다.

필요 패키지: statsmodels, scipy, pymannkendall (requirements-fit.txt).
판단 기준
  추세      Mann-Kendall(Hamed-Rao 자기상관 보정) p<0.05 이면 증가/감소, 아니면 없음 (주별 합계)
  주간 계절성 일별 STL(주기 7)의 계절성 강도 max(0, 1−Var(잔차)/Var(계절+잔차))
  연간 패턴  월별 합계에서 선형 추세를 뺀 값이 달마다 다른지 Kruskal-Wallis p<0.05 (24개월 이상일 때만)
  정상성    ADF p<0.05 이고 KPSS p≥0.05 → 정상 / ADF p≥0.05 이고 KPSS p<0.05 → 비정상 / 그 외 애매 (주별 합계)
  수요 유형  Syntetos-Boylan: ADI<1.32·CV²<0.49 평활, ADI<1.32·CV²≥0.49 불규칙, ADI≥1.32·CV²<0.49 간헐, 둘 다 이상 덩어리
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
import pymannkendall as mk
from scipy.stats import kruskal
from statsmodels.tsa.seasonal import STL
from statsmodels.tsa.stattools import adfuller, kpss

ALPHA = 0.05
ADI_CUT, CV2_CUT = 1.32, 0.49


def stl_strength(y, period, trend=None):
    """periodic 계절성 STL 의 (추세 강도, 계절성 강도)."""
    res = STL(np.asarray(y, float), period=period, seasonal=100001, seasonal_deg=0, trend=trend).fit()
    t, s, r = res.trend, res.seasonal, res.resid
    f = lambda comp: max(0.0, 1 - np.var(r) / np.var(comp + r)) if np.var(comp + r) > 0 else np.nan
    return f(t), f(s)


def stationarity(y):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # KPSS p 가 표 범위를 넘으면 경고 (0.01 / 0.1 로 잘림)
        adf_p = adfuller(y, regression="c", autolag="AIC")[1]
        kpss_p = kpss(y, regression="c", nlags="auto")[1]
    if adf_p < ALPHA and kpss_p >= ALPHA:
        return "정상"
    if adf_p >= ALPHA and kpss_p < ALPHA:
        return "비정상"
    return "애매"


def trend(y):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        adj = mk.hamed_rao_modification_test(y)
    if np.isnan(adj.p):
        return "판단 불가"
    return "없음" if adj.p >= ALPHA else ("증가" if adj.s > 0 else "감소")


def intermittency(y):
    y = np.asarray(y, float)
    nz = y[y > 0]
    if len(nz) == 0:
        return "없음"
    adi = len(y) / len(nz)
    cv2 = (nz.std(ddof=0) / nz.mean()) ** 2
    if adi < ADI_CUT:
        return "평활" if cv2 < CV2_CUT else "불규칙"
    return "간헐" if cv2 < CV2_CUT else "덩어리"


def annual(monthly: pd.Series) -> str:
    if len(monthly) < 24:
        return "자료 부족"
    x = np.arange(len(monthly))
    resid = monthly.values - np.polyval(np.polyfit(x, monthly.values, 1), x)
    s = pd.Series(resid, index=monthly.index)
    p = kruskal(*[g.values for _, g in s.groupby(s.index.month)]).pvalue
    return "있음" if p < ALPHA else "확인 안 됨"


def diagnose(daily: pd.Series) -> dict:
    """하루도 빠지지 않은 일별 시계열(달력일, 발주 없는 날 0) 하나의 진단."""
    d = daily.astype(float)
    key = d.index - pd.to_timedelta(d.index.weekday, unit="D")
    w = d.groupby(key).sum()[d.groupby(key).size() == 7]
    m = d.resample("MS").sum()[d.resample("MS").size() == d.resample("MS").size().index.days_in_month]
    _, week_season = stl_strength(d.values, 7, trend=553) if len(d) >= 560 else (np.nan, np.nan)
    return {"추세": trend(w.values), "정상성": stationarity(w.values), "주간계절성": float(week_season),
            "연간패턴": annual(m), "수요유형_주": intermittency(w.values), "수요유형_일": intermittency(d.values)}
