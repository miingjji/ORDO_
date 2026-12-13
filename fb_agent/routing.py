"""소메뉴 id → st.Page 조회와 이동. app.py가 매 실행마다 PAGES를 채운다."""
import streamlit as st

from menu import hub_of

PAGES: dict = {}


def tab_key(hub_id: str) -> str:
    return f"hubtab_{hub_id}"


def resolve(leaf_id: str) -> str:
    """탭으로 들어간 화면이면 그 탭을 골라 두고 묶음 화면 id 를 돌려준다."""
    home = hub_of(leaf_id)
    if not home:
        return leaf_id
    hub_id, label = home
    if label:
        st.session_state[tab_key(hub_id)] = label
    return hub_id


def go(leaf_id: str):
    """해당 화면으로 이동 (현재 실행은 여기서 끝남). 탭 화면이면 묶음 화면의 그 탭으로."""
    st.switch_page(PAGES[resolve(leaf_id)])
