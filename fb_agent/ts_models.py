"""시계열 모델의 한 걸음 앞 예측 (numpy 만 사용, 앱 실행 시 statsmodels 불필요).

모수는 qty_fit.py 가 statsmodels 로 학습해 data/model/*.json 에 저장한다. 여기서는 그 모수를 고정하고
시계열을 처음부터 따라가며 예측만 한다. 모든 함수는 같은 길이의 배열을 돌려준다:
  pred[t] = y[:t] (t 시점 이전 값) 만 보고 만든 t 시점 예측,  pred[len(y)] 자리는 없으므로 next_value() 로 다음 값을 얻는다.

모델 이름 (MODELS 의 키)
  SES                 단순 지수평활
  Holt                감쇠 추세 지수평활
  HW7 / HW7_trend     요일(7) 계절 Holt-Winters (가법), 감쇠 추세 포함 여부
  ARMA11              ARMA(1,1) + 상수
  AR1_year            AR(1) + 상수 + 1년 주기 곡선(sin·cos 2쌍) — 주별 전용
  Croston             발주가 있을 때의 1회 크기만 평활 (발주 1건 수량용)
  TSB                 발주 확률 × 1회 크기, 발주가 없으면 확률이 줄어든다 (간헐 수요용)
지수평활 계열은 statsmodels 의 한 걸음 앞 예측과 같은 값을, ARMA(1,1)은 앞 오차 0 에서 출발해 처음 몇 칸 뒤부터 같은 값을 낸다(test_ts_models).
요일 차분 SARIMA 는 넣지 않았다: 학습된 모수가 단위근 근처(예: AR 1.0, MA −0.996)라 조건부 계산이 칼만 필터 값과 계속 어긋난다.
"""
from __future__ import annotations

import numpy as np


def ses(y, alpha, l0):
    y = np.asarray(y, float); out = np.empty(len(y) + 1); l = l0
    for t, v in enumerate(y):
        out[t] = l
        l = alpha * v + (1 - alpha) * l
    out[-1] = l
    return out


def holt(y, alpha, beta, phi, l0, b0):
    y = np.asarray(y, float); out = np.empty(len(y) + 1); l, b = l0, b0
    for t, v in enumerate(y):
        out[t] = l + phi * b
        ln = alpha * v + (1 - alpha) * (l + phi * b)
        b = beta * (ln - l) + (1 - beta) * phi * b
        l = ln
    out[-1] = l + phi * b
    return out


def hw7(y, alpha, gamma, l0, s0, beta=0.0, phi=1.0, b0=0.0):
    """가법 Holt-Winters, 주기 7. s0 = 첫 관측 직전 7칸의 계절값(오래된 것부터). beta=0·b0=0 이면 추세 없음."""
    y = np.asarray(y, float); out = np.empty(len(y) + 1)
    l, b, s = l0, b0, list(s0)
    for t, v in enumerate(y):
        out[t] = l + phi * b + s[-7]
        ln = alpha * (v - s[-7]) + (1 - alpha) * (l + phi * b)
        bn = beta * (ln - l) + (1 - beta) * phi * b
        s.append(gamma * (v - l - phi * b) + (1 - gamma) * s[-7])
        l, b = ln, bn
    out[-1] = l + phi * b + s[-7]
    return out


def arma11(y, c, phi, theta):
    y = np.asarray(y, float); out = np.empty(len(y) + 1)
    mu = c / (1 - phi) if abs(1 - phi) > 1e-9 else c
    prev_y, prev_e = mu, 0.0
    for t, v in enumerate(y):
        out[t] = c + phi * prev_y + theta * prev_e
        prev_e, prev_y = v - out[t], v
    out[-1] = c + phi * prev_y + theta * prev_e
    return out


def fourier(t_years, k=2):
    t = np.asarray(t_years, float)
    return np.column_stack([f(2 * np.pi * i * t) for i in range(1, k + 1) for f in (np.sin, np.cos)])


def ar1_year(y, c, phi, beta, t_years):
    """y_t = c + βx_t + u_t, u_t = φu_{t-1} + ε. t_years 는 y 보다 한 칸 길다(다음 칸의 시각 포함)."""
    y = np.asarray(y, float); X = fourier(t_years); out = np.empty(len(y) + 1)
    reg = c + X @ np.asarray(beta, float)
    prev_u = 0.0
    for t, v in enumerate(y):
        out[t] = reg[t] + phi * prev_u
        prev_u = v - reg[t]
    out[-1] = reg[len(y)] + phi * prev_u
    return out


def croston(y, alpha):
    """발주가 있었던 칸의 크기만 지수평활. 값 = '발주한다면 몇 개'(조건부 크기). 첫 발주 전에는 NaN."""
    y = np.asarray(y, float); out = np.full(len(y) + 1, np.nan); z = None
    for t, v in enumerate(y):
        out[t] = np.nan if z is None else z
        if v > 0:
            z = v if z is None else z + alpha * (v - z)
    out[-1] = np.nan if z is None else z
    return out


def tsb(y, alpha, beta):
    """TSB: 예측 = 발주 확률 p × 1회 크기 z. p 는 매 칸 갱신(발주 없으면 줄어듦), z 는 발주가 있을 때만."""
    y = np.asarray(y, float); out = np.full(len(y) + 1, np.nan); z = p = None
    for t, v in enumerate(y):
        out[t] = np.nan if z is None else p * z
        if z is None:
            if v > 0: z, p = v, 1.0
            continue
        p += beta * ((v > 0) - p)
        if v > 0: z += alpha * (v - z)
    out[-1] = np.nan if z is None else p * z
    return out


def run(name: str, params: dict, y, t_years=None) -> np.ndarray:
    """모델 이름과 모수로 한 걸음 앞 예측 경로(길이 len(y)+1)를 만든다."""
    p = params
    if name == "SES": return ses(y, p["alpha"], p["l0"])
    if name == "Holt": return holt(y, p["alpha"], p["beta"], p["phi"], p["l0"], p["b0"])
    if name == "HW7": return hw7(y, p["alpha"], p["gamma"], p["l0"], p["s0"])
    if name == "HW7_trend": return hw7(y, p["alpha"], p["gamma"], p["l0"], p["s0"], p["beta"], p["phi"], p["b0"])
    if name == "ARMA11": return arma11(y, p["c"], p["phi"], p["theta"])
    if name == "AR1_year": return ar1_year(y, p["c"], p["phi"], p["beta"], t_years)
    if name == "Croston": return croston(y, p["alpha"])
    if name == "TSB": return tsb(y, p["alpha"], p["beta"])
    raise ValueError(f"모르는 모델: {name}")


MODELS = ("SES", "Holt", "HW7", "HW7_trend", "ARMA11", "AR1_year", "Croston", "TSB")
