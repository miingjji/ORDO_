"""묶음 화면: 같은 업무의 화면 여러 개를 탭으로 묶는다 (menu._hub). 고른 탭 하나만 그린다."""
import streamlit as st

import briefs
from menu import Leaf, hub_tabs
from routing import tab_key
from views import REGISTRY, placeholder, register


@register("hub")
def hub(leaf: Leaf):
    tabs = hub_tabs(leaf)
    labels = [label for label, _ in tabs]
    key = tab_key(leaf.id)
    if st.session_state.get(key) not in labels:
        st.session_state[key] = labels[0]
    containers = st.tabs(labels, key=key, on_change="rerun")
    for (label, unit), box in zip(tabs, containers):
        if box.open:
            with box:
                briefs.show(unit.view)
                REGISTRY.get(unit.view, placeholder)(unit)
