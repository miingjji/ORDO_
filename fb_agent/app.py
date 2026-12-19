import streamlit as st

import notify
import routing
import style
from agent_context import build_context
from agent_panel import agent_dock, agent_drawer
from auth_ui import current_user, logout, render_header, render_login
from config import ASSETS
from menu import get_leaf
from nav_ui import apply_pending_navigation, build_pages, current_leaf_id, redirect_unit, render_sidebar
from state import DOCK_RATIO, agent_mode, get_store, get_today, init_state
from views import staff
from viewport import mount_probe

st.set_page_config(page_title="ORDO", page_icon=str(ASSETS / "logo-mark.png"), layout="wide")
style.inject()
init_state()

pages = build_pages()
routing.PAGES = pages
page = st.navigation(list(pages.values()), position="hidden")   # 메뉴는 nav_ui가 직접 그린다. 로그인 화면보다 먼저 불러야 주소(/po-auto 등)가 로그인 뒤에도 유지된다

if current_user() is None:      # 처음 접속하면 로그인 화면만 보여 준다
    render_login()
    st.stop()
if current_user().get("role") == "staff":     # 직원은 어느 주소로 들어와도 직원 화면만 본다 (page.run 전에 멈춘다)
    staff.render(current_user(), logout)
    st.stop()
st.logo(str(ASSETS / "logo-horizontal.png"), size="large")
apply_pending_navigation()

leaf_id = current_leaf_id(page)
redirect_unit(leaf_id)
leaf = get_leaf(leaf_id)
start_page = leaf.view == "home.start"      # 첫 화면: 지표·할 일·이번 주·에이전트를 한 화면에 (에이전트는 본문 안에)
chat_page = leaf.view in ("ai.chat", "ai.workspace")   # 본문이 곧 대화창인 화면은 에이전트 패널을 숨김
mode = agent_mode()
ctx = build_context()

render_sidebar(leaf_id)
title = f"{get_today():%m월 %d일} {'월화수목금토일'[get_today().weekday()]}요일 · {get_store()}" if start_page else leaf.title
render_header(leaf_id, title, mode, lambda: agent_drawer(ctx), show_agent=not chat_page, compact=start_page)

if mode == "dock" and st.session_state.agent_open and not chat_page:
    main, side = st.columns(list(DOCK_RATIO), gap="medium")
else:
    main, side = st.container(), None

with main:
    page.run()
if side is not None:
    with side:
        agent_dock(ctx)

notify.render(leaf_id)
mount_probe()   # 창 폭 측정 (맨 아래, 높이 0)
