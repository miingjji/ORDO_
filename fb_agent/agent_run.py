"""운영 에이전트를 화면과 잇는다: 지금 매장 상태를 모아 ops_agent 에 넘기고, 승인한 일을 실행한다."""
from datetime import timedelta

import streamlit as st

import assistant
import labor_data
import ops_agent as oa
import sales_data as sd
import store_db
from state import get_recs, get_today
from unit_info import qty_for

ss = st.session_state


def _decision(r: dict, last, busy: set):
    import accounts
    import staffing_agent as sa
    import team_plan
    person = accounts.find_staff(r["name"])
    if (person and person["dept"] != "FOH") or r["day"] > last:
        return None
    return sa.evaluate_request(r["name"], r["day"], r["kind"], r["cut_hours"], adjust=store_db.adjustments(),
                               unavailable=busy | store_db.unavailable(r["day"]) | team_plan.trainees())


@st.cache_data(show_spinner=False, max_entries=8)
def _months(today, version):
    import pandas as pd
    import staffing_agent as sa
    return pd.concat([sa.month_plan(m) for m in sorted({f"{today:%Y-%m}", f"{today + timedelta(days=7):%Y-%m}"})])


def _collect() -> list:
    import guide as G
    import staffing_agent as sa
    today, b = get_today(), G.bank()
    out = oa.plan_stock(today, get_recs(), ss.purchase_requests, ss.purchase_orders, qty_for)
    out += oa.plan_covers()
    running = {t["data"]["request"] for t in store_db.tasks() if t["state"] != "done"}
    if labor_data.available():
        rows = sa._foh_rows()
        for r in store_db.requests(store_db.PENDING):
            if r["id"] not in running:
                out.append(oa.plan_request(r, _decision(r, rows["date"].max(), set()), today))
        out += oa.plan_shortage(today, sa.apply_adjust(_months(today, sa.data_version()), store_db.adjustments()))      # 승인한 신청까지 반영
    out += oa.plan_talk(assistant.staff_reply)
    out += oa.run_edu(today, b)
    oa.verify_edu(b)
    end = sd.latest_day(today)
    if end:
        out += oa.plan_sales(sd.daily(end - timedelta(days=6), end), sd.daily(end - timedelta(days=13), end - timedelta(days=7)), f"{end - timedelta(days=6):%m/%d}~{end:%m/%d}")
    return oa.order_plans(out)


def _signature() -> tuple:
    return (get_today(), store_db.version(), len(ss.purchase_requests), sum(r["상태"] == "청구" for r in ss.purchase_requests), len(ss.purchase_orders),
            ss.store, sum(i.get("ver", 0) for i in ss.inv.values()))


def plans(fresh: bool = False) -> list:
    """지금 할 일. 매장 상태가 그대로면 앞서 판단한 것을 쓴다."""
    sig = _signature()
    if fresh or ss.get("agent_sig") != sig:
        found = _collect()
        ss.agent_plans, ss.agent_sig = found, _signature()      # 점검하면서 복습을 보내면 저장소가 바뀌므로 다시 잰다
        ss.agent_at = oa.datetime.now(store_db.KST).strftime("%H:%M")
    hide = ss.get("agent_snooze", set())
    return [p for p in ss.agent_plans if p.key not in hide]


def snooze(key: str):
    ss.agent_snooze = {*ss.get("agent_snooze", set()), key}


def approve(key: str):
    """승인 버튼: 계획대로 실행하고 결과를 기록한다."""
    p = next((x for x in ss.get("agent_plans", []) if x.key == key), None)
    if p is None:
        return
    if p.goal == "stock":
        from views.purchase import add_request, convert_to_po
        for i in p.payload["items"]:
            add_request(i["item"], i["packs"], i["arrival"], "ORDO 에이전트", toast=False, order_day=get_today())
            convert_to_po(ss.purchase_requests[-1]["청구번호"], toast=False)
        ss.agent_order_text = (p.payload["supplier"], oa.order_message(p))
        msg = f"{p.payload['supplier']} {len(p.payload['items'])}건을 발주했어요. 입고 처리에서 확인할 수 있어요."
        store_db.log("stock", "실행", msg)
        left = [x for x in oa.plan_stock(get_today(), get_recs(), ss.purchase_requests, ss.purchase_orders, qty_for)]
        store_db.log("stock", "결과 확인", f"오늘 발주해야 할 품목이 {sum(len(x.payload['items']) for x in left)}개 남았어요." if left else "오늘 발주해야 할 품목을 모두 처리했어요.")
    elif p.goal == "staff":
        msg = oa.approve_staff(p, store_db.MANAGER)
    else:                                   # 답장·안내 보내기
        room = p.payload.get("room") or p.payload["name"]
        text = ss.get(f"draft_{p.key}", p.payload["reply"])
        if not store_db.post(store_db.MANAGER, text, room=room, side=store_db.ADMIN, demo=bool(p.payload.get("demo"))):
            return
        if p.goal == "edu":
            snooze(p.key)
        msg = f"{room}님에게 보냈어요."
        store_db.log(p.goal, "실행", f"{room}님에게 답장을 보냈어요: {text[:40]}")
    ss.agent_done = msg
    st.toast(msg, icon=":material/check_circle:")
