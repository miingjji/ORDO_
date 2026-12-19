"""교육: 매뉴얼 기반 1:1 교육자료 에이전트 화면. 판단·검색·생성은 training_agent 에 있고 여기서는 입력과 결과만 그린다."""
import os
from html import escape
from datetime import datetime

import streamlit as st

import training_agent as ta
from menu import Leaf
from state import get_today
from views import register
from views.common import lead, no_data

EXAMPLES = [
    "김OO 알바생, 서버인데 스탠바이 때 짜사이 생강채 위치를 자주 틀려",
    "이OO 캐셔인데 전화응대 멘트가 어색해",
    "박OO 러너, 샤오롱바오 구분을 헷갈려",
    "최OO 알바생 테이블 세팅 순서를 자주 틀려",
]
ACTION = {"generate": (":green-badge[:material/check_circle: 생성]", "찾은 매뉴얼 부분으로 교육자료를 만들어요."),
          "ask": (":orange-badge[:material/help: 되묻기]", ""),
          "refuse": (":red-badge[:material/block: 생성 안 함]", "")}


def _secret(name: str) -> str | None:
    if os.environ.get(name):
        return os.environ[name]
    try:
        return st.secrets.get(name)
    except Exception:   # secrets 파일이 없으면 Streamlit 이 예외를 낸다
        return None


def _api_key() -> str | None:
    """OpenRouter 키: 환경변수 → .streamlit/secrets.toml 순. 안내용 자리표시자('여기에')가 그대로면 키가 없는 것으로 본다."""
    key = _secret("OPENROUTER_API_KEY")
    return key if key and key.startswith("sk-or-") and "여기에" not in key else None


def _model() -> str:
    return _secret("OPENROUTER_MODEL") or ta.MODEL


@st.cache_data
def _staff(today):
    return ta.staff_from_schedule(today)


def _use_example():
    if st.session_state.get("tr_example"):
        st.session_state.tr_req = st.session_state.tr_example
    st.session_state.tr_example = None


def _decision(p: ta.Plan):
    badge, default = ACTION[p.action]
    with st.container(border=True):
        st.markdown(f"**:material/psychology: 에이전트 판단** {badge}")
        st.caption(p.message or default)
        rows = [("대상", p.name or "이름 없음"), ("역할", (p.role or "구분 없음") + (f" — {p.role_note}" if p.role_note else "")),
                ("부족한 점", p.weakness or "—")]
        if p.fmt:
            rows.append(("형식", f"{p.fmt} — {p.fmt_reason}"))
        if p.level != "알 수 없음":
            rows.append(("숙련도", p.level))
        st.markdown("\n".join(f"- **{k}** {v}" for k, v in rows))
        if p.hits:
            st.markdown("**찾은 매뉴얼 부분** (관련 높은 순, 포함 비율 = 부족한 점 낱말이 그 쪽에 들어 있는 정도)")
            st.markdown("\n".join(f"{i}. {c.title.split('— ')[-1]} · {c.page} · 포함 {cov:.0%}"
                                  for i, (c, _, cov) in enumerate(p.hits, 1)))
        for n in p.notes:
            st.caption(f":material/event_note: {n}")


ROLES = ["전체", "서버", "캐셔", "러너", ta.COMMON]


def _manual_toc():
    """결과가 없을 때 아래 빈 자리에 매뉴얼 목차를 보여 준다 — 어떤 부분을 요청할 수 있는지 바로 보이게."""
    chunks = ta.manual_chunks()
    with st.container(key="panel-toc", border=False):
        counts = {r: sum(r in c.roles for c in chunks) for r in ROLES[1:]}
        with st.container(horizontal=True, vertical_alignment="center", key="head-toc"):
            st.html(f'<h4>교육할 수 있는 매뉴얼 내용<span class="head-count">{len(chunks)}쪽</span></h4>', width="content")
            st.space("stretch")
            pick = st.segmented_control("역할", ROLES, default="전체", key="tr_toc_role", label_visibility="collapsed",
                                        format_func=lambda r: r if r == "전체" else f"{r} {counts[r]}")
        shown = [c for c in chunks if pick in (None, "전체") or pick in c.roles]
        rows = "".join(f'<tr><td class="pg">{c.page}</td><td>{escape(c.title.split("— ")[-1])}</td>'
                       f'<td class="rl">{" · ".join(sorted(c.roles))}</td></tr>' for c in shown)
        with st.container(height=400, border=False, key="toc-body"):
            st.html(f'<table class="toc"><thead><tr><th>쪽</th><th>내용</th><th>역할</th></tr></thead><tbody>{rows}</tbody></table>')


@register("hr.training")
def training(leaf: Leaf):
    if not ta.manual_chunks():
        return no_data("매뉴얼 파일(docs/매뉴얼_텍스트.md)이 없어요.")
    ss = st.session_state
    ss.setdefault("tr_history", [])
    key = _api_key()
    roster, staff = _staff(get_today())
    lead("누가 · 어떤 부분이 부족한지 적으면 매뉴얼 근거로 1:1 교육자료를 만들어요.",
         "에이전트가 그 역할의 매뉴얼 쪽을 찾아 만들어요. 매뉴얼에 없는 내용은 만들지 않고, 모든 항목에 매뉴얼 쪽번호를 붙여요. "
         "직원 이름은 LLM 으로 보내지 않아요.", ":material/menu_book:", key="training")
    if not key:
        st.info("OpenRouter API 키(OPENROUTER_API_KEY)가 없어 교육자료를 생성하지 않고, 찾은 매뉴얼 원문만 모아 보여 드려요. "
                "fb_agent/.streamlit/secrets.toml 에 키를 넣으면 생성돼요.", icon=":material/key_off:")

    st.pills("예시", EXAMPLES, key="tr_example", on_change=_use_example, label_visibility="collapsed")
    with st.form("tr_form", border=False):
        req = st.text_area("요청", key="tr_req", height=90,
                           placeholder="예: 김OO 알바생, 서버인데 스탠바이 때 짜사이 생강채 위치를 자주 틀려. 보완 교육자료 만들어 줘")
        go = st.form_submit_button("교육자료 만들기", type="primary", icon=":material/auto_awesome:")

    if go:
        p = ta.plan(req, roster=roster, staff=staff, history=ss.tr_history)
        ss.tr_plan, ss.tr_result, ss.tr_error = p, None, None
        if p.action == "generate":
            if key:
                with st.spinner("매뉴얼을 근거로 교육자료를 만드는 중… (30초~1분)"):
                    try:
                        material, dropped = ta.generate(p, key, _model())
                        ss.tr_result = (ta.to_markdown(material, p), dropped, True)
                    except ta.GenerationError as e:
                        ss.tr_error = str(e)
            else:
                ss.tr_result = (ta.to_markdown(ta.excerpt_material(p), p), 0, False)
            if ss.tr_result:
                ss.tr_history.append({"name": p.name, "chunk_ids": [c.id for c in p.chunks], "fmt": p.fmt,
                                      "시각": datetime.now().strftime("%H:%M"), "대상": p.name or "—", "역할": p.role or "공통",
                                      "형식": p.fmt, "근거": ", ".join(c.page for c in p.chunks[:3])})

    p = ss.get("tr_plan")
    if not p:
        return _manual_toc()
    _decision(p)
    if ss.get("tr_error"):
        st.error(ss.tr_error, icon=":material/error:")
    if ss.get("tr_result"):
        md, dropped, generated = ss.tr_result
        if dropped:
            st.caption(f":material/filter_alt: 근거 쪽을 확인할 수 없는 항목 {dropped}개를 뺐어요.")
        with st.container(border=True):
            st.markdown(md)
        c1, c2 = st.columns(2)
        c1.download_button("내려받기 (.md)", md, file_name=f"교육자료_{p.name or '대상'}_{get_today():%Y%m%d}.md",
                           mime="text/markdown", icon=":material/download:", width="stretch")
        with c2.popover("복사용 텍스트", icon=":material/content_copy:", width="stretch"):
            st.code(md, language=None)
        if generated:
            with st.expander("근거 매뉴얼 원문 보기"):
                for c in p.chunks:
                    st.markdown(f"**{c.title}** · {c.page}")
                    st.markdown(c.text)
                    st.divider()
    if len(ss.tr_history) > 0:
        st.caption("이번 접속에서 만든 자료 (같은 사람·같은 부분을 다시 요청하면 형식을 바꿔 만들어요)")
        st.dataframe([{k: h[k] for k in ("시각", "대상", "역할", "형식", "근거")} for h in reversed(ss.tr_history)],
                     hide_index=True, width="stretch")
