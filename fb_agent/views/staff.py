"""직원 휴대폰 화면: 휴무·연차·대휴·단축 신청과 내 신청 상태, 신입 교육(Guide). 매출·인건비·다른 직원 정보는 보여 주지 않는다."""
from datetime import timedelta

import streamlit as st

import staffing_agent as sa
import store_db
from state import get_today
from views import guide as guide_view

STATUS_BADGE = {store_db.PENDING: ":orange-badge[대기]", store_db.APPROVED: ":green-badge[승인]",
                store_db.REJECTED: ":red-badge[반려]", store_db.CANCELED: ":gray-badge[취소]"}
AHEAD_DAYS = 62


def _my_shift(name: str, day) -> str:
    rows = sa._foh_rows(st.session_state.user.get("dept", "FOH"))
    if rows.empty or day > rows["date"].max():
        return "이 날짜의 스케줄은 아직 올라오지 않았어요."
    me = rows[(rows["이름"] == name) & (rows["date"] == day)]
    if me.empty:
        return "이 날짜에 내 스케줄 기록이 없어요."
    return f"그날 내 스케줄: **{me.iloc[0]['원문']}** ({me.iloc[0]['종류']})"


def render(user: dict, on_logout):
    name = user["name"]
    with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
        st.markdown(f"### ORDO · {name}님")
        st.button("로그아웃", icon=":material/logout:", on_click=on_logout, type="tertiary")
    new_tab, mine_tab, guide_tab = st.tabs([":material/edit_calendar: 신청하기", ":material/list_alt: 내 신청", ":material/school: 교육"])
    today = get_today()
    with new_tab:
        day = st.date_input("날짜", value=today + timedelta(days=1), min_value=today - timedelta(days=AHEAD_DAYS),
                            max_value=today + timedelta(days=AHEAD_DAYS), key="staff_day")
        st.caption(_my_shift(name, day))
        kind = st.segmented_control("종류", sa.REQUEST_KINDS, default=sa.REQUEST_KINDS[0], key="staff_kind") or sa.REQUEST_KINDS[0]
        cut = st.number_input("줄일 시간", 0.5, 8.0, 2.0, 0.5, key="staff_cut") if kind == "단축" else 0.0
        note = st.text_input("사유 (선택)", max_chars=100, key="staff_note")
        if st.button("신청 보내기", type="primary", icon=":material/send:", width="stretch", key="staff_send"):
            if store_db.add_request(name, day, kind, cut, note):
                st.success("신청을 보냈어요. 관리자가 승인하기 전에는 확정되지 않아요.")
            else:
                st.warning("그 날짜에는 이미 대기 중이거나 승인된 신청이 있어요.")
    with mine_tab:
        _my_requests(name)
    with guide_tab:
        guide_view.staff_tab(name)


@st.fragment(run_every=5)
def _my_requests(name: str):
    rows = store_db.requests(name=name)
    if not rows:
        st.caption("아직 신청한 내역이 없어요.")
    for r in rows:
        with st.container(border=True):
            st.markdown(f"{STATUS_BADGE[r['status']]} **{r['day']:%m/%d} {r['kind']}**" + (f" {r['cut_hours']:g}시간" if r["kind"] == "단축" else ""))
            st.caption(f"{r['created_at']} 신청" + (f" · {r['decided_at']} 처리" if r["decided_at"] else "") + (f" · {r['note']}" if r["note"] else ""))
            if r["status"] == store_db.PENDING:
                st.button("취소", key=f"staff_cancel_{r['id']}", on_click=store_db.cancel, args=(r["id"], name))
