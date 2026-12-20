"""ORDO Team — 스케줄 자료가 끝난 다음 달의 배치안(초안) (Streamlit 비의존).

실제 스케줄은 정제 자료의 마지막 날까지만 있다. 그 다음 달은 아래 순서로 ORDO 가 초안을 짠다. 확정은 관리자가 한다.
1. 평소 패턴: 사람마다 같은 요일 유형(월~토, 일·공휴일)의 최근 4번 중 2번 이상 일했으면 그 요일에 가장 자주 쓴 근무 코드로 넣고,
   주마다 최근 4주 주당 근무일 수를 넘지 않게 덜 일한 요일·평일부터 뺀다(쉬는 요일이 돌아가는 사람 때문).
2. 근무 가능 시간: 직원이 휴대폰으로 '못 나오는 날'을 냈으면 빼고, '더 나올 수 있는 날'은 채울 때 먼저 쓴다.
3. 필요 근무시간: 날마다 매출 예측으로 낸 필요 범위(staffing_agent)보다 모자라면 그날 쉬는 사람을 문제 표시가 적고 비용이 적은 순으로 넣고,
   넘치면 PT 를 그 주 근무가 많은 순으로 빼되 하한 아래로는 내리지 않는다.
4. 책임자: 과거 모든 영업일에 정직원이 1명 이상 있었으므로, 정직원이 없는 날은 정직원을 먼저 넣는다.
5. 교육 미완료자(지난달 스케줄에 없던 신입·복귀자 중 Guide 수료 전): 혼자 맡지 않도록 '교육' 근무로만 넣고 필요 시간에도, 대체 후보에도 넣지 않는다.

근무 과다: 사람별 배치안 월 근무시간이 본인의 최근 3개월 최대보다 8시간 넘게 많으면 경고한다.
예산: 최근 3개월 PT 인건비 ÷ 매출 비율 × 그 달 예상 매출을 기준으로, 배치안 PT 인건비가 넘으면 경고한다.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache

import pandas as pd

import staffing_agent as sa

PATTERN_LOOKBACK = 4      # 같은 요일 유형 최근 몇 번을 보나
PATTERN_MIN = 2           # 그중 몇 번 이상 일했으면 패턴으로 보나
WORK = ("근무", "훈련")
TRAINING = "교육"          # 교육 미완료자의 동반 근무 (근무시간 합계에 넣지 않는다)
UNABLE, EXTRA = "불가", "가능"
BUDGET_MONTHS = 3
COLS = ["월", "부서", "이름", "직급", "날짜", "원문", "종류", "근무시간", "비고", "구분", "직급순위", "주부서", "집계", "date"]


@dataclass
class Draft:
    ym: str
    rows: pd.DataFrame                       # _foh_rows 와 같은 열 + 비고(ORDO 가 바꾼 이유)
    changes: list = field(default_factory=list)   # [{날짜, 이름, 변경, 이유}]
    warnings: list = field(default_factory=list)  # [{날짜|None, 종류, 내용}]


def data_end(dept: str = "FOH") -> date:
    return sa._actual_rows(dept)["date"].max()


def draft_month(dept: str = "FOH") -> str:
    """초안을 짜는 달 = 실제 스케줄이 끝난 다음 달."""
    e = data_end(dept)
    return f"{(e.replace(day=1) + timedelta(days=32)):%Y-%m}"


def _days(ym: str) -> list[date]:
    y, m = map(int, ym.split("-"))
    first = date(y, m, 1)
    last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return [first + timedelta(days=i) for i in range((last - first).days + 1)]


def _pattern(hist: pd.DataFrame, closed) -> dict:
    """{이름: {요일유형: (코드, 시간, 일한 횟수)}} — 같은 요일 유형 최근 4번(휴점일 제외) 중 2번 이상 일한 경우만."""
    dt = sa._sf().day_type
    hist = hist[hist["집계"]]
    open_days = sorted(d for d in set(hist["date"]) if not closed(d))
    out: dict = {}
    for t in range(7):
        recent = [d for d in open_days if dt(d) == t][-PATTERN_LOOKBACK:]
        x = hist[hist["date"].isin(recent)]
        for name, g in x.groupby("이름"):
            w = g[g["종류"].isin(WORK)]
            if len(w) >= PATTERN_MIN:
                code = Counter(w["원문"].astype(str)).most_common(1)[0][0]
                out.setdefault(name, {})[t] = (code, float(w[w["원문"].astype(str) == code]["근무시간"].median()), len(w))
    return out


def _own_pattern(hist: pd.DataFrame, name: str) -> tuple[dict, float | None]:
    """복귀자: 지난달에 없던 사람은 그 사람이 마지막으로 일한 기록에서 평소 패턴을 가져온다.
    ({요일유형: (코드, 시간, 일한 횟수)}, 주당 근무일) — 요일 유형마다 그 사람이 나온 최근 4번 중 2번 이상 일한 경우."""
    dt = sa._sf().day_type
    me = hist[(hist["이름"] == name) & hist["집계"]]
    if me.empty:
        return {}, None
    out = {}
    for t, g in me.groupby(me["date"].map(dt)):
        w = g.sort_values("date").tail(PATTERN_LOOKBACK)
        w = w[w["종류"].isin(WORK)]
        if len(w) >= PATTERN_MIN:
            code = Counter(w["원문"].astype(str)).most_common(1)[0][0]
            out[int(t)] = (code, float(w[w["원문"].astype(str) == code]["근무시간"].median()), len(w))
    work = me[me["종류"].isin(WORK)]
    if work.empty:
        return out, None
    last = work["date"].max()
    mon = last - timedelta(days=last.weekday())
    per = [int(((work["date"] >= mon - timedelta(weeks=k)) & (work["date"] < mon - timedelta(weeks=k - 1))).sum()) for k in range(PATTERN_LOOKBACK, 0, -1)]
    return out, float(pd.Series(per).median())


def _weekly_days(hist: pd.DataFrame, before: date) -> dict:
    """{이름: 최근 4주(월~일) 주당 근무일 중앙값}. 사람마다 쉬는 요일이 돌아가므로 요일 패턴만 이어 붙이면 근무일이 늘어난다."""
    mon = before - timedelta(days=before.weekday())
    weeks = [mon - timedelta(weeks=k) for k in range(PATTERN_LOOKBACK, 0, -1)]
    w = hist[hist["종류"].isin(WORK) & hist["집계"] & (hist["date"] >= weeks[0]) & (hist["date"] < mon)]
    out = {}
    for name, g in w.groupby("이름"):
        per = [int(((g["date"] >= a) & (g["date"] < a + timedelta(days=7))).sum()) for a in weeks]
        out[name] = float(pd.Series(per).median())
    return out


def _base(ym: str, people: list, pat: dict, weekly: dict, closed) -> dict:
    """평소 패턴 배치 {date: {이름: (코드, 시간)}} — 주(월~일)마다 평소 근무일 수를 넘으면, 최근 덜 일한 요일·평일부터 뺀다."""
    dt = sa._sf().day_type
    days = [d for d in _days(ym) if not closed(d)]
    base: dict = {d: {} for d in days}
    for p in people:
        n = p["이름"]
        mine = [(d, pat[n][dt(d)]) for d in days if dt(d) in pat.get(n, {})]
        by_week: dict = {}
        for d, v in mine:
            by_week.setdefault(d - timedelta(days=d.weekday()), []).append((d, v))
        for mon, xs in by_week.items():
            span = sum(1 for k in range(7) if f"{mon + timedelta(days=k):%Y-%m}" == ym)
            cap = round(weekly.get(n, 7) * span / 7)
            xs = sorted(xs, key=lambda x: (-x[1][2], x[0].weekday() < 5, x[0]))[:cap]   # 자주 일한 요일·주말 먼저 남긴다
            for d, (code, h, _cnt) in xs:
                base[d][n] = (code, h)
    return base


_USUAL: list = [None, {}]      # (이력 표, {(이름, 요일 유형, 구분): 코드}) — 배치안 하나를 짜는 동안 같은 사람을 여러 번 찾는다


def _usual_shift(name: str, hist: pd.DataFrame, t: int, kind: str) -> tuple[str, float]:
    if _USUAL[0] is not hist:
        _USUAL[:] = [hist, {}]
    memo = _USUAL[1]
    if (name, t, kind) not in memo:
        memo[(name, t, kind)] = _find_usual_shift(name, hist, t, kind)
    return memo[(name, t, kind)]


def _find_usual_shift(name: str, hist: pd.DataFrame, t: int, kind: str) -> tuple[str, float]:
    """채우기용 코드: 그 사람이 그 요일 유형에 쓴 가장 흔한 코드, 없으면 그 사람 전체에서, 없으면 같은 구분(직원/PT) 전체에서."""
    w = hist[hist["종류"].isin(WORK) & hist["집계"]]       # hist 에는 요일 유형 열 dt 가 있어야 한다
    for g in (w[(w["이름"] == name) & (w["dt"] == t)], w[w["이름"] == name], w[(w["구분"] == kind) & (w["dt"] == t)], w[w["구분"] == kind]):
        if len(g):
            code = Counter(g["원문"].astype(str)).most_common(1)[0][0]
            return code, float(g[g["원문"].astype(str) == code]["근무시간"].median())
    return "C20.5", 8.5


def _row(person: dict, d: date, code: str, kind: str, hours: float, note: str = "") -> dict:
    return {"월": f"{d:%Y-%m}", "부서": person["부서"], "이름": person["이름"], "직급": person["직급"], "날짜": d.isoformat(),
            "원문": code, "종류": kind, "근무시간": hours, "비고": note, "구분": person["구분"], "직급순위": person["직급순위"],
            "주부서": person["주부서"], "집계": True, "date": d}


def build(ym: str, dept: str = "FOH", availability: dict | None = None, new_hires: tuple = (), trainees: frozenset = frozenset()) -> Draft:
    """ym 달의 배치안. availability = {이름: {date: '불가'|'가능'}}, new_hires = ((이름, 구분), …) 지난달 스케줄에 없던 사람(신입·복귀),
    trainees = 그중 Guide 미수료자."""
    import store_calendar as sc
    availability = availability or {}
    hist = sa._actual_rows(dept)
    hist = hist[hist["date"] < date.fromisoformat(f"{ym}-01")]
    hist = hist.assign(dt=[sa._sf().day_type(x) for x in hist["date"]])
    last_month = hist["월"].max()
    people = (hist[(hist["월"] == last_month) & hist["집계"]].sort_values("date")
              .drop_duplicates("이름", keep="last")[["이름", "직급", "구분", "직급순위", "부서", "주부서"]].to_dict("records"))
    people = [p for p in people if not hist[(hist["이름"] == p["이름"]) & (hist["월"] == last_month) & hist["종류"].isin(WORK)].empty]
    known = {p["이름"] for p in people}
    rank_pt = max((p["직급순위"] for p in people), default=99)
    for name, kind in new_hires:
        if name not in known:
            people.append({"이름": name, "직급": kind, "구분": kind, "직급순위": rank_pt + 1, "부서": dept, "주부서": dept})
    by_name = {p["이름"]: p for p in people}
    pat = _pattern(hist, sc.is_closed)
    weekly = _weekly_days(hist, date.fromisoformat(f"{ym}-01"))
    for name, _kind in new_hires:            # 복귀자는 본인의 마지막 근무 기록 패턴 (기록이 없는 신입은 빈 칸)
        if name not in known and name not in pat:
            own, per_week = _own_pattern(hist, name)
            if own:
                pat[name], weekly[name] = own, per_week or 7
    base = _base(ym, people, pat, weekly, sc.is_closed)
    hours_hist, sales = sa.daily_hours(dept), sa.sales_history()
    model = sa.fit(hours_hist, sales, date.fromisoformat(f"{ym}-01"))
    dt = sa._sf().day_type
    out, changes, warnings = [], [], []
    avail_all = availability
    usual_max = _recent_max(hist)
    worked: dict = {}        # 이름 → {날짜: 시간} (이 달 앞서 배치한 근무, 주휴·연속 근무 계산용)
    for d in _days(ym):
        avail = {n: availability.get(n, {}).get(d) for n in by_name}
        if sc.is_closed(d):
            out += [_row(p, d, "/", "휴무", 0.0, "휴점") for p in people]
            continue
        t = dt(d)
        day: dict = {}       # 이름 → (코드, 종류, 시간, 비고)
        for p in people:
            n = p["이름"]
            if n in trainees:
                if avail[n] == EXTRA or (n in base[d] and avail[n] != UNABLE):
                    code, h = base[d][n] if n in base[d] else _usual_shift(n, hist, t, p["구분"])
                    day[n] = (code, TRAINING, h, "교육 동반 근무")
                    changes.append({"날짜": d, "이름": n, "변경": f"교육 {code}", "이유": "Guide 수료 전이라 혼자 맡지 않는 동반 근무로만 넣었어요(필요 시간에 안 셈)."})
                else:
                    day[n] = ("/", "휴무", 0.0, "")
                continue
            if n in base[d] and avail[n] != UNABLE:
                code, h = base[d][n]
                day[n] = (code, "근무", h, "평소 패턴")
            else:
                day[n] = ("/", "휴무", 0.0, "")
                if n in base[d] and avail[n] == UNABLE:
                    changes.append({"날짜": d, "이름": n, "변경": "뺌", "이유": "직원이 못 나온다고 낸 날이에요."})
        out_day = lambda: [_row(by_name[n], d, *v) for n, v in day.items()]
        total = lambda: sum(v[2] for v in day.values() if v[1] in WORK)
        fc = _forecast(d)
        rng = sa.need(model, d, fc) if fc else None

        def fill(pool_kind=None, why=""):
            """그날 쉬는 사람 중 하나를 넣는다: 근무 가능 제출 → 문제 표시 적은 → 평소 최대 월 근무를 덜 넘는 → 추가 비용 적은 → 그 주 근무 적은 순."""
            mon = d - timedelta(days=d.weekday())
            scored = []
            for n, v in day.items():
                p = by_name[n]
                if v[1] != "휴무" or n in trainees or avail.get(n) == UNABLE or (pool_kind and (p["구분"] == "직원") != (pool_kind == "직원")):
                    continue
                code, h = _usual_shift(n, hist, t, p["구분"])
                mine = worked.get(n, {})
                week = sum(x for k, x in mine.items() if mon <= k < d)
                streak, k = 1, d - timedelta(days=1)
                while k in mine:
                    streak, k = streak + 1, k - timedelta(days=1)
                later = sum(base[k][n][1] for k in base if k > d and n in base[k] and avail_all.get(n, {}).get(k) != UNABLE)
                cost, flags = sa.assess(p["구분"], week, sum(mine.values()) + later, streak, h)   # 직원 OT 는 이 달 남은 평소 근무까지 넣고 본다
                over = sum(mine.values()) + later + h - usual_max.get(n, 0.0)          # 넣으면 본인 최근 3개월 최대를 넘는 시간
                scored.append((avail.get(n) != EXTRA, len(flags), max(over, 0.0), cost if cost is not None else 1e12, week, n, code, h, flags))
            if not scored:
                return False
            scored.sort()
            *_, name, code, h, flags = scored[0]
            note = why + (" · 직원이 더 나올 수 있다고 낸 날" if avail.get(name) == EXTRA else "") + (f" · 주의: {', '.join(flags)}" if flags else "")
            day[name] = (code, "근무", h, note)
            changes.append({"날짜": d, "이름": name, "변경": f"추가 {code}", "이유": note})
            return True

        if not any(by_name[n]["구분"] == "직원" and v[1] in WORK for n, v in day.items()):
            if not fill("직원", "정직원이 한 명도 없는 날이라 책임자로 넣었어요"):
                warnings.append({"날짜": d, "종류": "책임자 없음", "내용": "정직원이 모두 쉬거나 못 나오는 날이에요."})
        if rng is None:
            warnings.append({"날짜": d, "종류": "판단 불가", "내용": "매출 예측을 낼 수 없어 평소 패턴 그대로 두었어요."})
        else:
            _, lo, hi = rng
            while total() < lo - 1e-9:
                if not fill(None, f"필요 범위 {lo:,.0f}시간보다 {lo - total():,.1f}시간 모자라서 넣었어요"):
                    warnings.append({"날짜": d, "종류": "인원 부족", "내용": f"그날 쉬는 사람을 다 넣어도 필요 범위보다 {lo - total():,.1f}시간 모자라요."})
                    break
            while total() > hi + 1e-9:
                mon = d - timedelta(days=d.weekday())
                pts = [(sum(x for k, x in worked.get(n, {}).items() if mon <= k < d) + v[2], n)
                       for n, v in day.items() if v[1] in WORK and by_name[n]["구분"] != "직원" and avail[n] != EXTRA and total() - v[2] >= lo]
                if not pts:
                    break
                _, n = max(pts)
                changes.append({"날짜": d, "이름": n, "변경": f"뺌 {day[n][0]}",
                                "이유": f"필요 범위 {hi:,.0f}시간보다 {total() - hi:,.1f}시간 많아서 그 주 근무가 많은 PT를 뺐어요."})
                day[n] = ("/", "휴무", 0.0, "여유라 뺌")
        for n, v in day.items():
            if v[1] in WORK:
                worked.setdefault(n, {})[d] = v[2]
        out += out_day()
    rows = pd.DataFrame(out, columns=COLS)
    warnings += overwork_warnings(rows, hist)
    warnings += budget_warnings(ym, rows, dept)
    return Draft(ym, rows, changes, warnings)


def _recent_max(hist: pd.DataFrame, months: int = 3) -> pd.Series:
    """사람별 최근 3개월 중 가장 많이 일한 달의 근무시간."""
    w = hist[hist["종류"].isin(WORK) & hist["집계"]]
    recent = sorted(w["월"].unique())[-months:]
    return w[w["월"].isin(recent)].groupby(["이름", "월"])["근무시간"].sum().groupby(level=0).max()


def overwork_warnings(rows: pd.DataFrame, hist: pd.DataFrame, months: int = 3, slack: float = 8.0) -> list:
    """배치안 월 근무시간이 그 사람의 최근 3개월 최대보다 하루치(8시간) 넘게 많으면 경고."""
    mx = _recent_max(hist, months)
    now = rows[rows["종류"].isin(WORK)].groupby("이름")["근무시간"].sum()
    return [{"날짜": None, "종류": "근무 과다", "내용": f"{n}님 {h:,.0f}시간 — 최근 {months}개월 최대 {mx[n]:,.0f}시간보다 {h - mx[n]:,.0f}시간 많아요."}
            for n, h in now.items() if n in mx.index and h > mx[n] + slack]


# ---------------- 인건비 ----------------
def _wage(name: str, kind: str) -> float:
    import labor_data
    c = labor_data._t("PT리더_인건비")
    c = c[c["이름"] == name]
    return float(c.sort_values("월")["시급"].iloc[-1]) if len(c) else float(sa.WAGE.get(kind, sa.WAGE["PT"]))


def pt_cost(rows: pd.DataFrame) -> float:
    """PT·PT리더 인건비 추정: 시급 × 근무시간 + 주(월~일)별 주휴. 교육 근무도 임금은 나가므로 넣는다."""
    w = rows[rows["구분"].isin(sa.WAGE) & rows["종류"].isin(WORK + (TRAINING,))]
    total = 0.0
    for (name, kind), g in w.groupby(["이름", "구분"]):
        wage = _wage(name, kind)
        weeks = g.groupby([d - timedelta(days=d.weekday()) for d in g["date"]])["근무시간"].sum()
        total += wage * (g["근무시간"].sum() + sum(sa._paid_holiday(h) for h in weeks))
    return total


def budget(ym: str, dept: str = "FOH") -> dict | None:
    """기준 PT 인건비 = 최근 3개월 (PT 인건비 ÷ 순매출) × 그 달 예상 매출."""
    import labor_data
    cost = labor_data.monthly_cost().set_index("월")["합계(원)"]
    sales = sa.sales_history()
    by_m = pd.Series(sales.values, index=[f"{d:%Y-%m}" for d in sales.index]).groupby(level=0).sum()
    months = [m for m in sorted(set(cost.index) & set(by_m.index)) if m < ym and cost[m] > 0][-BUDGET_MONTHS:]
    if not months:
        return None
    ratio = sum(cost[m] for m in months) / sum(by_m[m] for m in months)
    expect = expected_sales(ym)
    return {"비율": ratio, "예상매출": expect, "기준": ratio * expect, "기준월": months}


@lru_cache(maxsize=512)
def _forecast(d: date) -> float | None:
    """그날 매출 예측 (staffing_agent.forecast_for 와 같은 값 — 배치안 날짜는 가장 최근 매출까지 쓴다)."""
    return sa.forecast_for(d)


def expected_sales(ym: str) -> float:
    import store_calendar as sc
    return float(sum(_forecast(d) or 0.0 for d in _days(ym) if not sc.is_closed(d)))


def budget_warnings(ym: str, rows: pd.DataFrame, dept: str = "FOH") -> list:
    b = budget(ym, dept)
    if not b:
        return []
    c = pt_cost(rows)
    if c > b["기준"]:
        return [{"날짜": None, "종류": "예산 초과",
                 "내용": f"배치안 PT 인건비 약 {c / 1e4:,.0f}만 원이 기준 {b['기준'] / 1e4:,.0f}만 원"
                         f"(최근 {len(b['기준월'])}개월 매출 대비 {b['비율'] * 100:.1f}% × 예상 매출)보다 {(c - b['기준']) / 1e4:,.0f}만 원 많아요."}]
    return []


# ---------------- 앱에서 쓰는 입력 ----------------
def current_inputs(ym: str, dept: str = "FOH") -> tuple:
    """(availability, new_hires, trainees) — 공용 DB·직원 명단·Guide 진도에서 읽는다. 캐시 키로 쓰도록 모두 hashable."""
    import accounts
    import guide
    import store_db
    a = sa._actual_rows(dept)
    hist_names = set(a[(a["월"] == a["월"].max()) & a["종류"].isin(WORK)]["이름"])       # 지난달 근무한 사람만 기존 인원
    new = tuple(sorted((s["name"], "PT" if s["rank"] in ("PT", "PT리더") else "직원") for s in accounts.staff_roster()
                       if s["dept"] == dept and s["name"] not in hist_names))
    trainees = frozenset(n for n, _ in new if not guide.completed(store_db.load_guide(n)))
    av = store_db.availability(ym)
    av_key = tuple(sorted((n, d, s) for n, days in av.items() for d, s in days.items()))
    return av_key, new, trainees


@lru_cache(maxsize=8)
def _cached(ym: str, dept: str, av_key: tuple, new: tuple, trainees: frozenset) -> Draft:
    av: dict = {}
    for n, d, s in av_key:
        av.setdefault(n, {})[d] = s
    return build(ym, dept, av, new, trainees)


def current(dept: str = "FOH") -> Draft:
    sa.refresh()                 # 매출·스케줄 파일이 새로 들어왔으면 다시 계산
    ym = draft_month(dept)
    return _cached(ym, dept, *current_inputs(ym, dept))


def trainees(dept: str = "FOH") -> frozenset:
    return current_inputs(draft_month(dept), dept)[2]


# ---------------- 검증: 지난달까지 자료로 짠 배치안 vs 실제 스케줄 ----------------
def backtest(ym: str, dept: str = "FOH") -> dict:
    """ym 이전 자료만으로 배치안을 짜서 실제와 비교: 날짜별 근무시간 오차(WAPE %), 실제 근무한 사람-날 중 배치안에도 있는 비율(%)."""
    d = build(ym, dept)
    w = d.rows[d.rows["종류"].isin(WORK)]
    a = sa._actual_rows(dept)
    a = a[(a["월"] == ym) & a["집계"] & a["종류"].isin(WORK)]
    ah, dh = a.groupby("date")["근무시간"].sum(), w.groupby("date")["근무시간"].sum()
    dh = dh.reindex(ah.index, fill_value=0.0)
    both = set(zip(a["이름"], a["date"])) & set(zip(w["이름"], w["date"]))
    return {"월": ym, "근무시간 오차(%)": round(float((dh - ah).abs().sum() / ah.sum() * 100), 1),
            "사람-날 일치(%)": round(len(both) / len(a) * 100), "고친 칸": len(d.changes)}


if __name__ == "__main__":
    for m in ("2026-08", "2026-09", "2026-10", "2026-11"):
        print(backtest(m))
