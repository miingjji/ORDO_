"""직원 휴대폰의 '오늘의 3문제' (Streamlit 비의존): 에이전트가 보낸 복습을 먼저, 남는 자리는 배운 내용에서 날마다 다르게 고른다."""
from __future__ import annotations

import random
from datetime import date, datetime, timedelta

import guide as G
import store_db

N = 3


def now_day() -> date:
    return datetime.now(store_db.KST).date()


def solved(answers: list[dict], day: date) -> list[dict]:
    return [a for a in answers if a["mode"] == "daily" and a["at"][:10] == f"{day:%Y-%m-%d}"][:N]


def streak(answers: list[dict], day: date) -> int:
    """3문제를 다 푼 날이 며칠 이어졌나. 오늘 아직 안 풀었으면 어제까지 이어진 날수."""
    days = {}
    for a in answers:
        if a["mode"] == "daily":
            days[a["at"][:10]] = days.get(a["at"][:10], 0) + 1
    full = lambda d: days.get(f"{d:%Y-%m-%d}", 0) >= N
    d, n = day if full(day) else day - timedelta(days=1), 0
    while full(d):
        n, d = n + 1, d - timedelta(days=1)
    return n


def next_question(b: G.Bank, name: str, state: dict | None, answers: list[dict], day: date) -> tuple[G.Concept, G.Question, bool] | None:
    """다음에 풀 (개념, 문항, 복습인지). 오늘 몫을 다 풀었으면 None."""
    done = solved(answers, day)
    if len(done) >= N:
        return None
    used = {a["qid"].split("#")[0] for a in done}
    rnd = random.Random(f"{name}{day}")
    review = [c for a in store_db.assignments(name, open_only=True) for c in a["cids"] if c not in a["solved"]]
    learned = [c for c, s in (state or {}).get("status", {}).items() if s in G.PASSED]
    rnd.shuffle(learned)
    first = [c for c in b.stages[0].concepts]
    rnd.shuffle(first)
    cid = next((c for c in [*review, *learned, *first] if c in b.concepts and c not in used), None)
    if cid is None:
        return None
    qs = b.concepts[cid].questions
    last = next((a["qid"] for a in reversed(answers) if a["qid"].split("#")[0] == cid), None)      # 바로 전에 푼 문항과 다른 문항으로
    pool = [q for q in qs if q.qid != last] or list(qs)
    return b.concepts[cid], rnd.choice(pool), cid in review


def record(name: str, q: G.Question, correct: bool) -> None:
    store_db.log_answer(name, q.qid, "daily", correct)
    cid = q.qid.split("#")[0]
    for a in store_db.assignments(name, open_only=True):
        if cid in a["cids"]:
            store_db.solve_assignment(a["id"], cid, correct)
