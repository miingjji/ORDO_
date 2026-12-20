"""상단 헤더: 제목·브레드크럼·즐겨찾기 + 매장 선택 + 에이전트 토글 + 로그인/회원가입/프로필.

[auth] 시크릿이 설정되어 있으면 st.login()(OIDC)을 쓰고, 없으면 데모 모드(비밀번호 없는 이름·이메일 입력)로 동작.
"""
import os
import secrets
from html import escape

import streamlit as st

import accounts
import store_db
import style
from config import ASSETS
from menu import STORES, breadcrumb, note_of
from state import toggle_favorite
from viewport import ua_mobile


def _auth_configured() -> bool:
    try:
        return "auth" in st.secrets
    except Exception:  # secrets 파일 없음
        return False


def current_user():
    if _auth_configured():
        if st.user.is_logged_in:
            return {"name": st.user.get("name") or st.user.get("email") or "사용자", "email": st.user.get("email", "")}
        return None
    return st.session_state.user


@st.dialog("로그인 · 회원가입")
def _demo_dialog(mode: str):
    st.caption("데모 모드입니다. 실제 인증은 연결되어 있지 않으며 비밀번호는 받지 않습니다.")
    with st.form("demo_auth", border=False):
        name = st.text_input("이름")
        email = st.text_input("이메일")
        if st.form_submit_button("가입하고 시작" if mode == "signup" else "로그인", type="primary"):
            if not name.strip() or "@" not in email:
                st.error("이름과 올바른 이메일을 입력해 주세요.")
            else:
                st.session_state.user = {"name": name.strip(), "email": email.strip()}
                st.rerun()


def open_auth(mode: str):
    if _auth_configured():
        st.login()
    else:
        _demo_dialog(mode)


def _admin_pin() -> str:
    """관리자 접속 번호 (환경변수 또는 secrets 의 ADMIN_PIN). 없으면 데모 모드라 확인하지 않는다."""
    try:
        return str(os.environ.get("ADMIN_PIN") or st.secrets.get("ADMIN_PIN", ""))
    except Exception:  # secrets 파일 없음
        return os.environ.get("ADMIN_PIN", "")


def _staff_form():
    with st.form("staff_login", border=False):
        name = st.text_input("이름", key="staff_login_name")
        pin = st.text_input("접속 번호", type="password", key="staff_login_pin")
        if st.form_submit_button("로그인", type="primary", width="stretch"):
            accounts.ensure_demo_pin()
            person = accounts.find_staff(name)
            if person and store_db.check_pin(person["name"], pin):
                st.session_state.user = {**person, "email": "", "role": "staff"}
                st.rerun()
            st.error("이름 또는 접속 번호가 맞지 않아요.")
    st.caption("접속 번호를 모르면 매장 관리자에게 물어봐 주세요.")


def _demo_login(user_id: str):
    """데모 로그인: 아이디·비밀번호를 비워 둬도 들어갈 수 있다. 비밀번호는 확인하지 않고 저장하지도 않는다."""
    import demo_chat
    demo_chat.seed_if_empty()
    st.session_state.user = {"name": user_id.strip() or store_db.MANAGER, "email": ""}


def _start_side() -> str:
    """로그인 전 시작 화면이 누구 것인가: 주소의 ?who=staff|admin 이 먼저이고, 없으면 휴대폰은 직원 · 컴퓨터는 관리자."""
    if _auth_configured():          # 외부 로그인(OIDC)은 관리자 계정만 쓴다
        return "admin"
    who = st.query_params.get("who")
    return who if who in ("staff", "admin") else "staff" if ua_mobile() else "admin"


def _switch_side(who: str):
    st.query_params["who"] = who    # 주소에 남겨 새로고침하거나 즐겨찾기해도 같은 시작 화면이 열린다


def render_login():
    """로그인 전 시작 화면. 관리자는 ORDO 소개 홈페이지 + 로그인 상자, 직원은 휴대폰 앱 모양의 화면을 본다.
    로그인하면 사용자 상태가 채워져 다음 실행부터 앱 본문이 나온다."""
    import landing
    staff = _start_side() == "staff"
    style.inject_login(staff)
    if staff:
        landing.render_staff(_staff_form, lambda: st.button("관리자 화면으로", key="to_admin", type="tertiary", on_click=_switch_side, args=("admin",)))
    else:
        landing.render(_login_box)


def _login_box():
    st.html('<div class="login-head"><h1>로그인</h1></div>')
    if _auth_configured():
        st.button("로그인", icon=":material/login:", type="primary", width="stretch", on_click=st.login)
        return
    _admin_form()
    st.button("아르바이트·사원이라면 직원 앱으로", key="to_staff", type="tertiary", width="stretch", on_click=_switch_side, args=("staff",))


def _admin_form():
    required = _admin_pin()
    st.caption("관리자·매니저·트레이너용이에요." if required else "데모 모드예요. 아이디·비밀번호는 비워 두고 로그인 버튼만 눌러도 들어갈 수 있어요.")
    with st.form("login", border=False):
        user_id = st.text_input("아이디", placeholder="비워 두어도 됩니다", autocomplete="username")
        password = st.text_input("비밀번호", type="password", placeholder="" if required else "비워 두어도 됩니다", autocomplete="current-password")
        if st.form_submit_button("로그인", icon=":material/arrow_forward:", type="primary", width="stretch"):
            if required and not secrets.compare_digest(password.encode(), required.encode()):
                st.error("비밀번호가 맞지 않아요.")
            else:
                _demo_login(user_id)
                st.rerun()


def logout():
    if _auth_configured():
        st.logout()
    else:
        st.session_state.user = None


def _set_store():
    # 위젯 상태는 그려지지 않은 실행에서 지워지므로, 원본은 일반 세션 키(store)에 둔다.
    st.session_state.store = st.session_state.store_widget


def _toggle_agent():
    st.session_state.agent_open = not st.session_state.agent_open


def render_header(leaf_id: str, leaf_title: str, agent_mode: str, open_drawer, show_agent: bool, compact: bool = False, note: str = ""):
    """화면 맨 위 흰 띠: 업무 이름 · 제목 · 한 줄 설명, 오른쪽에 매장·에이전트·계정. compact = 첫 화면(즐겨찾기 없이)."""
    ss = st.session_state
    with st.container(key="topbar"):
        left, right = st.columns([6, 5], vertical_alignment="center")
    with left:
        st.html(f'<div class="tb-k">{escape("오늘 현황" if compact else breadcrumb(leaf_id)[0])}</div>')
        with st.container(horizontal=True, vertical_alignment="center", key="tb-title"):
            st.title(leaf_title, width="content")
            if not compact:
                fav = leaf_id in ss.favorites
                st.button(":material/star:", key="fav_toggle", type="primary" if fav else "tertiary",
                          help="즐겨찾기 해제" if fav else "즐겨찾기에 추가", on_click=toggle_favorite, args=(leaf_id,))
        if note or note_of(leaf_id):
            st.html(f'<div class="tb-n">{escape(note or note_of(leaf_id))}</div>')
    with right:
        with st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center", key="pagetools"):
            st.selectbox("매장", STORES, index=STORES.index(ss.store), key="store_widget", on_change=_set_store,
                         label_visibility="collapsed", width=140,
                         help="매장을 바꾸면 매출·인력·재고 화면이 해당 매장 기준으로 바뀝니다.")
            if show_agent:
                if agent_mode == "dock":
                    st.button("에이전트", icon=":material/smart_toy:", type="primary" if ss.agent_open else "secondary",
                              on_click=_toggle_agent, help="에이전트 패널 열기/닫기")
                elif st.button("에이전트", icon=":material/smart_toy:", type="secondary", help="에이전트를 우측 서랍으로 엽니다"):
                    open_drawer()
            user = current_user()
            if user:
                with st.popover(user["name"], icon=":material/account_circle:"):
                    st.caption(user["email"] or "관리자 계정")
                    st.button("로그아웃", icon=":material/logout:", on_click=logout, width="stretch")
