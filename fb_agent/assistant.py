"""관리자 질문에 답하는 도우미 (Streamlit 비의존): 질문을 보고 매장 자료 조회 도구를 골라 쓴 뒤, 그 결과로만 답한다.

평소에는 ai_chat 의 모델이 여기 TOOLS 를 골라 부르고 답을 쓴다. 모델을 쓸 수 없을 때(키 없음·오류)는 reply() 가 낱말 규칙으로 도구를 골라 답한다.
숫자는 어느 쪽이든 여기 도구가 실제 자료로 계산한다.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache

import notice_text as N
import store_db
from agent import AgentContext, answer as list_answer
from ops_agent import DOW, when

_STOP = re.compile(r"어떻게|어디|언제|며칠|뭐|무엇|왜|얼마나|헷갈려\w*|궁금\w*|알려\s?\w*|되나요|되죠|돼죠|자꾸|돼요|해요|하나요|인가요|이야|이에요|안내해|먹는|하면|하는|[?!~.]")
_ASKS = re.compile(r"\?|나요|까요|가요|은지|는지|헷갈|궁금|모르겠|알려|뭐|뭘|무슨|어떻게|어디|언제|몇|왜")
DAYS = {"크리스마스 이브": (12, 24), "크리스마스이브": (12, 24), "크리스마스": (12, 25), "성탄절": (12, 25), "삼일절": (3, 1), "어린이날": (5, 5), "현충일": (6, 6),
        "광복절": (8, 15), "개천절": (10, 3), "한글날": (10, 9)}      # 날짜가 정해진 날 (설날·추석은 해마다 달라 달력에서 찾는다)
MIN_COVER = 0.5         # 매뉴얼 검색에서 질문 낱말이 이만큼은 들어 있어야 답으로 쓴다


@dataclass
class Reply:
    text: str
    used: list[str] = field(default_factory=list)                 # 확인한 자료
    links: list[tuple[str, str]] = field(default_factory=list)    # (버튼 글자, 화면 id)
    facts: list[tuple[str, str, str]] = field(default_factory=list)    # AI 가 확인한 것: (도구 설명, 질의, 결과 글)


# ---------------- 질문에서 날짜·품목·이름 읽기 ----------------
def read_day(q: str, today: date) -> date | None:
    for w, n in (("그저께", -2), ("어제", -1), ("오늘", 0), ("내일", 1), ("모레", 2)):
        if w in q:
            return today + timedelta(days=n)
    iso = re.search(r"(20\d\d)[-./년]\s*(\d{1,2})[-./월]\s*(\d{1,2})", q)
    if iso:
        try:
            return date(*map(int, iso.groups()))
        except ValueError:
            return None
    m = re.search(r"(\d{1,2})\s*(?:월|/|\.)\s*(\d{1,2})", q)
    if m:
        try:
            d = date(today.year, int(m.group(1)), int(m.group(2)))
            return min((d, d.replace(year=d.year - 1), d.replace(year=d.year + 1)), key=lambda x: abs((x - today).days))
        except ValueError:
            return None
    for w, (mo, dd) in DAYS.items():
        if w in q:
            d = date(today.year, mo, dd)
            return d if d >= today else d.replace(year=d.year + 1)
    m = re.search(r"(지난|저번|이번|다음)\s*주\s*([월화수목금토일])요일|(?<![가-힣])([월화수목금토일])요일", q)
    if m:
        wd = DOW.index(m.group(2) or m.group(3))
        base = today - timedelta(days=today.weekday()) + timedelta(days=wd)
        return base + timedelta(weeks={"지난": -1, "저번": -1, "이번": 0, "다음": 1, None: 0}[m.group(1)])
    return None


def read_period(q: str, last: date, today: date) -> tuple[date, date, str]:
    """매출·메뉴 질문의 기간. last = 실제 자료가 있는 마지막 날."""
    mon = last - timedelta(days=last.weekday())
    first = last.replace(day=1)
    m = re.search(r"(\d{1,2})월(?!\s*\d)", q)
    if m and 1 <= int(m.group(1)) <= 12:
        y = last.year if int(m.group(1)) <= last.month else last.year - 1
        s = date(y, int(m.group(1)), 1)
        return s, min((s + timedelta(days=32)).replace(day=1) - timedelta(days=1), last), f"{y}년 {s.month}월"
    if re.search(r"지난\s?달|저번\s?달|전월", q):
        e = min(today.replace(day=1), first if last < today.replace(day=1) - timedelta(days=1) else today) - timedelta(days=1)      # 오늘 기준 지난달, 그달 자료가 덜 들어왔으면 그 앞 달
        return e.replace(day=1), e, f"{e.month}월"
    if re.search(r"이번\s?달|이달", q):
        return first, last, f"{first.month}월 (자료가 있는 {last:%m/%d}까지)"
    if re.search(r"지난\s?주|저번\s?주", q):
        return mon - timedelta(days=7), mon - timedelta(days=1), f"{mon - timedelta(days=7):%m/%d}~{mon - timedelta(days=1):%m/%d} 주"
    d = read_day(q, today)
    if d and d <= last:
        return d, d, when(d)
    return last - timedelta(days=6), last, f"최근 7일 ({last - timedelta(days=6):%m/%d}~{last:%m/%d})"


@lru_cache(maxsize=4096)
def _base(name: str) -> str:
    return re.sub(r"[\s_]", "", re.sub(r"\(.*?\)|_.*$", "", name)).lower()


def find_items(q: str, names) -> list[str]:
    """질문에 이름이 들어 있는 품목. 가장 길게 맞은 이름들만."""
    t = re.sub(r"\s", "", q).lower()
    hit = [(len(_base(n)), n) for n in names if len(_base(n)) >= 2 and _base(n) in t]
    return [n for ln, n in hit if ln == max(hit)[0]][:4] if hit else []


def find_person(q: str, names) -> str | None:
    return next((n for n in sorted(names, key=len, reverse=True) if n in q or (len(n) == 3 and re.search(re.escape(n[1:]) + r"(?:님|씨|이|가|은|는)", q))), None)


def _staff_names() -> list[str]:
    import staffing_agent as sa
    try:
        return sorted(set(sa._foh_rows()["이름"]))
    except Exception:
        return []


def _won(v: float) -> str:
    return f"{v / 1e8:,.2f}억원" if abs(v) >= 1e8 else f"{v / 1e4:,.0f}만원"


# ---------------- 도구 ----------------
def t_stock_item(q, ctx, a) -> Reply:
    from data import ITEMS
    from unit_info import qty_for
    names = find_items(a.get("item") or q, ITEMS)
    recs = {r.item: r for r in ctx.recs}
    out = []
    for n in names:
        r, it = recs.get(n), ITEMS[n]
        if r is None or r.days_left is None:
            out.append(f"**{n}**: 최근 사용 기록이 없어 언제 떨어질지 계산할 수 없어요.")
            continue
        line = f"**{n}**의 재고는 약 **{r.days_left:.1f}일분** 남아 있고, {when(r.stockout_date)}쯤 떨어져요."
        if r.status in ("URGENT", "ORDER_NOW", "ORDER_SOON") and r.order_date and r.arrival_date:
            line += (f"\n- 추천: {when(r.order_date)}까지 {it.supplier.name}에 **{qty_for(n, r.order_packs)}** 발주 → {when(r.arrival_date)} 입고"
                     f"\n- 이유: 하루 약 {qty_for(n, it.daily_usage_g / it.pk_g)} 쓰고, 입고까지 {it.lead_time_label}이 걸려요." if getattr(it, "pk_g", 0) else
                     f"\n- 추천: {when(r.order_date)}까지 {it.supplier.name}에 **{qty_for(n, r.order_packs)}** 발주 → {when(r.arrival_date)} 입고")
            if r.status == "URGENT":
                line += "\n- 입고 전에 떨어질 수 있어 긴급배송을 함께 요청하는 편이 안전해요."
        else:
            line += " 지금은 발주하지 않아도 돼요."
        out.append(line)
    return Reply("\n\n".join(out) or "어떤 품목인지 찾지 못했어요. 품목 이름을 조금 더 자세히 적어 주세요.", ["현재 재고(추정)", "최근 사용량", "거래처 리드타임"], [("발주 추천 보기", "po-auto")])


def t_orders(q, ctx, a) -> Reply:
    return Reply(list_answer("지금 발주해야 할 품목은?", ctx), ["발주 추천"], [("발주 업무로 가기", "po-auto")])


def t_stock(q, ctx, a) -> Reply:
    return Reply(list_answer("재고 현황 요약", ctx), ["현재 재고(추정)"], [("소진 예측 보기", "stock-forecast")])


def t_supplier(q, ctx, a) -> Reply:
    from data import SUPPLIERS
    one = next((s for n, s in SUPPLIERS.items() if n.lower() in q.lower()), None)
    if one:
        return Reply(f"**{one.name}**에는 {one.order_days_label}요일에 발주할 수 있고, 리드타임은 {one.lead_time_label}이에요.", ["거래처 마스터"], [("리드타임 보기", "po-leadtime")])
    return Reply(list_answer("거래처 리드타임 " + q, ctx), ["거래처 마스터"], [("리드타임 보기", "po-leadtime")])


def t_calendar(q, ctx, a) -> Reply:
    return Reply(list_answer(q if any(w in q for w in ("일정", "휴무", "쉬는")) else "이번 주 일정", ctx), ["운영 달력"], [("운영 달력 열기", "home-dashboard")])


def t_sales(q, ctx, a) -> Reply:
    import sales_data as sd
    last = sd.last_date()
    d = read_day(q, ctx.today)
    if d and d > last:
        fc = sd.forecast_daily(d)
        hit = fc[fc["date"].dt.date == d]
        if hit.empty:
            return Reply(f"{when(d)}은 휴점일이거나 예측할 자료가 없어요.", ["매출 예측"])
        return Reply(f"{when(d)} 매출은 아직 자료가 없어 **예측**으로 알려 드려요. 약 **{_won(float(hit['sales'].iloc[0]))}**이에요. (평균 오차 약 {sd.FORECAST_ERR}%)", ["매출 예측 모델"], [("매출 현황", "sales-daily")])
    week = re.search(r"(이번|다음)\s?주", q)
    if week and not d:
        mon = ctx.today - timedelta(days=ctx.today.weekday()) + timedelta(days=7 if week.group(1) == "다음" else 0)
        sun = mon + timedelta(days=6)
        fc = sd.forecast_daily(sun)
        hit = fc[(fc["date"].dt.date >= mon) & (fc["date"].dt.date <= sun)]
        if mon > last and not hit.empty:
            return Reply(f"{week.group(1)} 주({mon:%m/%d}~{sun:%m/%d}) 매출은 아직 실제 자료가 없어 **예측**이에요. 합계 약 **{_won(float(hit['sales'].sum()))}** (하루 평균 오차 약 {sd.FORECAST_ERR}%, 실제 자료는 {last:%m/%d}까지)\n"
                         + "\n".join(f"- {when(x.date.date())} 약 {_won(float(x.sales))}" for x in hit.itertuples()), ["매출 예측 모델"], [("매출 현황", "sales-daily")])
    s, e, label = read_period(q, last, ctx.today)
    cur = sd.daily(s, e)
    if cur.empty:
        return Reply(f"{label} 매출 자료가 없어요.", ["POS 매출"])
    n = (e - s).days + 1
    ps, pe, name = ((s - timedelta(days=1)).replace(day=1), s - timedelta(days=1), "전월") if n >= 28 else (s - timedelta(days=7), e - timedelta(days=7), "전주 같은 요일" if n == 1 else "그 전주")
    prev = sd.daily(ps, pe)
    total, guests = float(cur["sales"].sum()), float(cur["customers"].sum())
    stale = re.search(r"이번|지난|저번|최근", q) and (ctx.today - last).days > 7
    lines = [(f"실제 매출 자료가 {last:%m/%d}까지라 그때를 기준으로 봤어요. " if stale else "") + f"{label} 매출은 **{_won(total)}**이에요."]
    if not prev.empty and prev["sales"].sum():
        p, pg = float(prev["sales"].sum()), float(prev["customers"].sum())
        lines.append(f"- {name}보다 **{(total - p) / p * 100:+.1f}%** ({_won(p)} → {_won(total)})")
        if pg and guests:
            g, t = (guests - pg) * p / pg, (total / guests - p / pg) * guests
            lines.append(f"- 이유: {'객수' if abs(g) >= abs(t) else '객단가'} 변화가 더 커요. 객수 {pg:,.0f} → {guests:,.0f}명, 객단가 {p / pg:,.0f} → {total / guests:,.0f}원")
    if n > 1:
        hi, lo = cur.loc[cur["sales"].idxmax()], cur[cur["sales"] > 0].loc[lambda x: x["sales"].idxmin()]
        lines.append(f"- 가장 높은 날 {when(hi['date'].date())} {_won(hi['sales'])}, 가장 낮은 날 {when(lo['date'].date())} {_won(lo['sales'])}")
    return Reply("\n".join(lines), [f"POS 매출 {s:%m/%d}~{e:%m/%d}"], [("매출 현황", "sales-daily"), ("객수·객단가", "sales-customers")])


def t_menu(q, ctx, a) -> Reply:
    import sales_data as sd
    names = sd.menu_names()
    for back in range(0, 120, 7):                   # 메뉴 자료는 매출보다 늦게 들어와서, 있는 기간까지 거슬러 간다
        s, e, label = read_period(q, sd.last_date() - timedelta(days=back), ctx.today)
        t = sd.menu_table(s, e)
        if not t.empty or re.search(r"\d월|지난|이번", q) and back:
            break
    if t.empty:
        return Reply(f"{label}에는 메뉴별 자료가 없어요.", ["POS 메뉴 매출"], [("메뉴 분석", "menu-status")])
    col = t.columns[0] if t.columns[0] != "순위" else t.columns[1]
    name_col = next((c for c in t.columns if "메뉴" in c or "상품" in c), col)
    low = bool(re.search(r"안\s?팔|적게|하위|부진|최저", q))
    hit = [n for n in names if len(_base(n)) >= 3 and _base(n) in re.sub(r"\s", "", q).lower()]
    if hit:
        pick = t[t[name_col].isin(hit)]
        if not pick.empty:
            return Reply(f"{label} 판매예요.\n" + "\n".join(f"- **{r[name_col]}** {r['판매수량']:,.0f}개, {_won(r['매출'])} (전체 {t['매출'].rank(ascending=False)[i]:.0f}위)" for i, r in pick.iterrows()),
                         ["POS 메뉴 매출"], [("메뉴 분석", "menu-status")])
    top = t[(t["판매수량"] > 0) & (t[name_col] != "기타")].sort_values("판매수량", ascending=low).head(5)
    return Reply(f"{label} 판매수량 {'하위' if low else '상위'} 5개예요.\n" + "\n".join(f"{i}. **{r[name_col]}** {r['판매수량']:,.0f}개 ({_won(r['매출'])})" for i, (_, r) in enumerate(top.iterrows(), 1)),
                 ["POS 메뉴 매출"], [("메뉴 분석", "menu-status")])


def t_schedule(q, ctx, a) -> Reply:
    import staffing_agent as sa
    import approved_shift
    import team_plan
    rows = approved_shift.apply(sa._foh_rows())
    d = read_day(q, ctx.today) or ctx.today
    who = find_person(q, set(rows["이름"]))
    work = [*team_plan.WORK, team_plan.TRAINING]
    note = " (ORDO 배치안, 확정 전)" if d > team_plan.data_end() else ""
    if who and not read_day(q, ctx.today):
        mon = ctx.today - timedelta(days=ctx.today.weekday())
        mine = rows[(rows["이름"] == who) & (rows["date"] >= mon) & (rows["date"] <= mon + timedelta(days=6)) & rows["종류"].isin(work)].sort_values("date")
        if mine.empty:
            return Reply(f"{who}님은 이번 주 근무가 없어요.", ["근무 스케줄"], [("스케줄표", "hr-schedule")])
        return Reply(f"{who}님 이번 주 근무예요{note}.\n" + "\n".join(f"- {when(r['date'])} {r['원문']}" for _, r in mine.iterrows()), ["근무 스케줄"], [("스케줄표", "hr-schedule")])
    day = rows[(rows["date"] == d) & rows["종류"].isin(work)]
    if who:
        me = day[day["이름"] == who]
        return Reply(f"{who}님은 {when(d)}에 " + (f"**{me.iloc[0]['원문']}** 근무예요{note}." if len(me) else "근무가 없어요."), ["근무 스케줄"], [("스케줄표", "hr-schedule")])
    if day.empty:
        return Reply(f"{when(d)}에는 짜 둔 근무가 없어요.", ["근무 스케줄"], [("스케줄표", "hr-schedule")])
    codes = ", ".join(f"{r['이름']} {r['원문']}" for _, r in day.sort_values("원문").iterrows())
    return Reply(f"{when(d)} 홀 근무는 **{len(day)}명, {day[day['종류'] != team_plan.TRAINING]['근무시간'].sum():,.0f}시간**이에요{note}.\n\n{codes}", ["근무 스케줄"], [("스케줄표", "hr-schedule")])


def t_staffing(q, ctx, a) -> Reply:
    import staffing_agent as sa
    d = read_day(q, ctx.today)
    mon = ctx.today - timedelta(days=ctx.today.weekday()) + timedelta(days=7)
    start, end = (d, d) if d else (mon, mon + timedelta(days=6)) if re.search(r"다음\s?주", q) else (ctx.today, ctx.today + timedelta(days=6))
    months = sorted({f"{start:%Y-%m}", f"{end:%Y-%m}"})
    import pandas as pd
    m = pd.concat([sa.apply_adjust(sa.month_plan(x), store_db.adjustments()) for x in months])
    m = m[(m["날짜"] >= start) & (m["날짜"] <= end) & m["판단"].isin(sa.STATUS)]
    if m.empty:
        return Reply("그 기간은 스케줄이나 매출 예측이 없어 판단할 수 없어요.", ["근무 스케줄", "매출 예측"])
    lines = [f"- {when(r['날짜'])} **{r['판단']}**: 짜 둔 {r['스케줄시간']:,.0f}시간, 필요 {r['필요_하한']:,.0f}~{r['필요_상한']:,.0f}시간" for _, r in m.iterrows()]
    lack, over = int((m["판단"] == "부족").sum()), int((m["판단"] == "여유").sum())
    head = f"부족한 날이 **{lack}일**, 여유로운 날이 {over}일 있어요." if lack or over else "모두 적정해요."
    return Reply(head + "\n" + "\n".join(lines), ["근무 스케줄", "매출 예측", "필요 근무시간 모델"], [("일자별 적정 인력", "hr-staffing")])


def t_plan_day(q, ctx, a) -> Reply:
    """하루 인력 계획에 필요한 것을 한 번에: 예상 매출, 지난 두 해 같은 날 실적, 필요·현재 근무, 출근 시각별 인원, 더 부를 수 있는 사람."""
    import approved_shift
    import sales_data as sd
    import staffing_agent as sa
    import store_calendar as sc
    import team_plan
    d = read_day(q, ctx.today) or ctx.today + timedelta(days=1)
    if sc.is_closed(d):
        return Reply(f"{when(d)}은 휴점일이에요.", ["운영 달력"])
    plan = sa.apply_adjust(sa.month_plan(f"{d:%Y-%m}"), store_db.adjustments())
    row = plan[plan["날짜"] == d].iloc[0]
    name = sc.public_holidays().get(d)
    out = [f"{when(d)}{f' {name}' if name else ''} ({row['묶음']}). 쉬는 시간 {'1시간' if d.weekday() >= 5 or name else '2시간'}."]
    model, per = sa.fit(sa.daily_hours(), sa.sales_history(), d.replace(day=1)), sa.per_person(sa.daily_hours(), d.replace(day=1)).get(row["묶음"])
    ppl = lambda h: f"{h:,.0f}시간(약 {round(h / per)}명)" if per else f"{h:,.0f}시간"
    past, top = [], 0.0
    for back in (1, 2):
        p = d.replace(year=d.year - back) if (d.month, d.day) != (2, 29) else None
        if name is None and p:
            p = d - timedelta(weeks=52 * back)          # 공휴일이 아니면 같은 요일끼리 견준다
        got = sd.day_sales(p) if p else None
        if got:
            h = sa.daily_hours()
            worked = f", 실제 근무 {h['인원'][p]:.0f}명 {h['시간'][p]:,.0f}시간" if p in h.index else ""
            past.append(f"- {p:%Y년} {when(p)} 실적: 매출 {_won(got['sales'])}, 객수 {got['customers']:,.0f}명{worked}")
            top = top or float(got["sales"])            # 가장 최근 해
    if row["예상매출"]:
        out.append(f"- 예상 매출 {_won(row['예상매출'])} (평균 오차 약 {sd.FORECAST_ERR}%), 여기에 필요한 근무 {row['필요_하한']:,.0f}~{row['필요_상한']:,.0f}시간, {row['필요인원_하한']:.0f}~{row['필요인원_상한']:.0f}명")
    out += past
    if top and row["예상매출"] and top > row["예상매출"] * 1.15 and (n := sa.need(model, d, top)):
        out.append(f"- 주의: 지난해 실적이 예측보다 {(top / row['예상매출'] - 1) * 100:.0f}% 높아요. 지난해만큼 팔리면 필요한 근무는 {ppl(n[0])}, 범위 {n[1]:,.0f}~{n[2]:,.0f}시간")
    rows = approved_shift.apply(sa._foh_rows())
    day = rows[(rows["date"] == d) & rows["종류"].isin(team_plan.WORK)].sort_values("원문")
    if day.empty:
        out.append("- 짜 둔 근무가 아직 없어요.")
    else:
        groups = {}
        for _, r in day.iterrows():
            groups.setdefault(dict(N.CODES).get(str(r["원문"])[:1], 0) + (0.5 if "S" in str(r["원문"])[:2] else 0), []).append(r["이름"])
        out.append(f"- 지금 짜 둔 홀 근무 {len(day)}명 {day['근무시간'].sum():,.0f}시간" + (" (ORDO 배치안, 확정 전)" if d > team_plan.data_end() else "") + (f", 판단 {row['판단']}" if row["판단"] in sa.STATUS else ""))
        out.append("- 출근 시각별: " + " / ".join(f"{int(h)}시{'30분' if h % 1 else ''} {len(v)}명({', '.join(v)})" for h, v in sorted(groups.items())))
    skip = store_db.unavailable(d) | team_plan.trainees()
    cand = [c for c in sa.candidates(d, per or 8.0, "", rows) if c.name not in skip][:5]
    if cand:
        out.append("- 그날 쉬는 사람 중 부르기 좋은 순서: " + " / ".join(f"{c.name}({c.kind}, 이번 주 {c.week_hours:g}시간" + (f", 추가 인건비 약 {c.extra_cost / 1e4:,.0f}만원" if c.extra_cost else "") + (f", {'·'.join(c.flags)}" if c.flags else "") + ")" for c in cand))
    wait = [r for r in store_db.requests(store_db.PENDING) if r["day"] == d]
    if wait:
        out.append("- 그날 대기 중인 신청: " + ", ".join(f"{r['name']} {r['kind']}" for r in wait))
    return Reply("\n".join(out), ["매출 예측", "지난해 매출", "근무 스케줄", "필요 근무시간 모델"], [("일자별 적정 인력", "hr-staffing"), ("스케줄표", "hr-schedule")])


def t_todo(q, ctx, a) -> Reply:
    todo = [p for p in a.get("plans") or [] if p.action]
    if not todo:
        return Reply("지금 결정할 일은 없어요.", ["에이전트 점검"])
    return Reply("지금은 이 순서로 처리하면 돼요.\n" + "\n".join(f"{i}. **{p.title}**: {p.why}" for i, p in enumerate(todo[:5], 1)), ["재고", "근무 신청", "채팅", "교육 진도"], [("에이전트 작업공간", "agent")])


def t_day_off(q, ctx, a) -> Reply:
    import staffing_agent as sa
    import team_plan
    who, d = find_person(q, _staff_names()), read_day(q, ctx.today)
    if not who or not d:
        return Reply("누가 며칠에 쉬는지 함께 적어 주세요. 예: 권민지 12/24 쉬어도 돼?", [])
    if d > sa._foh_rows()["date"].max():
        return Reply(f"{when(d)} 스케줄이 아직 없어 판단할 수 없어요.", ["근무 스케줄"])
    dec = sa.evaluate_request(who, d, "휴무", adjust=store_db.adjustments(), unavailable=store_db.unavailable(d) | team_plan.trainees())
    word = {"승인": "쉬어도 괜찮아요", "승인+연장": "쉴 수 있지만 다른 사람이 조금 연장해야 해요", "대체 후 승인": "대신할 사람이 있으면 가능해요", "보류": "어려워요", "변경 없음": "원래 근무가 없는 날이에요"}[dec.action]
    return Reply(f"{who}님 {when(d)}: **{word}.**\n\n{dec.reason}", ["근무 스케줄", "필요 근무시간 모델"], [("근무 신청 승인", "hr-swap")])


def t_labor_cost(q, ctx, a) -> Reply:
    import labor_data
    import sales_data as sd
    sm = labor_data.month_summary(sd.monthly(sd.last_date(), 12)).dropna(subset=["변동 인건비율(%)"])
    if sm.empty:
        return Reply("인건비 자료가 없어요.", ["인건비"])
    cur, avg = sm.iloc[-1], sm["변동 인건비율(%)"].mean()
    v = cur["변동 인건비율(%)"]
    return Reply(f"{cur['월']} 변동 인건비율은 **{v:.1f}%**예요. 최근 {len(sm)}개월 평균 {avg:.1f}%보다 {abs(v - avg):.1f}%p {'높아요' if v > avg else '낮아요'}.\n\nPT·PT리더 인건비만 들어간 값이에요. 정직원 급여 자료는 없어요.",
                 ["스케줄 기준 인건비", "POS 매출"], [("인건비율", "hr-labor")])


def t_requests(q, ctx, a) -> Reply:
    rows = store_db.requests(store_db.PENDING)
    if not rows:
        return Reply("기다리는 근무 신청이 없어요.", ["근무 신청"], [("근무 신청 승인", "hr-swap")])
    return Reply(f"기다리는 근무 신청이 **{len(rows)}건** 있어요.\n" + "\n".join(f"- {r['name']}님 {when(r['day'])} {r['kind']}" + (f": {r['note']}" if r["note"] else "") for r in rows), ["근무 신청"], [("근무 신청 승인", "hr-swap")])


def t_training(q, ctx, a) -> Reply:
    import guide as G
    import ops_agent
    b, rows = G.bank(), store_db.guide_all()
    who = find_person(q, rows)
    if not rows:
        return Reply("아직 교육을 시작한 직원이 없어요.", ["교육 진도"], [("교육 진도", "hr-guide")])
    out = []
    for n in ([who] if who else rows):
        s = G.summary(b, rows[n][0])
        weak = [b.concepts[c].title for c in ops_agent.weak_concepts(b, rows[n][0], store_db.answers(n))[:4]]
        out.append(f"- **{n}님** {s['진행']}" + (f", 한 번에 맞힌 비율 {s['1차 정답률'] * 100:.0f}%" if s["1차 정답률"] is not None else "") + (f". 약한 내용: {', '.join(weak)}" if weak else ""))
    return Reply("신입 교육 진도예요.\n" + "\n".join(out), ["교육 진도", "푼 문제 기록"], [("교육 진도", "hr-guide"), ("시험지 인쇄", "hr-exam")])


def t_manual(q, ctx, a) -> Reply:
    text, src = manual_answer(a.get("query") or q)
    if not text:
        return Reply("매뉴얼에서 맞는 내용을 찾지 못했어요. 낱말을 바꿔 다시 물어봐 주세요.", ["매뉴얼"])
    return Reply(text, [src], [("1:1 교육자료 만들기", "hr-training")])


def t_notice(q, ctx, a) -> Reply:
    text, src = notice_answer(q, ctx.today)
    return Reply(text or f"{N.DEADLINE}\n\n준비할 서류: {', '.join(N.PAPERS)}\n\n준비물: {', '.join(N.CLOTHES)}", [src or "고정 안내"])


TOOLS = {
    "todo": (t_todo, "지금 먼저 해야 할 일의 순서 (발주·신청·채팅·교육을 모아 본 것)"),
    "plan_day": (t_plan_day, "하루 인원을 어떻게 짤지: 예상 매출, 지난해 같은 날 실적, 필요 인원, 짜 둔 근무, 더 부를 수 있는 사람"),
    "stock_item": (t_stock_item, "특정 식자재 품목의 남은 재고, 떨어지는 날, 발주 추천과 이유"),
    "orders": (t_orders, "지금 발주해야 하는 품목 목록"),
    "stock": (t_stock, "전체 재고 상태와 먼저 떨어질 품목"),
    "supplier": (t_supplier, "거래처의 발주 요일과 리드타임"),
    "sales": (t_sales, "기간이나 날짜의 매출, 전주·전월 비교와 이유, 미래 날짜의 예상 매출"),
    "menu": (t_menu, "잘 팔리거나 안 팔리는 메뉴, 특정 메뉴의 판매량"),
    "schedule": (t_schedule, "누가 언제 근무하는지, 그날 근무 인원"),
    "staffing": (t_staffing, "근무 인원이 예상 매출에 비해 부족한지 여유로운지"),
    "day_off": (t_day_off, "특정 직원이 특정 날짜에 쉬어도 되는지 판단"),
    "labor_cost": (t_labor_cost, "인건비율"),
    "requests": (t_requests, "대기 중인 휴무·연차·단축 신청"),
    "training": (t_training, "신입 교육 진도와 약한 내용"),
    "manual": (t_manual, "서비스 매뉴얼 내용: 응대 멘트, 메뉴 설명, 세팅, 청소 방법"),
    "notice": (t_notice, "쉬는 시간, 근무 코드의 출근 시각, 준비 서류, 준비물, 스케줄 신청 마감"),
    "calendar": (t_calendar, "운영 일정과 휴무일"),
}


# ---------------- 매뉴얼·안내문에서 답 찾기 (직원 답장 초안도 같이 씀) ----------------
def run_tool(name: str, q: str, ctx: AgentContext, plans: list | None = None) -> Reply:
    if name not in TOOLS:
        return Reply(f"'{name}' 도구는 없어요. 쓸 수 있는 도구: {', '.join(TOOLS)}")
    try:
        return TOOLS[name][0](q, ctx, {"plans": plans})
    except Exception as e:          # 한 도구가 실패해도 나머지로 답한다
        return Reply(f"{TOOLS[name][1]} 자료를 읽지 못했어요. ({type(e).__name__})")


def notice_answer(q: str, today: date | None = None) -> tuple[str, str]:
    rest = N.break_answer(q, today or store_db.today_kst())
    if rest:
        return rest, "쉬는 시간 규칙"
    code = N.code_answer(q)
    if code:
        return code, "근무 코드 안내"
    if re.search(r"보건증|서류|통장|등본", q):
        return f"준비할 서류는 {', '.join(N.PAPERS)}이에요.", "첫 출근 안내"
    if re.search(r"준비물|챙|가져|입고|복장|바지|신발|양말|머리망|옷", q):
        return f"{', '.join(N.CLOTHES)}을 준비해 주세요. 첫 출근 날에는 10분 정도 일찍 와 주세요.", "첫 출근 안내"
    if re.search(r"신청", q) and re.search(r"언제|까지|마감|며칠", q):
        return N.DEADLINE + " 휴대폰 '신청' 탭에서 보낼 수 있어요.", "스케줄 공지"
    return "", ""


@lru_cache(maxsize=1)
def _guide_index():
    """교육 개념마다 제목·설명·문항을 한 덩어리로 묶은 검색 색인."""
    from types import SimpleNamespace
    import guide as G
    import training_agent as ta
    return ta.Index(SimpleNamespace(concept=c, title=c.title, roles=frozenset(), text=" ".join([c.explain, *c.label_items, *(f"{q.text} {q.answer}" for q in c.questions)]))
                    for c in G.bank().concepts.values())


def guide_answer(q: str) -> tuple[str, str]:
    """교육 문항의 개념 설명에서 찾는다 (매뉴얼 원문보다 짧고 바로 쓸 수 있는 문장)."""
    import training_agent as ta
    hits = [h for h in _guide_index().search(ta.content_query(_STOP.sub(" ", q)), k=1) if h[2] >= MIN_COVER]
    if not hits:
        return "", ""
    c = hits[0][0].concept
    return c.explain, f"교육 자료 '{c.title}'"


def label_answer(q: str) -> tuple[str, str]:
    """'무순 소비기한 며칠?' → 라벨 기준표."""
    import label_rules
    it = next((i for n, i in sorted(label_rules.items().items(), key=lambda x: -len(x[0])) if _base(n) in re.sub(r"\s", "", q).lower()), None)
    if it is None or not re.search(r"소비기한|유통기한|라벨|며칠|몇 시간|기한", q):
        return "", ""
    return f"{it.name}: {it.kind}에 표시하고, 기한은 {it.period}이에요.", "라벨 기준표"


def manual_answer(q: str) -> tuple[str, str]:
    text, src = label_answer(q)
    if not text:
        text, src = guide_answer(q)
    if text:
        return text, src
    import training_agent as ta
    hits = [h for h in ta.manual_index().search(ta.content_query(q), k=1) if h[2] >= MIN_COVER]
    if not hits:
        return "", ""
    c = hits[0][0]
    words = [w for w in ta._plain(ta.content_query(q)).split() if len(w) >= 2]
    lines = [x.strip(" #-*|") for x in c.text.splitlines() if x.strip(" #-*|")]
    lines.sort(key=lambda x: -sum(w in x or w[:-1] in x for w in words if len(w) > 2 or w in x))
    return "\n".join(f"- {x[:160]}" for x in lines[:4]), f"매뉴얼 {c.page} '{ta.topic_label(c.title)}'"


def staff_reply(name: str, text: str, today: date | None = None) -> tuple[str, str]:
    """직원 채팅에 보낼 답장 초안과 근거. 매장 자료에서 찾지 못하면 초안을 만들지 않는다."""
    rest = N.break_answer(text, today or store_db.today_kst())
    if rest:
        return rest, "쉬는 시간 규칙"
    if re.search(r"(출근|근무).*(어려|힘들|못)|못 (나가|갈)|결근", text):
        return "알려 줘서 고마워요. 휴대폰 '신청' 탭에서 날짜와 사유를 보내 주면, 대신 근무할 사람을 확인하고 바로 알려 줄게요.", "근무 신청 방법"
    if re.search(r"(휴무|연차|쉬[고면어]|쉴|빠지|못 나).*(싶|될까|되나|가능|돼요)", text):
        return f"휴대폰 '신청' 탭에서 날짜를 골라 보내 주시면 인원을 확인하고 바로 알려 드릴게요. {N.DEADLINE}", "근무 신청 방법"
    if re.fullmatch(r"[\s!~.ㅎㅋㅠ^]*(안녕하세[요여]|안녕하십니까|감사합니다|고맙습니다|네+|넵)[\s!~.ㅎㅋㅠ^]*", text):
        return ("안녕하세요! 궁금한 점이 있으면 편하게 남겨 주세요." if "안녕" in text else ""), "인사"
    ans, src = notice_answer(text)
    if not ans and _ASKS.search(text):            # 묻는 글일 때만 교육 자료에서 찾는다 ("네, 가능해요" 같은 대답에는 초안을 만들지 않음)
        ans, src = manual_answer(text)
        ans = ans.replace("- ", "") if ans else ""
    if ans:
        return ans, src
    return "", ""


# ---------------- 도구 고르기 ----------------
def choose(q: str, ctx: AgentContext) -> list[str]:
    """규칙으로 고른 도구 (최대 2개). 못 고르면 빈 목록."""
    from data import ITEMS
    h = lambda p: re.search(p, q) is not None
    out = []
    if N.code_answer(q) or h(r"보건증|서류|준비물|복장|신청.*(까지|마감)"):
        out.append("notice")
    if N.code_answer(q):
        return out
    if N.break_answer(q, ctx.today):
        return ["notice"]
    if h(r"뭐부터|무엇부터|할 일|우선순위|뭐 해야|급한 (일|거|것)"):
        return ["todo"]
    if h(r"(인원|인력|근무|스케줄|사람|몇 명).*(짜|어떻게|필요|넣|배치)") and read_day(q, ctx.today):
        return ["plan_day"]
    person = h(r"님|씨|누구|누가") or find_person(q, _staff_names())
    if h(r"쉬어도|쉬면|빠져도|빠지면|휴무.*(돼|되|가능|괜찮)") and person:
        return ["day_off"]
    if h(r"매뉴얼|멘트|응대|어떻게 (안내|말|설명|제공)|먹는 (법|순서)|세팅|버싱|행주|소비기한|라벨|인사"):
        return ["manual"]
    if h(r"인건비"):
        out.append("labor_cost")
    if h(r"(부족|여유|모자|적정).*(날|인원|인력|시간|사람)|(인원|인력|근무|사람).*(부족|여유|모자|적정|충분)"):
        out.append("staffing")
    elif h(r"근무|스케줄|출근|나오|몇 명|누가 일"):
        out.append("requests" if h(r"신청|대기") else "schedule")
    elif h(r"신청"):
        out.append("requests")
    if h(r"교육|신입|진도|모의고사"):
        out.append("training")
    if h(r"메뉴|잘 팔|안 팔|많이 팔|인기|팔렸|판매"):
        out.append("menu")
    elif h(r"매출|객수|객단가|손님"):
        out.append("sales")
    if h(r"거래처|리드타임|납기|배송|며칠 걸"):
        out.append("supplier")
    elif "menu" not in out and find_items(q, ITEMS):
        out.append("stock_item")
    elif h(r"발주|주문할|시켜야"):
        out.append("orders")
    elif h(r"재고|떨어지|소진"):
        out.append("stock")
    if not out and h(r"일정|휴무|쉬는 날|이벤트"):
        out.append("calendar")
    return list(dict.fromkeys(out))[:2]


def reply(q: str, ctx: AgentContext, plans: list | None = None) -> Reply:
    """AI 없이 낱말 규칙으로 답한다."""
    q = q.strip()
    if not q:
        return Reply("질문을 입력해 주세요.")
    tools = choose(q, ctx)
    if not tools:
        text, src = manual_answer(q)
        if text:
            return Reply(text, [src])
        return Reply("이 질문은 매장 자료에서 답을 찾지 못했어요. 이런 것을 물어볼 수 있어요.\n\n- 지난주 매출이 왜 줄었어?\n- 짜사이 언제 떨어져?\n- 크리스마스 인원 어떻게 짜지?\n- 샘플러 먹는 순서가 어떻게 돼?")
    parts = [run_tool(t, q, ctx, plans) for t in tools]
    return Reply("\n\n".join(p.text for p in parts), list(dict.fromkeys(u for p in parts for u in p.used)), list(dict.fromkeys(x for p in parts for x in p.links))[:3])
