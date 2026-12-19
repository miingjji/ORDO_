"""ORDO 운영 에이전트 (Streamlit 비의존).

정해 둔 목표마다 같은 순서로 움직인다.
  살펴보기(observe) → 선택지 비교 → 하나 고르기(decide) → 실행(act) → 결과 확인(verify) → 기록(log)

무엇을 할지는 아래 코드 규칙이 매장 자료를 보고 고른다. 되돌릴 수 있고 매장 밖으로 나가지 않는 일(복습 문제 고르기, 거절당했을 때
이미 승인받은 다음 후보에게 묻기)은 스스로 하고, 발주·근무 확정·답장 보내기는 관리자가 승인해야 한다.

대체 근무는 한 번에 끝나지 않는 일이라 상태를 저장한다 (store_db.agent_tasks).
  asking(물어보는 중) → accepted(수락, 관리자 확정 대기) → done
                      → 거절·3시간 무응답이면 다음 후보 → 후보가 없으면 exhausted
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import store_db
from text_ko import josa, short

DOW = "월화수목금토일"
GOALS = {"stock": "재고가 떨어지지 않게", "staff": "근무에 빈자리가 없게", "talk": "직원 연락을 놓치지 않게",
         "edu": "신입이 혼자 설 수 있게", "sales": "매출 변화를 먼저 알아채게"}
ICONS = {"stock": "inventory_2", "staff": "groups", "talk": "forum", "edu": "school", "sales": "monitoring"}
ACT_STATUS = ("URGENT", "ORDER_NOW")
MAX_ASK = 3                      # 승인 한 번으로 물어볼 수 있는 후보 수
NO_REPLY = timedelta(hours=3)    # 이만큼 답이 없으면 다음 후보에게도 묻는다
REVIEW_PICK = 3                  # 한 번에 보내는 복습 문제 수
AGENT = "ORDO"


@dataclass
class Option:
    name: str
    why: str
    picked: bool = False


@dataclass
class Plan:
    key: str
    goal: str
    title: str
    why: str                                       # 고른 이유 한 문장
    seen: list[str] = field(default_factory=list)      # 살펴본 값
    options: list[Option] = field(default_factory=list)
    steps: list[str] = field(default_factory=list)     # 승인하면 하는 일
    action: str = ""                               # 승인 버튼 글자. 없으면 알려 주기만 하는 일
    leaf: str = ""                                 # 직접 살펴볼 화면
    urgent: bool = False
    auto: bool = False                             # 에이전트가 이미 스스로 한 일
    payload: dict = field(default_factory=dict)


def when(d: date) -> str:
    return f"{d:%m/%d}({DOW[d.weekday()]})"


# ---------------- 재고 ----------------
def covered_items(requests: list[dict], orders: list[dict]) -> set[str]:
    """이미 청구했거나 발주해서 입고를 기다리는 품목."""
    return {r["품목"] for r in requests if r["상태"] == "청구"} | {p["품목"] for p in orders if p["상태"] != "입고완료"}


def _stock_why(r, late: bool) -> str:
    if not r.stockout_date or not r.arrival_date:
        return "떨어지는 날이나 입고일을 계산할 수 없어 직접 확인이 필요해요."
    head = f"{josa(short(r.item), '이가')} {when(r.stockout_date)}에 떨어지는데, "
    return head + (f"오늘 발주해도 {when(r.arrival_date)}에 들어와 긴급배송이 필요해요." if late else f"오늘 발주하면 {when(r.arrival_date)}에 들어와 미리 채울 수 있어요.")


def plan_stock(today: date, recs: list, requests: list[dict], orders: list[dict], qty=lambda item, n: f"{n:g}팩") -> list[Plan]:
    """거래처마다 오늘 할 일을 하나로 묶는다. 발주 → 입고 → 소진 순서를 비교해 오늘 발주 / 긴급배송까지 / 기다리기 중에 고른다."""
    covered = covered_items(requests, orders)
    todo = [r for r in recs if r.status in ACT_STATUS and r.item not in covered]
    by: dict[str, list] = {}
    for r in todo:
        by.setdefault(r.supplier, []).append(r)
    out = []
    for sup, rs in by.items():
        rs.sort(key=lambda r: (r.stockout_date or date.max, r.item))
        late = [r for r in rs if r.status == "URGENT"]
        first = rs[0]
        arrive = min((r.arrival_date for r in rs if r.arrival_date), default=None)
        seen = [f"{r.item}: 남은 재고 {r.days_left:.1f}일분, {when(r.stockout_date)} 소진 → 오늘 발주하면 {when(r.arrival_date)} 입고"
                for r in rs[:4] if r.days_left is not None and r.stockout_date and r.arrival_date]
        if len(rs) > 4:
            seen.append(f"그 밖에 {len(rs) - 4}개 품목")
        options = [Option("오늘 발주", "입고되는 날까지 재고가 버텨요." if not late else f"{len(late)}개는 입고 전에 떨어질 수 있어요.", not late),
                   Option("오늘 발주하고 긴급배송도 요청", "떨어지는 날과 입고일이 같거나 더 늦어요." if late else "지금은 일반 배송으로 충분해요.", bool(late)),
                   Option("다음 발주일까지 기다리기", f"{josa(short(first.item), '이가')} {when(first.stockout_date)}에 떨어져서 안 돼요." if first.stockout_date else "발주 기한이 오늘이에요.")]
        steps = [f"구매청구 {len(rs)}건을 만들고 발주서로 전환", "입고 예정일에 맞춰 '입고 처리'에 올리기"]
        if late:
            steps.append("거래처에 보낼 긴급배송 요청 문구 준비")
        out.append(Plan(f"stock-{sup}-{today}", "stock", f"{sup} {len(rs)}개 품목, 오늘 발주해요",
                        _stock_why(first, bool(late)),
                        seen, options, steps, f"{len(rs)}건 발주하기", "po-auto", bool(late),
                        payload={"supplier": sup, "late": [r.item for r in late],
                                 "items": [{"item": r.item, "packs": r.order_packs, "qty": qty(r.item, r.order_packs), "arrival": r.arrival_date} for r in rs]}))
    return sorted(out, key=lambda p: (not p.urgent, -len(p.payload["items"])))


def order_message(plan: Plan, store: str = "딘타이펑 수원점") -> str:
    """거래처에 그대로 붙여 보낼 발주 문구."""
    late = set(plan.payload["late"])
    lines = [f"안녕하세요, {store}입니다. 아래 품목 발주드립니다.", ""]
    lines += [f"- {i['item']} {i['qty']}" + (" (급함)" if i["item"] in late else "") for i in plan.payload["items"]]
    if late:
        lines += ["", "'급함' 표시 품목은 재고가 곧 떨어져 가능한 가장 빠른 배송을 부탁드립니다."]
    return "\n".join(lines)


# ---------------- 근무 ----------------
PICK = {"승인": "그대로 승인", "승인+연장": "승인하고 근무 연장", "대체 후 승인": "대체 근무자를 구한 뒤 승인", "보류": "다른 날로 조정 요청"}


def plan_request(r: dict, dec, today: date, busy: set[str] = frozenset()) -> Plan:
    """근무 신청 한 건. dec = staffing_agent.evaluate_request 결과."""
    what = f"{r['name']}님 {when(r['day'])} {r['kind']}" + (f" {r['cut_hours']:g}시간" if r["kind"] == "단축" else "")
    key = f"req-{r['id']}"
    if dec is None:
        return Plan(key, "staff", f"{what} 신청", "필요 근무시간을 계산할 수 없는 부서·날짜라 직접 판단해 주세요.", leaf="hr-swap", payload={"request": r["id"]})
    if dec.action == "변경 없음":
        return Plan(key, "staff", f"{what} 신청, 그날 근무가 없어요", dec.reason, [dec.reason], steps=["신청을 승인 처리"], action="확인 처리", leaf="hr-swap",
                    payload={"request": r["id"], "mode": "approve"})
    seen = [f"그날 홀 근무 {dec.before:,.0f}시간 → 빠지면 {dec.after:,.0f}시간" if dec.before is not None and dec.after is not None else dec.reason]
    if dec.rng:
        seen.append(f"예상 매출로 본 필요 근무시간 {dec.rng[1]:,.0f}~{dec.rng[2]:,.0f}시간")
    if r["note"]:
        seen.append(f"사유: {r['note']}")
    clean = [c for c in dec.candidates if not c.flags and c.name not in busy]
    if dec.candidates:
        seen.append(f"그날 쉬는 사람 {len(dec.candidates)}명 중 주휴·연장·연속 근무 문제가 없는 사람 {len(clean)}명")
    short = bool(dec.rng and dec.after is not None and dec.after < dec.rng[1])
    why = {"승인": "빠져도 필요한 근무시간이 남아요." if not short else "홀 인원에 들어가지 않는 근무라 비어도 괜찮아요.",
           "승인+연장": "모자란 시간이 적어 남은 사람이 조금씩 나눌 수 있어요." if dec.action == "승인+연장" else "연장으로 메울 크기가 아니에요.",
           "대체 후 승인": f"{clean[0].name}님이 문제 없이 들어올 수 있어요." if clean else "문제 없이 들어올 사람이 없어요.",
           "보류": "메울 방법이 없을 때만 골라요." if dec.action != "보류" else "메울 사람이 없어요."}
    if dec.action != "승인" and short:
        why["승인"] = f"필요 범위보다 {dec.rng[1] - dec.after:,.1f}시간 모자라게 돼요."
    action = dec.action if not (dec.action == "대체 후 승인" and not clean) else "보류"
    options = [Option(PICK[k], why[k], k == action) for k in PICK]
    names = [c.name for c in clean[:MAX_ASK]]
    if action == "대체 후 승인":
        steps = [f"{names[0]}님에게 채팅으로 근무 가능한지 묻기", *([f"거절하면 {', '.join(names[1:])}님 순서로 이어서 묻기"] if names[1:] else []),
                 "수락하면 확정해도 되는지 다시 알리기"]
        label, mode = f"{names[0]}님에게 물어보기", "ask"
    elif action == "보류":
        steps, label, mode = ["신청을 반려하고, 이유와 함께 다른 날을 골라 달라고 답장"], "조정 요청 보내기", "reject"
    else:
        steps, label, mode = ["신청을 승인하고 본인에게 알리기"] + (["그날 근무자 연장은 스케줄표에서 조정"] if action == "승인+연장" else []), "승인", "approve"
    title = {"approve": f"{what}, 승인해도 돼요", "ask": f"{what}, 대신할 사람이 필요해요", "reject": f"{what}, 다른 날로 조정해요"}[mode]
    return Plan(key, "staff", title, dec.reason, seen, options, steps, label, "hr-swap", (r["day"] - today).days <= 3,
                payload={"request": r["id"], "mode": mode, "ask": names, "shift": dec.shift, "day": r["day"].isoformat(), "who": r["name"], "dec": dec})


def ask_text(name: str, day: date, shift: str) -> str:
    from labor import SHIFT_RX, START
    m = SHIFT_RX.match(shift.strip().upper())
    hours = ""
    if m:
        a, b = START[m.group(1)] + (0.5 if m.group(2) else 0), float(m.group(3) or 20.5)
        hours = " ({}~{})".format(*(f"{int(h)}:{'30' if h % 1 else '00'}" for h in (a, b)))
    return f"{name}님, {when(day)}에 {shift}{hours} 근무가 비었어요. 나와 주실 수 있을까요?"


def start_cover(plan: Plan) -> str:
    """승인받은 대체 근무 구하기를 시작한다. 처음 물어본 사람 이름."""
    p = plan.payload
    data = {"request": p["request"], "who": p["who"], "day": p["day"], "shift": p["shift"], "queue": list(p["ask"]), "asked": []}
    return _ask_next(f"cover-{p['request']}", data)


def _ask_next(key: str, data: dict) -> str:
    if not data["queue"]:
        store_db.save_task(key, "exhausted", data)
        store_db.log("staff", "다시 정하기", f"{data['who']}님 {when(date.fromisoformat(data['day']))} 자리: 물어본 사람이 모두 어렵다고 해서 조정 요청으로 바꿨어요.")
        return ""
    name = data["queue"].pop(0)
    mid = store_db.post(AGENT, ask_text(name, date.fromisoformat(data["day"]), data["shift"]), kind="ask", room=name, side=store_db.ADMIN)
    data["asked"].append({"name": name, "msg": mid, "at": datetime.now(store_db.KST).strftime("%Y-%m-%d %H:%M"), "answer": ""})
    store_db.save_task(key, "asking", data)
    store_db.log("staff", "실행", f"{name}님에게 {when(date.fromisoformat(data['day']))} 근무가 가능한지 물었어요.")
    return name


_NO = re.compile(r"안\s?[돼되될]|어려|힘들|못|불가|죄송|안\s?나|아니")
_YES = re.compile(r"가능|네|넵|넹|[돼되]요|됩니다|할게|할께|갈게|나갈|좋아|오케이|ㅇㅋ|ok", re.I)


def read_answer(text: str) -> str:
    """'' = 아직 모르겠음."""
    return "거절" if _NO.search(text) else "수락" if _YES.search(text) else ""


def follow_up(now: datetime | None = None) -> list[str]:
    """진행 중인 대체 근무를 살펴 다음 행동을 고른다. 새로 일어난 일을 글로 돌려준다."""
    now = now or datetime.now(store_db.KST)
    events = []
    for t in store_db.tasks("asking"):
        d = t["data"]
        req = next((r for r in store_db.requests() if r["id"] == d["request"]), None)
        last = d["asked"][-1]
        if req is None or req["status"] != store_db.PENDING:
            store_db.save_task(t["key"], "done", d)
            store_db.post(AGENT, "근무 자리가 정리돼서 앞서 여쭌 근무는 나오지 않으셔도 돼요. 감사합니다.", room=last["name"], side=store_db.ADMIN)
            store_db.log("staff", "결과 확인", f"{d['who']}님 신청이 먼저 처리돼 대체 구하기를 멈췄어요.")
            continue
        replies = [m for m in store_db.chat(200, last["name"]) if m["id"] > last["msg"] and m["side"] == store_db.STAFF and m["kind"] == "msg"]
        ans = next((a for a in (read_answer(m["body"]) for m in replies) if a), "")
        day = when(date.fromisoformat(d["day"]))
        if ans == "수락":
            last["answer"] = ans
            store_db.save_task(t["key"], "accepted", d)
            events.append(f"{last['name']}님이 {day} 근무를 수락했어요. 확정만 남았어요.")
        else:
            silent = not replies and now - datetime.fromisoformat(last["at"]).replace(tzinfo=store_db.KST) > NO_REPLY
            if not ans and not silent:
                continue
            last["answer"] = ans or "무응답"
            nxt = _ask_next(t["key"], d)
            events.append(f"{last['name']}님이 {'어렵다고 해서' if ans else '3시간 동안 답이 없어서'} " + (f"{nxt}님에게 물었어요." if nxt else "더 물어볼 사람이 없어요."))
        store_db.log("staff", "결과 확인", events[-1])
    return events


def plan_covers() -> list[Plan]:
    """대체 근무 구하기의 지금 상태를 일감으로."""
    out = []
    for t in store_db.tasks():
        d = t["data"]
        if t["state"] == "done" or not any(r["id"] == d["request"] and r["status"] == store_db.PENDING for r in store_db.requests()):
            continue
        day, last = when(date.fromisoformat(d["day"])), d["asked"][-1]["name"]
        seen = [f"{a['name']}님: {a['answer'] or '답을 기다리는 중'} ({a['at'][5:]} 질문)" for a in d["asked"]]
        base = dict(leaf="hr-band", payload={"request": d["request"], "task": t["key"], "data": d})
        if t["state"] == "accepted":
            p = Plan(t["key"], "staff", f"{last}님이 {day} 근무를 수락했어요", f"확정하면 {d['who']}님 신청이 승인되고 두 사람에게 알려요.", seen,
                     steps=[f"{d['who']}님 신청 승인", f"대체 근무자 {last}님으로 기록", "두 사람에게 확정 알림"], action="확정", urgent=True, **base)
            p.payload["mode"] = "cover"
        elif t["state"] == "asking":
            p = Plan(t["key"], "staff", f"{last}님의 답을 기다리고 있어요", f"{d['who']}님 {day} 자리예요. 거절하거나 3시간 동안 답이 없으면 "
                     + (f"{d['queue'][0]}님에게 물어요." if d["queue"] else "조정 요청으로 바꿔요."), seen, auto=True, **base)
        else:
            p = Plan(t["key"], "staff", f"{d['who']}님 {day} 자리를 대신할 사람이 없어요", "물어본 사람이 모두 어렵다고 했어요. 다른 날로 조정하는 편이 안전해요.", seen,
                     steps=["신청을 반려하고, 이유와 함께 다른 날을 골라 달라고 답장"], action="조정 요청 보내기", urgent=True, **base)
            p.payload["mode"] = "reject"
        out.append(p)
    return out


def approve_staff(plan: Plan, by: str) -> str:
    """관리자가 승인한 근무 일감을 실행한다. 화면에 보여 줄 결과."""
    import staffing_agent as sa
    p, mode = plan.payload, plan.payload.get("mode")
    if mode == "ask":
        name = start_cover(plan)
        return f"{name}님에게 물었어요. 답이 오면 알려 드릴게요." if name else "물어볼 사람이 없어요."
    if mode == "cover":
        d = p["data"]
        last = d["asked"][-1]["name"]
        if not store_db.decide(p["request"], True, by, "대체 후 승인", last, 0.0):
            return "이미 처리된 신청이에요."
        store_db.save_task(p["task"], "done", d)
        store_db.post(AGENT, f"{last}님, {when(date.fromisoformat(d['day']))} {d['shift']} 근무로 확정됐어요. 고맙습니다!", room=last, side=store_db.ADMIN)
        store_db.log("staff", "실행", f"{d['who']}님 신청을 승인하고 {last}님을 대체 근무자로 확정했어요.")
        return f"{last}님으로 확정했어요."
    dec = p.get("dec")
    ok = mode == "approve"
    if not store_db.decide(p["request"], ok, by, dec.action if dec else "", "", sa.delta_if(dec) if dec and ok else 0.0):
        return "이미 처리된 신청이에요."
    if mode == "reject":
        r = next(x for x in store_db.requests() if x["id"] == p["request"])
        store_db.post(store_db.MANAGER, f"{when(r['day'])}에는 대신 근무할 사람을 찾지 못해 어려워요. 다른 날을 골라 다시 신청해 주시겠어요?", room=r["name"], side=store_db.ADMIN)
        if p.get("task"):
            store_db.save_task(p["task"], "done", p["data"])
    store_db.log("staff", "실행", f"{plan.title}: {'승인' if ok else '조정 요청'} 처리했어요.")
    return "승인했어요." if ok else "조정 요청을 보냈어요."


def plan_shortage(today: date, month) -> list[Plan]:
    """앞으로 7일 중 예상 매출에 비해 근무시간이 모자란 날. month = staffing_agent.month_plan 표."""
    if month is None or month.empty:
        return []
    m = month[(month["날짜"] > today) & (month["날짜"] <= today + timedelta(days=7)) & (month["판단"] == "부족")]
    return [Plan(f"short-{r['날짜']}", "staff", f"{when(r['날짜'])} 근무가 {r['필요_하한'] - r['스케줄시간']:,.0f}시간 모자라요",
                 "예상 매출로 본 필요 근무시간보다 적게 짜여 있어요.",
                 [f"짜 둔 근무 {r['스케줄시간']:,.0f}시간", f"필요 근무시간 {r['필요_하한']:,.0f}~{r['필요_상한']:,.0f}시간", f"예상 매출 {r['예상매출'] / 1e4:,.0f}만원"],
                 leaf="hr-staffing") for _, r in m.iterrows()]


# ---------------- 교육 ----------------
def weak_concepts(bank, state: dict | None, answers: list[dict]) -> list[str]:
    """지금 약한 개념: 복습·미통과 표시가 먼저, 그다음 마지막 답이 틀린 개념 (최근 것부터)."""
    if not state:
        return []
    import guide as G
    marked = [c for c, s in state["status"].items() if s in (G.NEEDS_REVIEW, G.FAILED)]
    last = {}
    for a in answers:
        last.pop(a["qid"].split("#")[0], None)
        last[a["qid"].split("#")[0]] = a["correct"]
    missed = [c for c, ok in reversed(last.items()) if not ok]
    once = [c for c, ok in state["first_try"].items() if not ok]           # 처음에 틀렸다가 나중에 맞힌 것도 한 번 더
    return [c for c in dict.fromkeys(marked + missed + once) if c in bank.concepts and state["seen"].get(c)]


def run_edu(today: date, bank) -> list[Plan]:
    """직원마다 학습 기록을 보고 복습을 보낼지 정한다. 복습 보내기는 승인 없이 스스로 한다."""
    out = []
    for name, (state, at) in store_db.guide_all().items():
        opened = store_db.assignments(name, open_only=True)
        done = [a for a in store_db.assignments(name) if a["done_at"]]
        if opened:
            a = opened[0]
            names = [bank.concepts[c].title for c in a["cids"] if c in bank.concepts]
            out.append(Plan(f"edu-{a['id']}", "edu", f"{name}님이 복습 {len(a['cids'])}문제 중 {len(a['solved'])}문제를 풀었어요", a["reason"],
                            [", ".join(names)], leaf="hr-guide", auto=True, payload={"name": name}))
            continue
        served = {c for a in done for c, ok in a["solved"].items() if ok}
        weak = [c for c in weak_concepts(bank, state, store_db.answers(name)) if c not in served]
        idle = (today - date.fromisoformat(at[:10])).days if at else None
        if weak:
            pick = weak[:REVIEW_PICK]
            titles = [bank.concepts[c].title for c in pick]
            reason = f"전에 틀렸던 {josa(', '.join(titles), '을를')} 다시 확인해요."
            aid = store_db.assign(name, pick, reason)
            store_db.log("edu", "실행", f"{name}님 휴대폰에 복습 {len(pick)}문제를 보냈어요: {', '.join(titles)}")
            out.append(Plan(f"edu-{aid}", "edu", f"{name}님에게 복습 {len(pick)}문제를 보냈어요", reason, [f"틀린 적이 있는 내용 {len(weak)}개", f"마지막 학습 {at}"],
                            [Option("약한 내용만 복습", "이미 맞힌 내용을 다시 풀 필요가 없어요.", True), Option("처음부터 다시", f"틀린 내용이 {len(weak)}개뿐이라 과해요."),
                             Option("그대로 두기", "틀린 내용이 남아 있어요.")], leaf="hr-guide", auto=True, payload={"name": name}))
        elif state["mode"] != "done" and idle is not None and idle >= 3:
            out.append(Plan(f"edu-idle-{name}-{today}", "edu", f"{name}님이 {idle}일째 교육을 쉬고 있어요", "이어서 할 수 있게 짧은 안내를 보내는 편이 좋아요.", [f"마지막 학습 {at}"],
                            steps=["채팅으로 이어서 배우자는 안내 보내기"], action="안내 보내기", leaf="hr-guide",
                            payload={"name": name, "reply": f"{name}님, 교육이 {idle}일째 멈춰 있어요. 하루 5분이면 충분하니 '교육' 탭에서 이어서 해 보세요!"}))
    return out


def verify_edu(bank) -> None:
    """끝난 복습의 결과를 기록한다."""
    for a in store_db.assignments():
        if a["done_at"]:
            ok = sum(a["solved"].values())
            miss = [bank.concepts[c].title for c, v in a["solved"].items() if not v and c in bank.concepts]
            body = f"{a['name']}님 복습 {a['id']}회차: {len(a['cids'])}문제 중 {ok}문제를 맞혔어요." + (f" {josa(', '.join(miss), '은는')} 다시 보낼게요." if miss else " 약한 내용이 줄었어요.")
            if all(x["body"] != body for x in store_db.logs(200)):
                store_db.log("edu", "결과 확인", body)


# ---------------- 연락 ----------------
def plan_talk(draft) -> list[Plan]:
    """마지막 글이 직원의 말인 방마다 답장 초안. draft(방 이름, 글) → (답장, 근거)."""
    asking = {t["data"]["asked"][-1]["name"] for t in store_db.tasks("asking")}
    out = []
    for r in store_db.rooms():
        if r["side"] != store_db.STAFF or r["kind"] != "msg" or r["room"] in asking:
            continue
        msgs = store_db.chat(30, r["room"])
        tail = []
        for m in reversed(msgs):
            if m["side"] != store_db.STAFF:
                break
            if m["kind"] == "msg":
                tail.append(m["body"])
        text = " ".join(reversed(tail))
        reply, basis = draft(r["room"], text)
        if not reply and "?" not in text and (read_answer(text) or len(text) <= 12):      # "네, 가능해요" · "감사합니다" 처럼 답이 필요 없는 글
            continue
        out.append(Plan(f"talk-{r['room']}-{r['last_id']}", "talk", f"{r['room']}님이 답을 기다려요", f"“{text[:60]}{'…' if len(text) > 60 else ''}”",
                        [f"{r['created_at'][5:]}에 온 글", f"근거: {basis}" if basis else "매장 자료에서 근거를 찾지 못했어요"], steps=["아래 답장을 채팅으로 보내기"] if reply else [],
                        action="답장 보내기" if reply else "", leaf="hr-band", payload={"room": r["room"], "reply": reply, "demo": r["demo"]}))
    return out


# ---------------- 매출 ----------------
def plan_sales(cur, prev, label: str) -> list[Plan]:
    """최근 7일과 그 전 7일의 차이를 객수·객단가로 나눠 원인을 고른다. cur·prev = sales_data.daily 표."""
    if cur.empty or prev.empty or not prev["sales"].sum() or not prev["customers"].sum():
        return []
    s1, s0, c1, c0 = float(cur["sales"].sum()), float(prev["sales"].sum()), float(cur["customers"].sum()), float(prev["customers"].sum())
    t1, t0 = s1 / c1, s0 / c0
    by_guest, by_ticket = (c1 - c0) * t0, (t1 - t0) * c1        # 두 몫을 더하면 매출 차이와 같다
    change = (s1 - s0) / s0 * 100
    guest = abs(by_guest) >= abs(by_ticket)
    a, b = cur.assign(w=cur["date"].dt.weekday).groupby("w")["sales"].sum(), prev.assign(w=prev["date"].dt.weekday).groupby("w")["sales"].sum()
    gap = (a - b).dropna()
    day = (gap.idxmin() if s1 < s0 else gap.idxmax()) if len(gap) else None
    man = lambda v: f"{v / 1e4:+,.0f}만원"
    up = s1 >= s0
    return [Plan(f"sales-{label}", "sales", f"주간 매출이 {abs(change):.1f}% {'늘었어요' if up else '줄었어요'}",
                 f"{'객수' if guest else '객단가'} 변화가 더 큰 이유예요." + (f" {DOW[day]}요일 차이가 {man(gap[day])}으로 가장 커요." if day is not None else ""),
                 [f"기간 {label}, 전주와 비교", f"객수 {c0:,.0f} → {c1:,.0f}명 (매출 {man(by_guest)})", f"객단가 {t0:,.0f} → {t1:,.0f}원 (매출 {man(by_ticket)})"],
                 [Option("객수부터 보기", f"매출 {man(by_guest)} 몫", guest), Option("객단가부터 보기", f"매출 {man(by_ticket)} 몫", not guest)],
                 leaf="sales-customers" if guest else "menu-status")]


# ---------------- 목표 상태 ----------------
def goal_state(plans: list[Plan]) -> dict[str, dict]:
    """목표마다 (남은 결정 수, 스스로 하는 중인 수, 급한 일이 있는지)."""
    out = {}
    for g in GOALS:
        mine = [p for p in plans if p.goal == g]
        out[g] = {"todo": sum(bool(p.action) for p in mine), "auto": sum(p.auto for p in mine), "urgent": any(p.urgent and p.action for p in mine), "info": sum(not p.action and not p.auto for p in mine)}
    return out


def order_plans(plans: list[Plan]) -> list[Plan]:
    """급한 결정 → 결정 → 알림 → 스스로 하는 중."""
    rank = list(GOALS)
    return sorted(plans, key=lambda p: (not (p.urgent and p.action), not p.action, p.auto, rank.index(p.goal)))
