"""교육: 매뉴얼 기반 1:1 교육자료 에이전트 화면. 판단·검색·생성은 training_agent 에 있고 여기서는 입력과 결과만 그린다."""
import os
import re
from html import escape
from datetime import datetime

import streamlit as st

import training_agent as ta
import training_sheet as sheet
from menu import Leaf
from state import get_today
from views import register
from views.common import lead, no_data

COMMON_ONLY = "공통"
ROLE_OPTIONS = [*ta.ROLES, COMMON_ONLY]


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


def _role() -> str | None:
    """고른 역할. '공통'은 역할 구분 없음(None)."""
    r = st.session_state.tr_role
    return None if r == COMMON_ONLY else r


def _picked() -> list[ta.Chunk]:
    """업무를 옮겨 다니며 고른 항목 전부 (매뉴얼 순서)."""
    ids = {i for ids in st.session_state.tr_picks.values() for i in ids}
    return [c for c in ta.manual_chunks() if c.id in ids]


def _reset_picks():
    """역할을 바꾸면 고를 수 있는 항목이 달라져 고른 것을 비운다."""
    st.session_state.tr_picks = {}
    st.session_state.tr_area = None


def _save_pick(area: str, key: str):
    st.session_state.tr_picks[area] = list(st.session_state[key])


def _unpick(cid: str):
    ss = st.session_state
    ss.tr_picks = {a: [i for i in ids if i != cid] for a, ids in ss.tr_picks.items()}


def _clear_result():
    st.session_state.tr_plan = st.session_state.tr_result = st.session_state.tr_error = None


def _head(title: str, count: str = ""):
    st.html(f'<h4>{escape(title)}' + (f'<span class="head-count">{escape(count)}</span>' if count else "") + "</h4>", width="stretch")


def _request_panel(roster: list[str]) -> bool:
    """왼쪽: 대상·역할 → 부족한 부분 → 어떻게 부족한지 → 추가 내용. 만들기 버튼을 눌렀는지 돌려준다."""
    ss = st.session_state
    with st.container(key="panel-trform", border=False):
        with st.container(key="head-trform"):
            _head("교육 요청")
        st.selectbox("대상 직원 (선택)", roster, index=None, key="tr_name", placeholder="이름을 고르거나 적어 주세요", accept_new_options=True, persist_state="session")
        st.segmented_control("역할", ROLE_OPTIONS, key="tr_role", required=True, on_change=_reset_picks, width="stretch",
                             persist_state="session")

        areas = ta.topics(_role())
        if ss.get("tr_area") not in areas:
            ss.tr_area = next(iter(areas))
        n = {a: len(ss.tr_picks.get(a, [])) for a in areas}
        st.selectbox("부족한 업무", list(areas), key="tr_area", format_func=lambda a: f"{a} · {n[a]}개 고름" if n[a] else a,
                     persist_state="session")
        area = ss.tr_area
        key = f"tr_pills_{_role() or COMMON_ONLY}_{area}"
        ss[key] = ss.tr_picks.get(area, [])     # 다른 업무를 보고 와도, 오른쪽에서 빼도 고른 것과 맞춘다
        names = {c.id: ta.topic_label(c.title) for c in areas[area]}
        st.pills("부족한 부분 (여러 개 고를 수 있어요)", list(names), selection_mode="multi", key=key, format_func=names.get,
                 on_change=_save_pick, args=(area, key))
        st.pills("어떻게 부족한가요? (선택)", list(ta.ISSUES), key="tr_issue", persist_state="session")
        st.text_area("추가 내용 (선택)", key="tr_note", height=96, persist_state="session",
                     placeholder="예: 점심 피크 때 창가 자리 안내를 자주 빠뜨려요",
                     help="적은 내용은 자료에 '관리자 추가 내용'으로 그대로 들어가요. 매뉴얼에 관련 쪽이 있으면 함께 찾아 근거에 넣어요. "
                          "고른 부분 없이 글만 적어도 돼요.")
        over = len(_picked()) > ta.TOP_K
        if over:
            st.caption(f":red[한 번에 {ta.TOP_K}개까지 만들 수 있어요. {len(_picked()) - ta.TOP_K}개를 빼 주세요.]")
        ready = bool(_picked()) or bool((ss.get("tr_note") or "").strip())
        go = st.button("교육자료 만들기", type="primary", key="tr_go", width="stretch", disabled=over)
        if go and not ready:
            st.caption(":red[부족한 부분을 하나 이상 고르거나 추가 내용을 적어 주세요.]")
        return go and ready


def _preview_panel():
    """오른쪽(만들기 전): 고른 항목의 매뉴얼 원문. 아직 고르지 않았으면 지금 보는 업무의 매뉴얼 목차."""
    picked = _picked()
    with st.container(key="panel-trview", border=False):
        with st.container(key="head-trview"):
            _head("근거로 쓸 매뉴얼" if picked else f"{st.session_state.tr_area} 매뉴얼",
                  f"{len(picked)}개" if picked else f"{len(ta.topics(_role())[st.session_state.tr_area])}개")
        if not picked:
            st.caption("왼쪽에서 부족한 부분을 고르면 자료의 근거가 될 매뉴얼 원문을 여기서 먼저 볼 수 있어요.")
            rows = "".join(f'<tr><td class="pg">{escape(c.page)}</td><td>{escape(ta.topic_label(c.title))}</td></tr>'
                           for c in ta.topics(_role())[st.session_state.tr_area])
            st.html(f'<table class="toc"><thead><tr><th>쪽</th><th>내용</th></tr></thead><tbody>{rows}</tbody></table>')
            return
        for i, c in enumerate(picked):
            with st.container(horizontal=True, vertical_alignment="top", key=f"tr_src_{c.id}"):
                with st.expander(f"{ta.topic_label(c.title)} · {c.page}", expanded=i == 0):
                    pic = sheet.picture_for(c)
                    if pic:
                        st.image(sheet.picture_bytes(pic[0], pic[2]), caption=pic[1], width=420)
                    st.markdown(_small_heads(c.text))
                st.button("빼기", key=f"tr_rm_{c.id}", type="tertiary", on_click=_unpick, args=(c.id,))


def _small_heads(md: str) -> str:
    """문서 제목이 화면 제목보다 커 보이지 않게 한 화면 안에서는 작은 제목으로 낮춘다 (내려받는 파일은 그대로)."""
    md = re.sub(r"\s*<br\s*/?>\s*", " · ", md)
    md = re.sub(r"</?u>", "", md)      # 밑줄 태그는 화면에 글자로 보인다
    return re.sub(r"(?m)^(#{1,6}) ", lambda m: "#" * min(6, len(m.group(1)) + 3) + " ", md)


def _result_panel(p: ta.Plan):
    """오른쪽(만든 뒤): 교육자료와 내려받기, 그 아래 어떻게 만들었는지."""
    ss = st.session_state
    m, dropped, generated = ss.get("tr_result") or (None, 0, False)
    md = ta.to_markdown(m, p) if m else None
    fname = f"교육자료_{p.name or '대상'}_{get_today():%Y%m%d}"
    with st.container(key="panel-trview", border=False):
        with st.container(horizontal=True, vertical_alignment="center", key="head-trview"):
            _head("교육자료" if md else "자료를 만들지 않았어요", " · ".join(x for x in (p.name, p.role or COMMON_ONLY, p.fmt) if x))
            if generated:
                st.download_button("인쇄용 내려받기", sheet.print_html(m, p), file_name=f"{fname}.html", mime="text/html",
                                   icon=":material/print:", on_click="ignore",
                                   help="그림까지 들어간 파일이에요. 열어서 '인쇄 · PDF 저장'을 누르세요.")
            elif md:
                st.download_button("내려받기", md, file_name=f"{fname}.md", mime="text/markdown", icon=":material/download:", on_click="ignore")
            st.button("닫기", key="tr_close", type="tertiary", on_click=_clear_result)
        if p.action != "generate":
            st.warning(p.message, icon=":material/help:")
        if ss.get("tr_error"):
            st.error(ss.tr_error, icon=":material/error:")
        if md:
            if generated:
                st.html(sheet.screen_html(m, p))
            else:
                st.markdown(_small_heads(md))      # 키가 없을 때: 매뉴얼 원문 발췌
            with st.expander("복사용 텍스트"):
                st.code(md, language=None, wrap_lines=True)
        if p.action == "generate":
            with st.expander("이 자료를 이렇게 만들었어요"):
                why = [p.fmt_reason, p.role_note, *p.notes]
                if dropped:
                    why.append(f"근거 쪽이 없거나 글자가 깨진 항목 {dropped}개를 뺐어요.")
                st.markdown("\n".join(f"- {w}" for w in why if w))
            if generated:
                with st.expander(f"근거 매뉴얼 원문 ({len(p.chunks)}개)"):
                    for c in p.chunks:
                        st.markdown(f"**{ta.topic_label(c.title)}** · {c.page}")
                        st.markdown(_small_heads(c.text))


def _make(p: ta.Plan, key: str | None):
    ss = st.session_state
    ss.tr_plan, ss.tr_result, ss.tr_error = p, None, None
    if p.action != "generate":
        return
    if key:
        with st.spinner("매뉴얼을 근거로 교육자료를 만드는 중… (30초~1분)"):
            try:
                material, dropped = ta.generate(p, key, _model())
                ss.tr_result = (material, dropped, True)
            except ta.GenerationError as e:
                ss.tr_error = str(e)
    else:
        ss.tr_result = (ta.excerpt_material(p), 0, False)
    if ss.tr_result:
        ss.tr_history.append({"name": p.name, "chunk_ids": [c.id for c in p.chunks], "fmt": p.fmt,
                              "시각": datetime.now().strftime("%H:%M"), "대상": p.name or "—", "역할": p.role or COMMON_ONLY,
                              "형식": p.fmt, "근거": ", ".join(ta.topic_label(c.title) for c in p.chunks[:3])})


@register("hr.training")
def training(leaf: Leaf):
    if not ta.manual_chunks():
        return no_data("매뉴얼 파일(docs/매뉴얼_텍스트.md)이 없어요.")
    ss = st.session_state
    ss.setdefault("tr_history", [])
    ss.setdefault("tr_picks", {})
    ss.setdefault("tr_role", "서버")
    key = _api_key()
    roster, staff = _staff(get_today())
    lead("역할과 부족한 부분을 고르면 매뉴얼 근거로 1:1 교육자료를 만들어요.",
         "고른 매뉴얼 쪽만 근거로 쓰고, 모든 항목에 쪽번호를 붙여요. 추가로 적은 내용은 매뉴얼에서 관련 쪽을 더 찾고, "
         "자료에는 '관리자 추가 내용'으로 따로 실어요. 직원 이름은 LLM 으로 보내지 않아요.", ":material/menu_book:", key="training")
    if not key:
        st.info("OpenRouter API 키(OPENROUTER_API_KEY)가 없어 교육자료를 생성하지 않고, 찾은 매뉴얼 원문만 모아 보여 드려요. "
                "fb_agent/.streamlit/secrets.toml 에 키를 넣으면 생성돼요.", icon=":material/key_off:")

    with st.container(key="desk-training"):
        left, right = st.columns([5, 7], gap="medium")
    with left:
        go = _request_panel(roster)
    with right:
        if go:
            _make(ta.plan_topics(_role(), [c.id for c in _picked()], issue=ss.get("tr_issue"), note=ss.get("tr_note") or "",
                                 name=ss.get("tr_name"), roster=roster, staff=staff, history=ss.tr_history), key)
        if ss.get("tr_plan"):
            _result_panel(ss.tr_plan)
        else:
            _preview_panel()
    if ss.tr_history:
        with st.container(key="panel-trhist", border=False):
            with st.container(key="head-trhist"):
                _head("이번 접속에서 만든 자료", f"{len(ss.tr_history)}개")
            st.dataframe([{k: h[k] for k in ("시각", "대상", "역할", "형식", "근거")} for h in reversed(ss.tr_history)],
                         hide_index=True, width="stretch")
