"""품목별 발주량 시계열·진단 엑셀을 만든다.

    .venv/bin/python analysis/timeseries/build_excel.py [--out 경로.xlsx]

데이터는 작업 폴더가 아니라 고정한 git 커밋(DATA_COMMIT)에서 읽는다. 어느 브랜치에 있어도 같은 결과가 나온다.
모델은 정하지 않는다. 데이터와 진단 결과만 만든다.
"""
import argparse
import io
import re
import subprocess
import sys
import tarfile
import tempfile
import warnings
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pymannkendall as mk
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from scipy.stats import kruskal
from statsmodels.tsa.seasonal import STL
from statsmodels.tsa.stattools import acf, adfuller, kpss

warnings.filterwarnings("ignore", category=pd.errors.PerformanceWarning)  # 수불부는 열이 많다

REPO = Path(__file__).resolve().parents[2]
DATA_COMMIT = "22e1b77a6549e263db6c18dccf143764d7035253"  # main, 2026-11-30 까지의 데이터
START, END = pd.Timestamp("2024-01-01"), pd.Timestamp("2026-11-30")
DEFAULT_OUT = Path("ORDO_품목별_발주량_시계열.xlsx")  # 실행한 폴더에 저장. 다른 곳은 --out

# 선정 기준 (바꾸면 품목 수가 달라진다)
MIN_ORDER_DAYS = 100
FIRST_ORDER_BY = pd.Timestamp("2024-03-31")
LAST_ORDER_FROM = pd.Timestamp("2026-09-02")
# 같은 품목인데 코드가 바뀐 것 {옛 코드: 지금 코드}
MERGE = {
    "0104010021": "0104010026",  # 아롱사태 (거래처 변경)
    "0101010021": "0101010118",  # 황설탕 3kg (거래처 변경)
    "0104010011": "0104010004",  # 하나로-돈사골(국내산,냉동)
}
CK_PATTERN = r"\(소\)|샤오마이|쩡짜오"  # 발주 대신 입고량으로 보는 CK 품목
ALPHA = 0.05
ADI_CUT, CV2_CUT = 1.32, 0.49
GROUP_ORDER = ["농산물", "공산품", "육류", "수산물"]
WEEKDAY = "월화수목금토일"


# ---------------------------------------------------------------- 데이터
def extract(tmp: Path) -> Path:
    tar = subprocess.run(
        ["git", "-C", str(REPO), "archive", DATA_COMMIT, "fb_agent/data/cleaned", "fb_agent/data/calendar",
         "fb_agent/store_calendar.py", "fb_agent/models.py", "fb_agent/errors.py"],
        check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        t.extractall(tmp, filter="data")
    return tmp / "fb_agent"


def load(root: Path, name: str) -> pd.DataFrame:
    return pd.concat([pd.read_csv(root / "data" / "cleaned" / str(y) / f"{name}.csv", dtype={"품목코드_RMS": str})
                      for y in (2024, 2025, 2026)], ignore_index=True)


def closed_days(root: Path) -> dict:
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(root))
    import store_calendar  # 앱과 같은 휴점 규칙
    return {pd.Timestamp(d): why for d, why in store_calendar.closures().items() if START <= pd.Timestamp(d) <= END}


def prepare(root: Path):
    p = load(root, "구매청구_정제")
    p["d"] = pd.to_datetime(p["청구일자"])
    p = p[p["d"].between(START, END)].copy()
    p["code"] = p["품목코드_RMS"].replace(MERGE)

    r = load(root, "입고_정제")
    r["code"] = r["품목코드_RMS"].replace(MERGE)
    cls = r.sort_values("입고일자", kind="stable").groupby("code")[["대분류명", "중분류명"]].last()

    p = p.sort_values(["d", "청구번호", "청구순번"], kind="stable")
    info = p.groupby("code").agg(
        품목명=("품명", "last"), 거래처=("거래처", "last"), 규격=("규격", "last"),
        발주일수=("d", "nunique"), 총발주량=("발주수량", "sum"), 청구줄수=("d", "size"), 첫발주일=("d", "min"), 마지막발주일=("d", "max"))
    info["단위"] = p.groupby("code")["발주단위"].agg(lambda s: "/".join(dict.fromkeys(s)))
    info["원본코드"] = p.groupby("code")["품목코드_RMS"].agg(lambda s: ", ".join(sorted(set(s))))
    info["미입고_입고0_줄수"] = p[p["처리상태"] != "입고"].groupby("code").size()
    info["미입고_입고0_줄수"] = info["미입고_입고0_줄수"].fillna(0).astype(int)
    info = info.join(cls)

    pick = info[(info["발주일수"] >= MIN_ORDER_DAYS) & (info["첫발주일"] <= FIRST_ORDER_BY)
                & (info["마지막발주일"] >= LAST_ORDER_FROM)].copy()
    pick["_g"] = pick["중분류명"].map({g: i for i, g in enumerate(GROUP_ORDER)}).fillna(len(GROUP_ORDER))
    pick = pick.reset_index().sort_values(["_g", "발주일수", "code"], ascending=[True, False, True]).set_index("code")
    pick["표머리"] = pick["품목명"] + " (" + pick["단위"] + ")"
    assert pick["표머리"].is_unique, "품목명이 겹칩니다"

    days = pd.date_range(START, END)
    daily = (p[p["code"].isin(pick.index)].groupby(["d", "code"])["발주수량"].sum().unstack()
             .reindex(index=days, columns=pick.index).fillna(0.0))
    return p, pick, daily


def load_fillings(root: Path, closed: dict):
    """CK 소(샤오롱바오·완탕·바오)와 샤오마이·쩡짜오의 날짜별 입고량(팩). 수불부 입고내역의 1일~31일 칸에서 읽는다.

    값: 입고가 있으면 팩 수, 영업일에 없으면 0, 휴점일에 없거나 품목이 아직 없던(없어진) 기간은 빈칸(NaN).
    """
    files = sorted((root / "data" / "cleaned" / "수불부").glob("*/*/입고내역_정제.csv"))
    t = pd.concat([pd.read_csv(f, low_memory=False, dtype={"품목코드_RMS": str}).assign(월=f.parent.name) for f in files],
                  ignore_index=True)
    t = t[(t["거래처명"] == "CK") & t["품명"].str.contains(CK_PATTERN)]
    t = t[(t["월"] >= f"{START:%Y-%m}") & (t["월"] <= f"{END:%Y-%m}")]
    assert t["월"].nunique() == 35 and not t.duplicated(["월", "품목코드_RMS"]).any()
    long = t.melt(id_vars=["월", "품목코드_RMS"], value_vars=[f"{i}일_수량" for i in range(1, 32)], var_name="일", value_name="q")
    long = long[long["q"].fillna(0) != 0].copy()
    long["d"] = pd.to_datetime(long["월"] + "-" + long["일"].str[:-4].str.zfill(2))
    assert abs(long["q"].sum() - t["당월합계_수량"].sum()) < 1e-6, "날짜별 합이 월 합계와 다릅니다"

    days = pd.date_range(START, END)
    q = long.pivot_table(index="d", columns="품목코드_RMS", values="q", aggfunc="sum").reindex(days).fillna(0.0)
    meta = t.sort_values("월", kind="stable").groupby("품목코드_RMS")[["품명", "환산단위"]].last()
    meta = meta[meta.index.isin(q.columns)]
    # 규격이 바뀌었거나 둘이 같이 들어오는 소는 중량(kg) 합계도 만든다
    combos = {"합계-샤오롱바오": ("샤오롱바오(소) 합계 (kg)", ["0202010010", "0202010014"]),
              "합계-게살": ("게살(소) 합계 (kg)", ["0202010008", "0202010015"])}
    for key, (_, codes) in combos.items():
        q[key] = sum(q[c] * float(meta.loc[c, "환산단위"]) / 1000 for c in codes)

    info = []
    for code in q.columns:
        got = q.index[q[code] > 0]
        first, last = got[0], got[-1]
        start = START if first <= START + pd.Timedelta(days=7) else first
        end = last if (END - last).days > 60 else END
        if code in combos:
            name, unit, size = combos[code][0], "kg", None
        else:
            name, size = meta.loc[code, "품명"].split("_")[0].strip(), float(meta.loc[code, "환산단위"])
            if code == "0202010014":
                name = "샤오롱바오(소) 1kg [수원·광복·인천]"
            unit = "팩"
        count = None if code in combos else re.search(r"_(\d+)ea/pk", meta.loc[code, "품명"])
        if code in combos:
            head = name
        elif count and ("샤오마이" in name or "쩡짜오" in name):
            head = f"{name} ({count[1]}개 팩)"
        else:
            head = f"{name} ({size:g}g 팩)"
        info.append(dict(code=code, 품목명=name, 단위=unit, 팩중량g=size, 표머리=head, 시작=start, 끝=end, 첫입고=first, 마지막입고=last))
    info = pd.DataFrame(info).set_index("code")
    # 샤오롱바오 먼저, 그 안에서는 입고한 날이 많은 순
    info["_x"] = ~info["품목명"].str.contains("샤오롱")
    info["_c"] = ~info.index.str.startswith("합계")
    info["_n"] = -(q[info.index] > 0).sum()
    info = info.sort_values(["_x", "_c", "_n"], kind="stable")
    assert info["표머리"].is_unique

    q = q[info.index]
    closed_mask = q.index.isin(list(closed))
    for code, it in info.iterrows():
        q.loc[(q.index < it["시작"]) | (q.index > it["끝"]), code] = np.nan
        q.loc[closed_mask & (q[code] == 0), code] = np.nan
    return info, q


# ---------------------------------------------------------------- 진단
def stl_strength(y, period, trend=None):
    """periodic 계절성 STL 의 (트렌드 강도, 계절성 강도). Hyndman & Athanasopoulos 의 F_T, F_S."""
    res = STL(np.asarray(y, float), period=period, seasonal=100001, seasonal_deg=0, trend=trend).fit()
    t, s, r = res.trend, res.seasonal, res.resid
    f = lambda comp: max(0.0, 1 - np.var(r) / np.var(comp + r)) if np.var(comp + r) > 0 else np.nan
    return f(t), f(s)


def stationarity(y):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # KPSS p값이 표 범위를 넘으면 경고 (0.01 / 0.1 로 잘림)
        adf_p = adfuller(y, regression="c", autolag="AIC")[1]
        kpss_p = kpss(y, regression="c", nlags="auto")[1]
    if adf_p < ALPHA and kpss_p >= ALPHA:
        verdict = "정상"
    elif adf_p >= ALPHA and kpss_p < ALPHA:
        verdict = "비정상"
    else:
        verdict = "애매"
    return adf_p, kpss_p, verdict


def trend(y, per_year):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        raw = mk.original_test(y)
        adj = mk.hamed_rao_modification_test(y)
    if np.isnan(adj.p):  # 자기상관 보정 분산이 음수가 되면 p 를 계산할 수 없다
        direction = "판단 불가"
    else:
        direction = "없음" if adj.p >= ALPHA else ("증가" if adj.s > 0 else "감소")
    return direction, adj.p, raw.p, raw.slope * per_year


def intermittency(y):
    y = np.asarray(y, float)
    nz = y[y > 0]
    adi = len(y) / len(nz)
    cv2 = (nz.std(ddof=0) / nz.mean()) ** 2
    if adi < ADI_CUT:
        kind = "평활(smooth)" if cv2 < CV2_CUT else "불규칙(erratic)"
    else:
        kind = "간헐(intermittent)" if cv2 < CV2_CUT else "덩어리(lumpy)"
    return (y == 0).mean(), adi, cv2, kind


def annual(monthly: pd.Series):
    """월별 합계(35개월)에서 선형 추세를 뺀 뒤, 달(1~12월)에 따라 차이가 있는지 Kruskal-Wallis 로 본다."""
    x = np.arange(len(monthly))
    resid = monthly.values - np.polyval(np.polyfit(x, monthly.values, 1), x)
    s = pd.Series(resid, index=monthly.index)
    p = kruskal(*[g.values for _, g in s.groupby(s.index.month)]).pvalue
    table = pd.DataFrame({"y": s.index.year, "m": s.index.month, "v": resid}).pivot(index="m", columns="y", values="v")
    corr = table.corr().values
    return ("있음" if p < ALPHA else "확인 안 됨"), p, np.nanmean(corr[np.triu_indices_from(corr, 1)])


def diagnose_one(d: pd.Series, open_mask: pd.Series) -> dict:
    """하루도 빠지지 않은 일별 시계열 하나의 진단. 자료가 모자란 지표는 비운다."""
    key = d.index - pd.to_timedelta(d.index.weekday, unit="D")
    w = d.groupby(key).sum()[d.groupby(key).size() == 7]            # 7일이 다 있는 주만
    m = d.resample("MS").sum()[d.resample("MS").size() == d.resample("MS").size().index.days_in_month]  # 꽉 찬 달만
    nan = np.nan
    wdir, wp, wp_raw, wslope = trend(w.values, 52)
    w_ft = stl_strength(w.values, 52)[0] if len(w) >= 104 else nan
    d_ft, d_fs = stl_strength(d.values, 7, trend=553)
    a = acf(d.values, nlags=min(365, len(d) - 1), fft=True)
    wa = acf(w.values, nlags=min(52, len(w) - 1), fft=True)
    if len(m) >= 24:
        year_flag, year_p, year_corr = annual(m)
    else:
        year_flag, year_p, year_corr = "자료 부족", nan, nan
    w_adf, w_kpss, w_st = stationarity(w.values)
    d_adf, d_kpss, d_st = stationarity(d.values)
    w_zero, w_adi, w_cv2, w_kind = intermittency(w.values)
    d_zero, d_adi, d_cv2, d_kind = intermittency(d[open_mask.reindex(d.index) | (d > 0)].values)
    ddir, dp, dp_raw, _ = trend(d.values, 365)
    lag = lambda arr, k: arr[k] if len(arr) > k else nan
    return {
        "주평균": w.mean(),
        "[주] 트렌드 방향": wdir, "[주] MK p (자기상관 보정)": wp, "[주] MK p (보정 전)": wp_raw,
        "[주] Sen 기울기(주 수량 변화/년)": wslope, "[주] STL 트렌드 강도": w_ft,
        "[일] 주간(7일) 계절성 강도": d_fs, "[일] ACF 7일": lag(a, 7), "[일] ACF 365일": lag(a, 365), "[일] ACF 364일(같은 요일)": lag(a, 364),
        "[월] 연간 패턴": year_flag, "[월] Kruskal-Wallis p": year_p, "[월] 연도 간 월 패턴 상관": year_corr,
        "[주] ACF 1주": lag(wa, 1), "[주] ACF 52주": lag(wa, 52),
        "[주] ADF p": w_adf, "[주] KPSS p": w_kpss, "[주] 정상성 판단": w_st,
        "[주] 0인 주 비율": w_zero, "[주] ADI": w_adi, "[주] CV²": w_cv2, "[주] 수요 유형": w_kind,
        "[참고·일] 트렌드 방향": ddir, "[참고·일] MK p (자기상관 보정)": dp, "[참고·일] MK p (보정 전)": dp_raw,
        "[참고·일] STL 트렌드 강도": d_ft,
        "[참고·일] ADF p": d_adf, "[참고·일] KPSS p": d_kpss, "[참고·일] 정상성 판단": d_st,
        "[참고·일] 0인 날 비율": d_zero, "[참고·일] ADI": d_adi, "[참고·일] CV²": d_cv2, "[참고·일] 수요 유형": d_kind,
    }


def diagnose(pick, daily, open_mask):
    return pd.DataFrame([{"품목군": it["중분류명"], "품목코드": code, "품목명": it["품목명"], "단위": it["단위"],
                          **diagnose_one(daily[code], open_mask)} for code, it in pick.iterrows()])


def diagnose_fillings(info, q, open_mask):
    rows = []
    for code, it in info.iterrows():
        d = q.loc[it["시작"]:it["끝"], code].fillna(0.0)  # 휴점일 빈칸은 0 으로 계산
        rows.append({"품목코드": code, "품목명": it["표머리"], "단위": it["단위"], "진단 시작": d.index[0], "진단 끝": d.index[-1],
                     "주 수": int((d.groupby(d.index - pd.to_timedelta(d.index.weekday, unit="D")).size() == 7).sum()),
                     **diagnose_one(d, open_mask)})
    return pd.DataFrame(rows)


def noise_floor(n, period, which, reps=500, seed=0):
    """패턴이 전혀 없는 난수 시계열에서도 나오는 STL 강도의 95% 지점."""
    rng = np.random.default_rng(seed)
    trend_win = 553 if period == 7 else None
    return float(np.quantile([stl_strength(rng.standard_normal(n), period, trend_win)[which] for _ in range(reps)], 0.95))


# ---------------------------------------------------------------- 엑셀
FONT = "맑은 고딕"
HEAD_FILL = PatternFill("solid", fgColor="1F2A44")
CLOSED_FILL = PatternFill("solid", fgColor="E7E9EF")


def header(ws, row, names, widths=None):
    for j, name in enumerate(names, 1):
        c = ws.cell(row, j, name)
        c.font = Font(name=FONT, bold=True, color="FFFFFF")
        c.fill = HEAD_FILL
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        ws.column_dimensions[get_column_letter(j)].width = widths[j - 1] if widths else 14
    ws.row_dimensions[row].height = 45


def plain(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return int(v) if float(v).is_integer() else float(v)
    if isinstance(v, pd.Timestamp):
        return v.date()
    return v


def put(ws, row, values, fmt=None):
    for j, v in enumerate(values, 1):
        c = ws.cell(row, j, plain(v))
        if isinstance(c.value, date):
            c.number_format = "yyyy-mm-dd"
        elif fmt and isinstance(c.value, float):
            c.number_format = fmt


def build(out: Path):
    with tempfile.TemporaryDirectory() as tmp:
        root = extract(Path(tmp))
        p, pick, daily = prepare(root)
        closed = closed_days(root)
        ck_info, ck_daily = load_fillings(root, closed)

    days = daily.index
    is_closed = pd.Series(days.isin(list(closed)), index=days)
    # 표에 쓰는 값: CK(샤오롱바오 소 등)를 앞에, 발주 품목을 뒤에. 휴점일에 값이 없는 칸은 빈칸.
    shop = daily.mask(daily.eq(0) & is_closed.to_numpy()[:, None])
    table = pd.concat([ck_daily, shop], axis=1)
    heads = [f"[CK] {h}" for h in ck_info["표머리"]] + list(pick["표머리"])
    week_key = days - pd.to_timedelta(days.weekday, unit="D")
    weekly = table.groupby(week_key).sum(min_count=1)
    week_days = pd.Series(1, index=days).groupby(week_key).sum()
    week_closed = is_closed.astype(int).groupby(week_key).sum()
    monthly = table.resample("MS").sum(min_count=1)
    month_days = pd.Series(1, index=days).resample("MS").sum()
    month_closed = is_closed.astype(int).resample("MS").sum()

    ck_diag = diagnose_fillings(ck_info, ck_daily, ~is_closed)
    ck_diag.insert(0, "품목군", "CK")
    shop_diag = diagnose(pick, daily, ~is_closed)
    full_weeks = int((week_days == 7).sum())
    for k, (name, value) in enumerate((("진단 시작", START), ("진단 끝", END), ("주 수", full_weeks))):
        shop_diag.insert(4 + k, name, value)
    shop_diag = shop_diag.rename(columns={"주평균 발주량": "주평균"})
    assert list(ck_diag.columns) == list(shop_diag.columns)
    diag = pd.concat([ck_diag, shop_diag], ignore_index=True)
    floor_ft = noise_floor(full_weeks, 52, 0)
    floor_fs = noise_floor(len(days), 7, 1)

    wb = Workbook()
    wb.properties.created = wb.properties.modified = datetime(2026, 12, 3)

    # 1~3. 일별·주별·월별
    ws = wb.active
    ws.title = "일별_발주량"
    header(ws, 1, ["날짜", "요일", "휴점일 여부", "휴점 사유"] + heads, [12, 6, 9, 22] + [16] * len(heads))
    for i, d in enumerate(days, 2):
        put(ws, i, [d, WEEKDAY[d.weekday()], "휴점" if is_closed[d] else "", closed.get(d, "")] + list(table.loc[d].values))
        if is_closed[d]:
            for j in range(1, 5):
                ws.cell(i, j).fill = CLOSED_FILL
    ws.freeze_panes = "E2"
    wsw = wb.create_sheet("주별_발주량")
    header(wsw, 1, ["주 시작일(월)", "포함 일수", "휴점일 수"] + heads, [13, 8, 8] + [16] * len(heads))
    for i, d in enumerate(weekly.index, 2):
        put(wsw, i, [d, week_days[d], week_closed[d]] + list(weekly.loc[d].values))
    wsw.freeze_panes = "D2"
    wsm = wb.create_sheet("월별_발주량")
    header(wsm, 1, ["월", "포함 일수", "휴점일 수"] + heads, [10, 8, 8] + [16] * len(heads))
    for i, d in enumerate(monthly.index, 2):
        put(wsm, i, [d.strftime("%Y-%m"), month_days[d], month_closed[d]] + list(monthly.loc[d].values))
    wsm.freeze_panes = "D2"

    # 4. 진단요약
    wsd = wb.create_sheet("진단요약")
    rules = [
        "진단 기준 ([주]=주별 시계열(기준), [일]=일별, [월]=월별 합계). 모델은 정하지 않았음.",
        f"트렌드: Mann-Kendall(Hamed-Rao 자기상관 보정) p<{ALPHA} 이면 부호에 따라 증가/감소, 아니면 없음. 보정 전 p는 참고. 보정 분산이 음수라 p를 계산할 수 없으면 '판단 불가'(p 빈칸).",
        f"STL 트렌드 강도: 0~1, max(0, 1-Var(잔차)/Var(추세+잔차)). 패턴 없는 난수도 95%가 {floor_ft:.2f} 이하 → 그보다 커야 의미 있게 볼 수 있음.",
        f"주간 계절성 강도: 일별 STL(7일), 같은 식. 난수의 95% 지점 {floor_fs:.3f}. (주별 합계에는 7일 주기가 없어 일별로만 계산)",
        f"연간 패턴: 월별 합계에서 선형 추세를 뺀 값이 달(1~12월)마다 다른지 Kruskal-Wallis p<{ALPHA} 이면 '있음'. 35개월 이하라 검정력이 낮아 아니면 '확인 안 됨'.",
        f"정상성: ADF(귀무=비정상) p<{ALPHA} 이고 KPSS(귀무=정상) p≥{ALPHA} → 정상 / ADF p≥{ALPHA} 이고 KPSS p<{ALPHA} → 비정상 / 그 외 애매. KPSS p는 0.01~0.1 범위로만 계산됨.",
        f"수요 유형(Syntetos-Boylan): ADI<{ADI_CUT}·CV²<{CV2_CUT} 평활, ADI<{ADI_CUT}·CV²≥{CV2_CUT} 불규칙, ADI≥{ADI_CUT}·CV²<{CV2_CUT} 간헐, 둘 다 이상 덩어리.",
        "자료 부족: 104주 미만이면 주별 STL 트렌드 강도, 24개월 미만이면 연간 패턴, 52주·365일 ACF 는 비움. 26주 안팎인 품목의 검정값은 참고만.",
        f"{len(diag)}개 시계열을 각각 검정했으므로 p<{ALPHA} 중 일부(약 {len(diag) * ALPHA:.0f}개)는 우연일 수 있음.",
    ]
    for i, text in enumerate(rules, 1):
        wsd.cell(i, 1, text).font = Font(name=FONT, bold=i == 1)
    head = len(rules) + 2
    header(wsd, head, list(diag.columns), [9, 16, 36, 8, 12, 12, 7] + [12] * (len(diag.columns) - 7))
    for i, row in enumerate(diag.itertuples(index=False), head + 1):
        put(wsd, i, list(row), "0.000")
    wsd.freeze_panes = wsd.cell(head + 1, 4)
    wsd.auto_filter.ref = f"A{head}:{get_column_letter(len(diag.columns))}{head + len(diag)}"

    # 5. 설명: 짧은 설명 + 품목표
    g = pick["중분류명"].value_counts()
    n_closed_orders = int((daily[is_closed].sum(axis=1) > 0).sum())
    n_ck_codes = int((~ck_info.index.str.startswith("합계")).sum())
    items = [
        ("기간", f"{START:%Y-%m-%d} ~ {END:%Y-%m-%d}, {len(days)}일."),
        ("구성", f"열 이름이 [CK] 로 시작하는 {len(ck_info)}개(CK 품목 {n_ck_codes}개 + 중량 합계 2개)가 앞, 구매청구 발주 품목 {len(pick)}개가 뒤."),
        ("발주 품목 출처", "구매청구 리스트 (fb_agent/data/cleaned/{연도}/구매청구_정제.csv). 날짜는 청구일(발주일). 미입고도 발주량에 포함."),
        ("CK 품목 출처", "수불부 입고내역의 날짜별 입고량. 매장이 매일 마감 때 재고를 올리면 CK가 계산해 보내는 방식이라 입고량을 발주량으로 봄. 날짜는 입고일이고, 수량을 정하는 쪽은 CK."),
        ("단위", "품목마다 다름(팩·kg·개·박스). 팩 크기도 달라 품목끼리 더하거나 비교하면 안 됨. [CK] 합계(kg) 두 열은 개별 팩 열과 중복."),
        ("품목 선정", f"발주 품목: 발주한 날 {MIN_ORDER_DAYS}일 이상, 첫 발주 {FIRST_ORDER_BY:%Y-%m-%d} 이전, {LAST_ORDER_FROM:%Y-%m-%d} 이후에도 발주 ("
                      + ", ".join(f"{k} {v}" for k, v in g.items()) + "). CK: 이름에 '(소)'·'샤오마이'·'쩡짜오'가 있는 품목. 그 밖의 CK 품목, 음료·주류·소모품은 없음."),
        ("0과 빈칸", f"영업일에 발주(입고)가 없으면 0. 휴점일({int(is_closed.sum())}일)에 값이 없으면 빈칸이고, 휴점일에도 기록이 있으면 그대로 둠(발주 품목은 {n_closed_orders}일). "
                   "CK 품목이 아직 없던(없어진) 기간도 빈칸. 진단에서 휴점일 빈칸은 0으로 계산(간헐성 지표에서만 제외)."),
        ("주·월 합계", f"주는 월요일 시작. 마지막 주({weekly.index[-1]:%Y-%m-%d})는 하루뿐이라 진단에서 뺌. 휴점이 낀 주·월은 낮을 수 있음."),
        ("원본 중복", "2025년 원본에 같은 발주 줄이 입고일만 다르게 한 번 더 적힌 사본이 있어 한 번만 셈(전체 수량 48 차이)."),
        ("지표", "Mann-Kendall: 한 방향으로 움직이는지. Sen 기울기: 1년당 주 수량 변화. STL 강도: 추세·요일 패턴의 세기(0~1). ACF k: k만큼 떨어진 값끼리의 상관. "
                "ADF·KPSS: 정상성(귀무가설이 서로 반대). ADI: 발주 사이 평균 간격. CV²: 발주 수량의 들쭉날쭉한 정도."),
        ("해석 주의", "① 발주량은 소비량이 아님. ② 자료가 3년이 안 돼 연간 계절성 판단은 약함. ③ 2024-10-09 매장 리뉴얼 전후의 구조 변화는 따로 검정하지 않음."),
        ("만든 방법", f"analysis/timeseries/build_excel.py, 데이터 git 커밋 {DATA_COMMIT[:7]}."),
    ]
    wse = wb.create_sheet("설명")
    cols = ["품목군", "품목코드", "열 이름", "단위", "규격·팩 중량", "거래처", "발주(입고)한 날 수", "총량", "평균 간격(일)", "첫 날", "마지막 날", "비고"]
    for j, w in enumerate([15, 17, 38, 8, 20, 18, 11, 10, 10, 12, 12, 52], 1):
        wse.column_dimensions[get_column_letter(j)].width = w
    for i, (k, v) in enumerate(items, 1):
        wse.cell(i, 1, k).font = Font(name=FONT, bold=True)
        wse.cell(i, 1).alignment = Alignment(vertical="top")
        wse.cell(i, 2, v).alignment = Alignment(wrap_text=True, vertical="top")
        wse.merge_cells(start_row=i, start_column=2, end_row=i, end_column=len(cols))
        wse.row_dimensions[i].height = 17 * max(1, -(-len(v) // 120))

    head = len(items) + 2
    header(wse, head, cols, [15, 17, 38, 8, 20, 18, 11, 10, 10, 12, 12, 52])
    ck_notes = {"합계-샤오롱바오": "2kg 팩과 1kg 팩의 중량 합. 개별 열과 중복", "합계-게살": "500g 팩(2026-06 중단)과 300g 팩(2026-06 시작)의 중량 합. 개별 열과 중복",
                "0202010014": "2026-06부터. 기간이 짧음", "0202010013": "2025-11부터. 기간이 짧음",
                "0202010008": "2026-06 이후 300g 팩으로 바뀜. 추세는 합계로 볼 것", "0202010015": "2026-06부터. 추세는 합계로 볼 것"}
    row = head
    for h, (code, it) in zip(heads, ck_info.iterrows()):
        row += 1
        got = ck_daily[code][ck_daily[code] > 0]
        put(wse, row, ["CK", code, h, it["단위"], f"{it['팩중량g']:g}g" if pd.notna(it["팩중량g"]) else "중량 합계", "CK", len(got), got.sum(),
                       (it["마지막입고"] - it["첫입고"]).days / (len(got) - 1), it["첫입고"], it["마지막입고"], ck_notes.get(code, "")], "0.00")
    for code, it in pick.iterrows():
        row += 1
        notes = []
        if "," in it["원본코드"]:
            notes.append(f"코드가 바뀐 품목을 합침 ({it['원본코드']})")
        if (END - it["마지막발주일"]).days > 30:
            notes.append(f"{it['마지막발주일']:%Y-%m-%d} 이후 발주 없음 (끝부분 0은 중단일 수 있음)")
        put(wse, row, [it["중분류명"], code, it["표머리"], it["단위"], it["규격"], it["거래처"], it["발주일수"], it["총발주량"],
                       (it["마지막발주일"] - it["첫발주일"]).days / (it["발주일수"] - 1), it["첫발주일"], it["마지막발주일"], "; ".join(notes)], "0.00")

    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    print(f"저장: {out}")
    print(f"시트 {wb.sheetnames}, CK 열 {len(ck_info)}개 + 발주 품목 {len(pick)}개")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    build(ap.parse_args().out)
