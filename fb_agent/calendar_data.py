"""달력 일정 모델과 합성 로직 (Streamlit 비의존)."""
from dataclasses import dataclass
from uuid import uuid4
from datetime import date, timedelta

from errors import InvalidInputError
from models import StoreCalendar
from reorder import Recommendation
from unit_info import qty_for

# 분류 -> (라벨, 배지 색, 아이콘)
CATEGORIES = {     # 색은 쓰지 않고(회색) 아이콘으로 구분한다 — 색은 '문제'에만 (2026-12-12 디자인 기준)
    "event": ("매장 이벤트", "gray", ":material/celebration:"),
    "sales": ("매출 이슈", "gray", ":material/trending_up:"),
    "staff": ("인력 이슈", "gray", ":material/group:"),
    "order": ("발주·입고", "blue", ":material/local_shipping:"),
    "closed": ("휴무", "gray", ":material/event_busy:"),
}
MANUAL_CATEGORIES = ("event", "sales", "staff")  # 사용자가 직접 추가할 수 있는 분류
ORDER_STATUSES = ("URGENT", "ORDER_NOW", "ORDER_SOON")


@dataclass(frozen=True)
class Event:
    day: date
    title: str
    category: str
    detail: str = ""
    id: str = ""          # 수동 일정만 값이 있음 (삭제 가능)
    forecast: bool = False          # 모델이 예측한 일정 (실제 기록도, 지금 재고로 낸 추천도 아님)

    @property
    def deletable(self) -> bool:
        return bool(self.id)


def new_event(day: date, category: str, title: str, detail: str = "") -> Event:
    """사용자 입력 -> 수동 일정. 제목이 비었거나 분류가 잘못되면 InvalidInputError."""
    if category not in MANUAL_CATEGORIES:
        raise InvalidInputError(f"직접 추가할 수 없는 분류입니다: {category!r}")
    if not title or not title.strip():
        raise InvalidInputError("제목을 입력해 주세요.")
    return Event(day, title.strip(), category, (detail or "").strip(), id=uuid4().hex[:8])


@dataclass(frozen=True)
class Planned:
    """발주일 예측 한 건 (stock_sim.month_plan)."""
    order_date: date
    arrival_date: date
    item: str
    supplier: str
    qty: str          # 발주단위로 적은 수량


def merge_plan(plan: list[Planned], recs: list[Recommendation], today: date) -> list[Planned]:
    """달력에 보일 발주 예측만 남긴다. 지난 날은 그대로, 오늘 발주는 지금 재고로 낸 추천(recs)이 대신하고,
    앞으로의 발주는 추천이 이미 있는 품목이면 그 추천 물량이 들어온 뒤의 것만 남겨 같은 발주를 두 번 세지 않는다."""
    until: dict[str, date] = {}
    for r in recs:
        if r.status in ORDER_STATUSES and r.arrival_date:
            until[r.item] = r.arrival_date
    return [p for p in plan if p.order_date < today or (p.order_date > today and p.order_date > until.get(p.item, today))]


def planned_events(plan: list[Planned], start: date, end: date) -> list[Event]:
    """발주 예측을 날짜마다 발주 한 줄·입고 한 줄로 (품목이 하루 수십 개라 개수로 묶는다)."""
    out = []
    for kind, attr in (("발주", "order_date"), ("입고", "arrival_date")):
        days: dict[date, list[Planned]] = {}
        for p in plan:
            if start <= getattr(p, attr) <= end:
                days.setdefault(getattr(p, attr), []).append(p)
        for d, ps in days.items():
            by: dict[str, int] = {}
            for p in ps:
                by[p.supplier] = by.get(p.supplier, 0) + 1
            detail = ", ".join(f"{s} {n}개" for s, n in sorted(by.items(), key=lambda x: (-x[1], x[0])))
            out.append(Event(d, f"예상 {kind} {len(ps)}개 품목", "order", detail, forecast=True))
    return out


GROUP_LIMIT = 3          # 같은 업체·같은 날짜의 발주(입고)가 이 개수를 넘으면 한 줄로 묶음 (품목이 수백 개여도 달력이 읽히도록)
GROUP_NAMES = 5          # 묶은 일정의 상세에 이름을 보여줄 품목 수


def derived_events(recs: list[Recommendation], cal: StoreCalendar, start: date, end: date) -> list[Event]:
    """재고 추천(발주/입고)과 매장 휴무를 일정으로 변환. 같은 업체·같은 날짜의 일정이 많으면 한 줄로 묶는다."""
    groups: dict[tuple, list[Recommendation]] = {}
    for r in recs:
        if r.status not in ORDER_STATUSES:
            continue
        if r.order_date:
            groups.setdefault(("발주", r.order_date, r.supplier), []).append(r)
        if r.arrival_date:
            groups.setdefault(("입고", r.arrival_date, r.supplier), []).append(r)
    out = []
    for (kind, day, supplier), rs in groups.items():
        if len(rs) <= GROUP_LIMIT:
            for r in rs:
                out.append(Event(day, f"발주 {r.item} {qty_for(r.item, r.order_packs)}", "order", f"{r.supplier} · {r.message}") if kind == "발주"
                           else Event(day, f"입고 {r.item}", "order", f"{r.supplier} 입고 예정"))
        else:
            names = ", ".join(r.item for r in rs[:GROUP_NAMES]) + (f" 외 {len(rs) - GROUP_NAMES}개" if len(rs) > GROUP_NAMES else "")
            out.append(Event(day, f"{kind} {supplier} {len(rs)}개 품목", "order", f"{supplier} · {names}"))
    d = start
    while d <= end:
        if not cal.is_open(d):
            out.append(Event(d, "휴무", "closed"))
        d += timedelta(days=1)
    return [e for e in out if start <= e.day <= end]


def build_events(custom: list[Event], recs: list[Recommendation], cal: StoreCalendar,
                 start: date, end: date, plan: list[Planned] = ()) -> dict[date, list[Event]]:
    """기간 내 모든 일정 -> {날짜: [일정...]} (분류 순서대로 정렬). plan 은 merge_plan 을 거친 발주 예측."""
    order = list(CATEGORIES)
    by_day: dict[date, list[Event]] = {}
    for e in [*custom, *derived_events(recs, cal, start, end), *planned_events(plan, start, end)]:
        if start <= e.day <= end:
            by_day.setdefault(e.day, []).append(e)
    for evs in by_day.values():
        evs.sort(key=lambda e: (order.index(e.category) if e.category in order else 99, e.forecast, e.title))
    return by_day


# ---- 달력 셀 크기 추정 (실측값에서 보정한 상수) ----
CELL_GAP = 8          # 열 사이 간격(px)
CELL_PADDING = 36     # 셀 테두리·안쪽 여백
CHAR_PX = 12.5        # 캡션 한글 한 글자 폭
ROW_BASE = 80         # 날짜 버튼 + 여백
LINE_PX = 22
EVENT_GAP = 12
ROW_MIN, ROW_MAX = 100, 320


def cell_width(main_width: float) -> float:
    return (main_width - 6 * CELL_GAP) / 7


def chars_per_line(cell_w: float) -> int:
    return max(3, int((cell_w - CELL_PADDING) / CHAR_PX) - 1)   # -1: 앞의 색 점


def max_cell_events(cell_w: float) -> int:
    return 3 if cell_w >= 150 else 2


def visible_events(shown: list, limit: int) -> tuple[list, int]:
    """셀에 표시할 일정과 숨긴 개수. 넘치면 (limit-1)개 + '+N건'."""
    if len(shown) <= limit:
        return shown, 0
    return shown[:limit - 1], len(shown) - (limit - 1)


def row_height(days: list[tuple[list, int, bool]], cpl: int, extra: bool = False) -> int:
    """한 주(행)의 셀 높이. days = [(표시할 일정, 숨긴 개수, 휴무 여부), ...] 중 가장 큰 칸에 맞춤. extra: 매출 한 줄이 더 있다."""
    best = 0
    for kept, hidden, closed in days:
        lines = sum(max(1, -(-len(e.title) // cpl)) for e in kept) + (1 if hidden else 0) + (1 if closed else 0)
        best = max(best, ROW_BASE + lines * LINE_PX + len(kept) * EVENT_GAP if lines else ROW_MIN)
    return max(ROW_MIN, min(ROW_MAX, best)) + (LINE_PX + EVENT_GAP if extra else 0)
