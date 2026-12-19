"""소식(게시판) = 관리자가 올린 공지(store_db.notices) + 주마다 자동으로 올라오는 홀 근무 스케줄 글.

매장은 스케줄을 1주일 단위로 올린다. 스케줄 글은 저장하지 않고 실제 스케줄 자료와 ORDO 배치안(team_plan)에서
주(월~일)마다 매번 만든다. 새 스케줄이 들어오면 글이 저절로 늘고, 지어낸 게시 시각은 쓰지 않는다.
"""
from __future__ import annotations

from datetime import date, timedelta

import notice_text
import store_db

SHOW_WEEKS = 6           # 최근 몇 주 스케줄 글을 보여 줄지
DOW = "월화수목금토일"


def monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def week_label(ws: date) -> str:
    we = ws + timedelta(days=6)
    return f"{ws:%m/%d}({DOW[0]}) ~ {we:%m/%d}({DOW[6]})"


def schedule_notices(today: date | None = None) -> list[dict]:
    try:
        import staffing_agent as sa
        import team_plan
        from state import get_today
        rows = sa._foh_rows("FOH")
    except Exception:            # 스케줄 자료가 없으면 관리자 공지만
        return []
    if rows.empty:
        return []
    today = today or get_today()
    last = monday(rows["date"].max())
    upto = min(last, monday(today) + timedelta(weeks=1))         # 다음 주까지만 '올라온' 것으로 본다
    out = []
    ws = upto
    work = list(team_plan.WORK) + [team_plan.TRAINING]
    while len(out) < SHOW_WEEKS and ws >= monday(rows["date"].min()):
        wk = rows[(rows["date"] >= ws) & (rows["date"] <= ws + timedelta(days=6))]
        on = wk[wk["종류"].isin(work)]
        if len(on):
            draft = bool(wk["초안"].astype(bool).any())
            out.append({"id": f"week-{ws:%Y%m%d}", "kind": "schedule", "ws": ws, "draft": draft, "pinned": 0,
                        "title": f"{week_label(ws)} 스케줄",
                        "body": ("이번 주 스케줄 공지드립니다." if ws == monday(today) else "다음 주 스케줄 공지드립니다." if ws > today else "스케줄 공지드립니다.")
                                + (f"\n{notice_text.WEEKLY.splitlines()[1]}" if ws >= monday(today) else ""),
                        "author": store_db.MANAGER, "created_at": "스케줄 자료", "sort": f"{ws:%Y-%m-%d}"})
        ws -= timedelta(weeks=1)
    return out


def all_notices(limit: int = 30) -> list[dict]:
    """고정 공지 먼저, 그다음 최근 것부터 (관리자 공지는 올린 시각, 스케줄 글은 그 주 월요일 기준)."""
    own = [{**n, "kind": "notice", "sort": n["created_at"]} for n in store_db.notices(limit)]
    items = own + schedule_notices()
    pinned = [n for n in items if n["pinned"]]
    rest = sorted([n for n in items if not n["pinned"]], key=lambda n: n["sort"], reverse=True)
    return (pinned + rest)[:limit]
