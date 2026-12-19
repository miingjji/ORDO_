"""화면 공통 헬퍼."""
import re
import zlib
from datetime import date, timedelta

import streamlit as st

import sales_data
import style
from state import get_store, get_today


def sales_anchor():
    """매출 화면의 기준일: 오늘, 단 데이터가 끝난 뒤라면 마지막 영업일."""
    return sales_data.anchor(get_today())


def data_status() -> str:
    """모든 화면이 같은 말로 쓰는 자료 기준 한 줄."""
    b, today = sales_data.last_date(), get_today()
    if today <= b:
        return f"수원점 실제 자료 {b:%m/%d}까지"
    nxt = b + timedelta(days=1)
    return (f"실제 자료는 {b:%m/%d}까지 · {nxt:%m/%d}~{today:%m/%d} 매출은 예측(평균 오차 약 {sales_data.FORECAST_ERR}%)"
            " · 새 자료를 올리면 실제 값으로 바뀌어요")


def sales_notice(what: str = "POS"):
    """매출 화면 안내: 모든 화면에서 같은 자료 기준 한 줄."""
    st.caption(":material/database: " + data_status())


def no_data(what: str = "표시할 데이터가 없어요"):
    """실제 데이터가 없을 때 안내 (가상 값으로 채우지 않는다)."""
    st.info(f"{what}", icon=":material/database_off:")


def won(n) -> str:
    return f"{int(n):,}원"


def won_short(n) -> str:
    """카드용 축약 표기: 430.9만원 / 1.2억원."""
    n = float(n)
    if abs(n) >= 1e8:
        return f"{n / 1e8:,.1f}억원"
    if abs(n) >= 1e4:
        return f"{n / 1e4:,.1f}만원"
    return f"{n:,.0f}원"


def lead(summary: str, detail: str = "", icon: str = "", key: str = ""):
    """화면 맨 위 설명: 한 줄 요약만 보이고, 긴 설명은 '자세히'를 눌러야 펼쳐진다 (글자 벽을 줄이려고)."""
    with st.container(horizontal=True, key=f"leadrow{('-' + key) if key else ''}", vertical_alignment="center"):
        st.caption(f"{icon} {summary}".strip())
        if detail:
            with st.popover("자세히", type="tertiary"):
                st.markdown(detail)


COST_WORDS = ("원가율", "인건비", "FL 비율", "폐기", "취소")      # 오르면 나쁜 지표: 증감 색을 뒤집는다


def kpis(items, key: str = ""):
    """items = [(라벨, 값, 보조문구 또는 None), ...] 를 카드 한 줄로. 같은 화면에 같은 라벨의 줄이 여러 번 나오면 key 로 구분한다."""
    with st.container(horizontal=True, key=f"kpirow-{key}{zlib.crc32('|'.join(i[0] for i in items).encode()):x}"):   # 칸 높이를 줄에서 맞춘다
        for i, (label, value, delta) in enumerate(items):
            with st.container(key=f"kpi-{key}{i}-{zlib.crc32(label.encode()):x}"):          # style.py 의 KPI 카드 CSS 대상
                st.html(style.kpi_chip(label, i))
                real = bool(delta) and re.match(r"^[+\-−]\d", delta) is not None          # +3.2% 같은 증감만 화살표·색을 쓰고, '영업일 28일' 같은 보조 문구는 그냥 글자로
                color = ("inverse" if any(w in label for w in COST_WORDS) else "normal") if real else "off"
                st.metric(label, value, delta, delta_color=color, delta_arrow="auto" if real else "off")


def pct_delta(now: float, before: float) -> str:
    if not before:
        return "—"
    return f"{(now - before) / before * 100:+.1f}%"


def date_range(label: str, days: int, key: str, upto_today: bool = False) -> tuple[date, date]:
    """기간 선택. 선택 도중(시작일만)에는 시작=종료로 처리. upto_today 면 오늘까지(실제 자료 뒤는 예측으로 채우는 화면)."""
    end = get_today() if upto_today else sales_anchor()
    with st.container(key="filterbar"):                     # 필터는 화면 상단의 카드형 바에 둔다
        value = st.date_input(label, value=(end - timedelta(days=days - 1), end), key=key, max_value=end)
    if isinstance(value, (tuple, list)):
        if len(value) == 2:
            return value[0], value[1]
        if len(value) == 1:
            return value[0], value[0]
    return value, value


def num_cols(*names) -> dict:
    """표의 숫자 열에 천 단위 구분을 적용하는 column_config."""
    return {n: st.column_config.NumberColumn(format="localized") for n in names}


def iso(df, col: str = "date"):
    """차트 x축 날짜를 영어 요일 표기 대신 YYYY-MM-DD 문자열로."""
    out = df.copy()
    out[col] = out[col].dt.strftime("%Y-%m-%d")
    return out


CHART_COLORS = ["#3182F6", "#B0B8C1", "#1B64DA", "#90C2FF", "#4E5968", "#D1D6DB", "#0B4BA8", "#6B7684"]


# 큰 숫자는 만·억으로 줄여 읽는다 (14,000,000 → 1,400만)
KR_LABEL = ("abs(datum.value) >= 1e8 ? format(datum.value / 1e8, ',.1~f') + '억' : "
            "abs(datum.value) >= 1e4 ? format(datum.value / 1e4, ',.0f') + '만' : format(datum.value, ',.0f')")


def y_axis(title: str | None = None, **kw):
    """세로축: 단위 제목은 눕히지 않고 축 위에 가로로, 큰 숫자는 만·억."""
    import altair as alt
    return alt.Axis(labelExpr=KR_LABEL, title=title, titleAngle=0, titleAlign="left", titleAnchor="end", titleBaseline="bottom",
                    titleX=-48, titleY=-10, titleFontWeight=500, titleColor="#6B7684", **kw)


def axis_chart(kind: str, data, *, x: str | None = None, y=None, x_label: str | None = None, y_label: str | None = None, alt_text: str,
               stack: bool = True, year: str | bool = False, height: int = 300):
    """가로축 글자가 눕지 않는 차트 (bar·line·area). data 는 DataFrame/Series — x 열을 주거나, 없으면 인덱스가 가로축.
    가로축이 날짜면 'MM-DD' 로 짧게 쓰고, 연도는 차트 왼쪽 위에 따로 적는다 (year=True 면 날짜에서 계산, 문자열이면 그대로)."""
    import altair as alt
    import pandas as pd
    df = data.to_frame(name=data.name or "값") if isinstance(data, pd.Series) else data.copy()
    if x is None:
        df = df.rename_axis("가로축").reset_index()
        x = df.columns[0]
    ys = [y] if isinstance(y, str) else list(y) if y else [c for c in df.columns if c != x]
    long = df[[x, *ys]].melt(id_vars=x, var_name="구분", value_name="값")
    temporal = pd.api.types.is_datetime64_any_dtype(df[x])
    order = None if temporal else list(dict.fromkeys(long[x]))
    title = None
    if year and temporal:
        y1, y2 = df[x].min().year, df[x].max().year
        title = alt.TitleParams(f"{y1}년" if y1 == y2 else f"{y1}년 ~ {y2}년", anchor="start", fontSize=13, fontWeight=600, color="#333D4B", offset=8)
    elif isinstance(year, str):
        title = alt.TitleParams(year, anchor="start", fontSize=13, fontWeight=600, color="#333D4B", offset=8)
    axis = alt.Axis(labelAngle=0, labelOverlap=True, title=x_label, **({"format": "%m-%d"} if temporal else {}))
    enc_x = alt.X(f"{x}:T" if temporal else f"{x}:N", axis=axis, **({} if temporal else {"sort": order}))
    enc_y = alt.Y("값:Q", axis=y_axis(y_label), **({"stack": None} if not stack and len(ys) > 1 and kind == "bar" else {}))
    multi = len(ys) > 1
    color = (alt.Color("구분:N", scale=alt.Scale(domain=ys, range=CHART_COLORS), legend=alt.Legend(orient="top", title=None, columns=6, labelLimit=140, symbolLimit=0))
             if multi else alt.value(CHART_COLORS[0]))
    tip = [alt.Tooltip(f"{x}:T" if temporal else f"{x}:N", title=x_label or "", **({"format": "%Y-%m-%d"} if temporal else {})),
           *([alt.Tooltip("구분:N", title="구분")] if multi else []), alt.Tooltip("값:Q", format=",.0f", title=y_label or "값")]
    base = alt.Chart(long)
    extras = []
    vals = long.dropna(subset=["값"])
    if not multi and kind in ("bar", "line") and len(vals) >= 3:       # 한 줄짜리 차트는 평균선·최고값을 같이 보여 준다
        unit = _unit(y_label)
        nz = vals[vals["값"] != 0]
        avg = float(nz["값"].mean()) if len(nz) else 0.0
        hi, lo = vals.loc[vals["값"].idxmax()], nz.loc[nz["값"].idxmin()] if len(nz) else None
        xs = lambda r: f"{r[x]:%m/%d}({'월화수목금토일'[r[x].weekday()]})" if temporal else str(r[x])
        parts = [f"<b>최고</b> {xs(hi)} {_fmt(hi['값'], unit)}"]
        if lo is not None and lo[x] != hi[x]:
            parts.append(f"<b>최저</b> {xs(lo)} {_fmt(lo['값'], unit)}")
        parts.append(f"<b>평균</b> {_fmt(avg, unit)}" + (" (0 제외)" if len(nz) < len(vals) else ""))
        if avg and hi["값"] > 0:
            parts.append(f"최고는 평균의 {hi['값'] / avg:.1f}배" if hi["값"] / avg >= 1.5 else f"최고는 평균보다 {(hi['값'] / avg - 1) * 100:.0f}% 높음")
        st.html('<div class="chart-insight">' + "<span>·</span>".join(parts) + "</div>")
        ref = pd.DataFrame({"평균": [avg], "글": [f"평균 {_fmt(avg, unit)}"]})
        extras.append(alt.Chart(ref).mark_rule(strokeDash=[4, 4], color="#8B95A1", strokeWidth=1).encode(y="평균:Q"))
        extras.append(alt.Chart(ref).mark_text(align="left", dx=4, dy=-7, fontSize=11, color="#6B7684", x=0).encode(y="평균:Q", text="글:N"))
        top = pd.DataFrame({x: [hi[x]], "값": [hi["값"]], "글": [_fmt(hi["값"], unit)]})
        tx = alt.X(f"{x}:T" if temporal else f"{x}:N", **({} if temporal else {"sort": order}))
        if kind == "line":
            extras.append(alt.Chart(top).mark_point(filled=True, size=60, color="#1B64DA").encode(x=tx, y="값:Q"))
        extras.append(alt.Chart(top).mark_text(dy=-10, fontSize=11, fontWeight=700, color="#1B64DA").encode(x=tx, y="값:Q", text="글:N"))
        if kind == "bar":                                     # 가장 높은 막대만 진한 파랑, 나머지는 옅게
            color = alt.condition(alt.datum[x] == (hi[x].isoformat() if temporal else hi[x]), alt.value("#3182F6"), alt.value("#B5D3FB"))
    if kind == "bar":
        mark = base.mark_bar()
        if multi and not stack:
            enc = dict(x=enc_x, y=enc_y, color=color, xOffset=alt.XOffset("구분:N", sort=ys), tooltip=tip)
        else:
            enc = dict(x=enc_x, y=enc_y, color=color, tooltip=tip)
    elif kind == "area":
        mark, enc = base.mark_area(opacity=0.85), dict(x=enc_x, y=enc_y, color=color, tooltip=tip)
    else:
        mark, enc = base.mark_line(point=False, strokeWidth=2), dict(x=enc_x, y=enc_y, color=color, tooltip=tip)
    chart = alt.layer(mark.encode(**enc), *extras) if extras else mark.encode(**enc)
    chart = chart.properties(height=height, background="#FFFFFF", **({"title": title} if title else {}))
    st.altair_chart(chart, width="stretch", alt=alt_text)   # 흰 카드 위에 그린다


def _unit(label: str | None) -> str:
    """세로축 제목에서 단위: '매출(원)' → 원, '매출 대비 %' → %."""
    if not label:
        return ""
    m = re.search(r"\(([^)]*)\)\s*$", label)
    u = m.group(1) if m else ("%" if label.rstrip().endswith("%") else "")
    return u if u in ("원", "%", "%p", "명", "시간", "건", "개", "일") else ""


def _fmt(v: float, unit: str) -> str:
    """요약 글의 숫자: 원은 만·억, %는 소수 한 자리."""
    if unit == "원":
        return won_short(v)
    if unit in ("%", "%p"):
        return f"{v:,.1f}{unit}"
    return f"{v:,.0f}{unit}" if abs(v) >= 10 else f"{v:,.1f}{unit}"


def forecast_chart(df, *, y_label: str, alt_text: str, height: int = 300):
    """실제(파란 실선)와 예측(회색 점선)을 한 차트에. df: date, sales, 구분(실제/예측). 예측 구간은 옅게 칠해 구분한다."""
    import altair as alt
    import pandas as pd
    real = df[df["구분"] == "실제"]
    pred = df[df["구분"] == "예측"]
    unit = _unit(y_label)
    parts = []
    if len(real):
        hi = real.loc[real["sales"].idxmax()]
        parts.append(f"<b>실제 최고</b> {hi['date']:%m/%d} {_fmt(hi['sales'], unit)}")
    if len(pred):
        p = pred[pred["date"] > (real["date"].max() if len(real) else pd.Timestamp.min)]
        if len(p):
            ph = p.loc[p["sales"].idxmax()]
            parts.append(f"<b>예측 최고</b> {ph['date']:%m/%d} {_fmt(ph['sales'], unit)}")
            parts.append(f"<b>예측 구간</b> {p['date'].min():%m/%d}~{p['date'].max():%m/%d}")
    if parts:
        st.html('<div class="chart-insight">' + "<span>·</span>".join(parts) + "</div>")
    x = alt.X("date:T", axis=alt.Axis(labelAngle=0, labelOverlap=True, title="일자", format="%m-%d"))
    y = alt.Y("sales:Q", axis=y_axis(y_label))
    tip = [alt.Tooltip("date:T", title="일자", format="%Y-%m-%d"), alt.Tooltip("구분:N"), alt.Tooltip("sales:Q", format=",.0f", title=y_label)]
    layers = []
    if len(pred) and len(real):
        band = pd.DataFrame({"a": [pred["date"].min()], "b": [pred["date"].max()]})
        layers.append(alt.Chart(band).mark_rect(color="#F2F4F6").encode(x="a:T", x2="b:T"))
        layers.append(alt.Chart(band).mark_text(align="left", baseline="top", dx=6, dy=6, y=0, fontSize=11, color="#6B7684", text="예측").encode(x="a:T"))
    if len(real):
        layers.append(alt.Chart(real).mark_line(strokeWidth=2, color=CHART_COLORS[0]).encode(x=x, y=y, tooltip=tip))
    if len(pred):
        layers.append(alt.Chart(pred.sort_values("date")).mark_line(strokeWidth=2, strokeDash=[5, 4], color="#8B95A1").encode(x=x, y=y, tooltip=tip))
        layers.append(alt.Chart(pred).mark_point(filled=True, size=28, color="#8B95A1").encode(x=x, y=y, tooltip=tip))
    st.altair_chart(alt.layer(*layers).properties(height=height, background="#FFFFFF"), width="stretch", alt=alt_text)
