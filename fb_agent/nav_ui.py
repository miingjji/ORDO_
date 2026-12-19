"""좌측 네비게이션: 메뉴 검색 + 업무별 소제목 아래 모든 메뉴를 한 줄 목록으로 (2026-12-19, 아이콘 레일·접는 폴더 없앰).

- 레일 아이콘을 누르면 서브 패널에 해당 카테고리 메뉴가 펼쳐진다 (화면 이동 없음).
- 소메뉴를 누르면 해당 화면으로 이동한다. 소메뉴마다 URL(/sales-daily 등)을 가진다.
"""
import streamlit as st

import routing
import views
from data import DATASET_LABEL
from viewport import is_mobile
from menu import (DEFAULT_LEAF, FAV_RAIL, RAILS, Leaf, all_leaves, breadcrumb, get_leaf, has_leaf, hub_of, icon_of,
                  rail_by_id, rail_of, search)

ss = st.session_state


def build_pages() -> dict:
    """소메뉴 id → st.Page. 화면은 views.render()가 그린다."""
    pages = {}
    for leaf in all_leaves():
        def _page(leaf=leaf):
            views.render(leaf)
        _page.__name__ = leaf.id.replace("-", "_")
        pages[leaf.id] = st.Page(_page, title=leaf.title, icon=icon_of(leaf.id), url_path=leaf.id,
                                 default=leaf.id == DEFAULT_LEAF)
    return pages


def current_leaf_id(page) -> str:
    path = getattr(page, "url_path", "") or ""
    return path if has_leaf(path) else DEFAULT_LEAF


def _set_rail(rail_id: str):
    ss.rail = rail_id


def _navigate(leaf_id: str):
    """버튼 콜백: 이동은 다음 실행 초반(app.py)에서 처리한다."""
    ss.nav_target = leaf_id
    ss.rail = None          # 이동 후에는 현재 화면이 속한 카테고리를 펼침
    ss.menu_query = ""


def apply_pending_navigation():
    target = ss.pop("nav_target", None)
    if target and has_leaf(target):
        routing.go(target)


def redirect_unit(leaf_id: str):
    """주소로 탭 화면(/po-auto 등)에 바로 들어오면 묶음 화면의 그 탭으로 옮긴다."""
    if hub_of(leaf_id):
        routing.go(leaf_id)


ICONS = {   # 메뉴마다 아이콘: 글자만 늘어선 목록보다 훑어보기 쉽게
    "home": "today", "home-closing": "receipt_long", "home-dashboard": "calendar_month", "agent": "smart_toy",
    "sales-overview": "monitoring", "sales-guests": "group", "menu-analysis": "restaurant_menu", "pay-cancel": "credit_card",
    "settlement": "account_balance", "sales-fl": "pie_chart",
    "po-flow": "shopping_cart", "po-analysis": "query_stats", "receiving": "local_shipping", "stock": "inventory_2",
    "stock-io": "swap_horiz",
    "hr-work": "calendar_view_week", "hr-swap": "how_to_reg", "hr-band": "forum", "hr-cost": "payments", "hr-edu": "school",
    "set-store": "storefront", "set-items": "list_alt", "set-suppliers": "handshake", "set-agent": "tune", "set-account": "person",
}


def _leaf_button(leaf: Leaf, current_id: str, prefix: str, sub: str = "", label: str = ""):
    ic = ICONS.get(leaf.id) or ICONS.get((hub_of(leaf.id) or ("",))[0])
    st.button(label or leaf.title, key=f"{prefix}_{leaf.id}", type="primary" if leaf.id == current_id else "tertiary",
              width="stretch", on_click=_navigate, args=(leaf.id,), help=sub or None, icon=f":material/{ic}:" if ic else None)


def _panel(rail_id: str, current_id: str):
    rail = rail_by_id(rail_id)
    if rail.id == FAV_RAIL:
        favs = [get_leaf(i) for i in ss.favorites if has_leaf(i)]
        if not favs:
            st.caption("즐겨찾기가 없어요. 화면 제목 옆 :material/star: 를 눌러 추가하세요.")
        for leaf in favs:
            _leaf_button(leaf, current_id, "fav", " › ".join(breadcrumb(leaf.id)[:2]))
        return
    for major in rail.majors:
        has_current = any(lf.id == current_id for mid in major.mids for lf in mid.leaves)
        with st.expander(f"**{major.title}**", icon=rail.icon, expanded=has_current or len(rail.majors) == 1):
            for mid in major.mids:
                with st.expander(mid.title, icon=":material/folder_open:", expanded=any(lf.id == current_id for lf in mid.leaves)):
                    for leaf in mid.leaves:
                        _leaf_button(leaf, current_id, "nav")


def _rail_buttons(active: str):
    for rail in RAILS:
        st.button(rail.icon, key=f"rail_{rail.id}", type="primary" if rail.id == active else "tertiary",
                  help=rail.label, on_click=_set_rail, args=(rail.id,), width="stretch")


def _panel_body(active: str, current_id: str):
    query = st.text_input("메뉴 검색", key="menu_query", placeholder="메뉴 검색", icon=":material/search:",
                          label_visibility="collapsed")
    if query.strip():
        found = search(query)
        st.caption(f"검색 결과 {len(found)}건")
        for leaf in found:
            _leaf_button(leaf, current_id, "sr", " › ".join(breadcrumb(leaf.id)[:2]))
            st.caption(" › ".join(breadcrumb(leaf.id)[:2]))
        if not found:
            st.caption("일치하는 메뉴가 없어요.")
    else:
        _panel(active, current_id)


COMM = (("hr-band", "채팅·공지"), ("hr-swap", "근무 신청 승인"))   # 매장 소통: 맨 위에 따로


def _section(title: str):
    st.html(f'<div class="nav-sec">{title}</div>')


def _flat(current_id: str):
    """2026-12-19 사용자 결정: 아이콘 레일·접는 폴더 없이 모든 메뉴를 업무별 소제목 아래 한 줄 목록으로 항상 펼친다."""
    import store_db
    cur_hub = (hub_of(current_id) or (current_id, ""))[0]
    try:
        waiting = len(store_db.requests(store_db.PENDING))
        unread = len(store_db.unread(store_db.ADMIN))
    except Exception:          # 저장소를 못 열면 숫자 없이
        waiting = unread = 0
    for leaf in rail_by_id("home").majors[0].mids[0].leaves:      # 오늘 현황 · 일일 마감 리포트 · 운영 달력
        _leaf_button(leaf, cur_hub, "nav")
    _leaf_button(get_leaf("agent"), cur_hub, "nav")
    _section("매장 소통")
    for lid, title in COMM:
        n = waiting if lid == "hr-swap" else unread
        _leaf_button(get_leaf(lid), current_id, "comm", label=f"{title}  :blue[**{n}**]" if n else title)
    favs = [get_leaf(i) for i in ss.favorites if has_leaf(i)]
    if favs:
        _section("즐겨찾기")
        for leaf in favs:
            _leaf_button(leaf, cur_hub, "fav")
    for rail in RAILS:
        if rail.id in ("home", "agent", FAV_RAIL):
            continue
        _section(rail.label)
        for major in rail.majors:
            for mid in major.mids:
                for leaf in mid.leaves:
                    if leaf.id in [c[0] for c in COMM]:        # 매장 소통으로 올렸다
                        continue
                    _leaf_button(leaf, cur_hub, "nav")


def render_sidebar(current_id: str):
    with st.sidebar:
        query = st.text_input("메뉴 검색", key="menu_query", placeholder="메뉴 검색", icon=":material/search:",
                              label_visibility="collapsed")
        if query.strip():
            found = search(query)
            st.caption(f"검색 결과 {len(found)}건")
            for leaf in found:
                _leaf_button(leaf, current_id, "sr", " › ".join(breadcrumb(leaf.id)[:2]))
            if not found:
                st.caption("일치하는 메뉴가 없어요.")
        else:
            _flat(current_id)
        st.divider()
        st.caption(f":material/database: {DATASET_LABEL}")
