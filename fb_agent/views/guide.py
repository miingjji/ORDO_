"""Guide 화면: 직원 휴대폰 '교육' 탭(단계 학습·모의고사)과 관리자 '신입 교육 진도'."""
import csv
import io
import random
from html import escape

import pandas as pd
import streamlit as st

import daily_quiz as DQ
import guide as G
import guide_art
import label_card
import label_rules
import store_db
import story_card
import tap_scene
from menu import Leaf
from views import register
from views.common import lead, kpis, no_data

REVIEW_N = 30          # 매장 경험자 검토용으로 뽑는 문항 수

EDU_CSS = """<style>
.g-h { font-size: 1.27rem; font-weight: 750; color: #191F28; letter-spacing: -0.02em; line-height: 1.35; text-wrap: balance; margin: 0.4rem 0 0; }
.g-q { font-size: 1.13rem; font-weight: 700; color: #191F28; letter-spacing: -0.015em; line-height: 1.45; margin: 0.4rem 0 0.5rem; }
.g-sub { font-size: 0.95rem; color: #4E5968; line-height: 1.55; }
.g-lines p { font-size: 1rem; line-height: 1.65; color: #333D4B; margin: 0; padding: 0.7rem 0; border-bottom: 1px solid #E5E8EB; }
.g-lines p:last-child { border-bottom: 0; }
.g-tab { width: 100%; border-collapse: collapse; margin: 0.3rem 0 1rem; font-size: 0.95rem; line-height: 1.4; color: #333D4B; }
.g-tab th, .g-tab td { text-align: left; padding: 0.6rem 0.5rem 0.6rem 0; border: 0; border-bottom: 1px solid #E5E8EB; font-weight: 500; vertical-align: top; }
.g-tab tbody th { font-weight: 700; color: #191F28; } .g-tab td:nth-child(2) { white-space: nowrap; }
.g-tab thead th, .g-tab thead td { font-size: 0.85rem; color: #22304A; font-weight: 700; background: #DCE4EF; } .g-tab thead th:first-child, .g-tab tbody th { padding-left: 0.6rem; }
.g-src { font-size: max(11px, 0.8rem); color: #6B7684; line-height: 1.5; }
.g-bar { height: 0.5rem; border-radius: 99px; background: #E5E8EB; overflow: hidden; }
.g-bar i { display: block; height: 100%; background: #3182F6; border-radius: 99px; }
/* 교육 첫 화면: 단계 길 */
.g-top2 { display: flex; justify-content: space-between; align-items: flex-end; gap: 0.8rem; }
.g-fire { display: flex; align-items: center; gap: 0.25rem; background: #FFF4E6; color: #C2410C; border-radius: 99px; padding: 0.35rem 0.8rem 0.35rem 0.55rem; font-weight: 700; white-space: nowrap; }
.g-fire .mi { font-size: 1.3rem; }
.g-map { display: flex; flex-direction: column; gap: 0.35rem; padding: 0.4rem 0 0.2rem; }
.g-node { display: flex; align-items: center; gap: 0.9rem; position: relative; padding: 0.45rem 0; }
.g-node:nth-child(4n+2), .g-node:nth-child(4n) { padding-left: 2.2rem; } .g-node:nth-child(4n+3) { padding-left: 4.4rem; }
.g-node .o { width: 3.7rem; height: 3.7rem; border-radius: 50%; display: grid; place-items: center; background: #E5E8EB; color: #8B95A1; font-size: 1.85rem; flex: none; box-shadow: 0 5px 0 #D1D6DB; }
.g-node.done .o { background: #3182F6; color: #fff; box-shadow: 0 5px 0 #1B64DA; }
.g-node.now .o { background: #FFD84D; color: #23395D; box-shadow: 0 5px 0 #E0B21A; animation: g-hop 1.6s ease-in-out infinite; }
@keyframes g-hop { 0%, 100% { transform: none; } 50% { transform: translateY(-5px); } }
.g-node .n { font-weight: 700; color: #4E5968; font-size: 1.05rem; } .g-node.now .n, .g-node.done .n { color: #191F28; }
.g-node .c { font-size: 0.88rem; color: #6B7684; font-variant-numeric: tabular-nums; }
.st-key-g-now { background: #fff; border-radius: 10px; padding: 0 0 1.1rem; overflow: hidden; gap: 0.8rem !important; }
.g-now img { width: 100%; aspect-ratio: 360/150; object-fit: cover; display: block; }
.g-now .k { color: #1B64DA; font-weight: 700; font-size: 0.9rem; padding: 1rem 1.2rem 0; } .g-now .t { font-size: 1.2rem; font-weight: 750; color: #191F28; line-height: 1.35; padding: 0.1rem 1.2rem 0; letter-spacing: -0.01em; }
.st-key-g-now > [data-testid="stElementContainer"]:has(button) { padding: 0 1.1rem; }
.st-key-g-now button, .st-key-g-daily button { min-height: 3.4rem; border-radius: 10px; } .st-key-g-now button p, .st-key-g-daily button p { font-size: 1rem; font-weight: 700; }
.st-key-g-daily { background: #fff; border-radius: 10px; padding: 1.1rem 1.2rem; }
.dq { display: flex; align-items: center; gap: 0.9rem; } .dq .t { font-size: 1.07rem; font-weight: 750; color: #191F28; } .dq .s { color: #4E5968; font-size: 0.92rem; line-height: 1.5; }
.dq .pts { display: flex; gap: 0.35rem; margin-left: auto; } .dq .pts i { width: 1.75rem; height: 1.75rem; border-radius: 50%; background: #F2F4F6; color: #B0B8C1; display: grid; place-items: center; font-style: normal; font-size: 1.1rem; }
.dq .pts i.o { background: #E8F3FF; color: #1B64DA; } .dq .pts i.x { background: #FDECEC; color: #D63A3F; }
[class*="st-key-g_rev_"] button { justify-content: flex-start; min-height: 2.8rem; padding-inline: 0.2rem; }
@media (prefers-reduced-motion: reduce) { .g-node.now .o { animation: none; } }
</style>"""

# 배우는 동안에는 앱 머리와 아래 탭을 감추고 한 가지에만 집중한다
LESSON_CSS = """<style>
.st-key-appbar, .st-key-staffnav { display: none !important; }
.stApp { background: #fff; }
[data-testid="stMainBlockContainer"] { padding-bottom: 7rem !important; }
[data-testid="stMainBlockContainer"]:has(.st-key-g-sheet) { padding-bottom: 24rem !important; }
.st-key-g-top { flex-wrap: nowrap !important; gap: 0.4rem !important; margin: -2.2rem 0 0 -0.75rem; width: calc(100% + 0.75rem) !important; max-width: none !important; align-self: stretch; }
.st-key-g-top button { min-width: 40px; min-height: 40px; padding: 0; color: #4E5968 !important; }
.g-prog { display: flex; align-items: center; gap: 0.75rem; font-size: 0.9rem; font-weight: 650; color: #4E5968; font-variant-numeric: tabular-nums; white-space: nowrap; }
.g-prog .g-bar { flex: 1; }
.st-key-g-cta, .st-key-g-sheet { position: fixed; left: 0; right: 0; bottom: 0; z-index: 1001; background: #fff; width: auto !important;
  padding: 12px max(16px, calc(50vw - 224px)) calc(12px + env(safe-area-inset-bottom)); }
.st-key-g-cta { border-top: 1px solid #E5E8EB; }
.st-key-g-cta button, .st-key-g-sheet button { min-height: 46px; border-radius: 12px; }
.st-key-g-cta button p, .st-key-g-sheet button p { font-size: 15px; font-weight: 700; }
.st-key-g-sheet { border-radius: 20px 20px 0 0; padding-top: 1.3rem; box-shadow: 0 -10px 30px rgba(25, 31, 40, 0.16); gap: 0.75rem !important;
  animation: g-up 0.28s cubic-bezier(0.16, 1, 0.3, 1); }
@keyframes g-up { from { transform: translateY(40%); } to { transform: none; } }
@media (prefers-reduced-motion: reduce) { .st-key-g-sheet { animation: none; } }
.g-res { display: flex; align-items: center; gap: 0.5rem; font-size: 1.13rem; font-weight: 750; color: #1B64DA; }
.g-res .mi { font-family: "Material Symbols Rounded"; font-size: 1.55rem; font-weight: 400; line-height: 1; }
.g-res.no { color: #D63A3F; }
.g-why { max-height: 34vh; overflow-y: auto; font-size: 0.95rem; line-height: 1.6; color: #333D4B; }
.g-why b { color: #191F28; } .g-why p { margin: 0 0 0.55rem; } .g-why p:last-child { margin: 0; }
.g-why .a { color: #1B64DA; } .g-why .x { color: #D63A3F; }
/* 문제: 그림 · 질문 · 보기 */
.g-pic { width: 100%; aspect-ratio: 360/150; object-fit: cover; border-radius: 10px; display: block; }
.st-key-g-opts [data-testid="stVerticalBlock"], .st-key-g-opts { gap: 0.6rem !important; }
.st-key-g-opts button, .g-opt { background: #fff !important; border: 2px solid #E5E8EB !important; border-bottom-width: 5px !important; border-radius: 18px !important; min-height: 3.4rem; color: #191F28 !important;
  justify-content: flex-start !important; padding: 0.75rem 1.05rem !important; transition: transform 0.08s; }
.st-key-g-opts button:hover { border-color: #90C2FF !important; } .st-key-g-opts button:active { transform: translateY(3px); border-bottom-width: 2px !important; border-color: #3182F6 !important; background: #E8F3FF !important; }
.st-key-g-opts button > div, .st-key-g-opts button p { text-align: left; justify-content: flex-start; }
.st-key-g-opts button p, .g-opt { font-size: 1rem; font-weight: 600; line-height: 1.4; word-break: keep-all; }
.g-opt { display: flex; align-items: center; box-sizing: border-box; }
.g-list { display: grid; gap: 0.6rem; }
/* 짧은 답은 네 칸, 손님께 하는 말은 말풍선 */
.st-key-g-opts:has([class*="st-key-g_opt_s"]) { display: grid !important; grid-template-columns: 1fr 1fr; } .g-list.s { grid-template-columns: 1fr 1fr; }
[class*="st-key-g_opt_s"] button, .g-list.s .g-opt { min-height: 5rem; justify-content: center !important; } [class*="st-key-g_opt_s"] button > div, [class*="st-key-g_opt_s"] button p, .g-list.s .g-opt { text-align: center !important; justify-content: center !important; }
[class*="st-key-g_opt_s"] button p, .g-list.s .g-opt { font-size: 1.07rem; font-weight: 700; }
[class*="st-key-g_opt_t"] button, .g-list.t .g-opt { border-radius: 20px 20px 6px 20px !important; background: #E8F3FF !important; border-color: #CFE4FF !important; }
.g-opt.right, .g-list.t .g-opt.right { border-color: #3182F6 !important; background: #E8F3FF !important; color: #1B64DA !important; animation: g-pop 0.35s cubic-bezier(0.16, 1, 0.3, 1); }
.g-opt.wrong, .g-list.t .g-opt.wrong { border-color: #D63A3F !important; background: #FDECEC !important; color: #B42318 !important; animation: g-shake 0.3s; }
.g-opt.dim, .g-list.t .g-opt.dim { color: #6B7684 !important; border-color: #F2F4F6 !important; background: #fff !important; }
@keyframes g-pop { 0% { transform: scale(0.96); } 60% { transform: scale(1.02); } 100% { transform: none; } }
@keyframes g-shake { 25% { transform: translateX(-6px); } 75% { transform: translateX(6px); } }
.g-combo { margin-left: auto; font-size: 0.95rem; font-weight: 700; color: #C2410C; background: #FFF4E6; border-radius: 99px; padding: 0.25rem 0.75rem; }
.g-end { text-align: center; padding-top: 1.2rem; } .g-end img { width: 13rem; } .g-end .g-h { font-size: 1.4rem; }
.g-marks { display: flex; justify-content: center; gap: 0.6rem; margin: 1.2rem 0; } .g-marks i { font-style: normal; width: 3rem; height: 3rem; border-radius: 50%; display: grid; place-items: center; font-size: 1.8rem; background: #E8F3FF; color: #1B64DA; } .g-marks i.x { background: #FDECEC; color: #D63A3F; }
@media (prefers-reduced-motion: reduce) { .g-opt.right, .g-opt.wrong { animation: none !important; } .st-key-g-opts button { transition: none; } }
.g-stat { display: grid; grid-template-columns: 1fr auto; }
.g-stat > * { padding: 0.75rem 0; border-bottom: 1px solid #E5E8EB; color: #4E5968; }
.g-stat b { color: #191F28; text-align: right; font-variant-numeric: tabular-nums; }
</style>"""


def _rephraser():
    from views.training import _api_key, _model
    import training_agent as ta
    key = _api_key()
    if not key:
        return None
    return G.openrouter_rephraser(key, _model(), post=lambda u, h, b: ta._post(u, h, b, timeout=20))


# ---------------- 직원 휴대폰 ----------------
def open_lesson():
    st.session_state.g_open = True
    st.session_state.g_review = None


def _close():
    for k in ("g_open", "g_review", "g_fb", "g_daily", "g_combo"):
        st.session_state.pop(k, None)


def _review(cid: str):
    st.session_state.g_review = cid


def _restart(name: str):
    store_db.save_guide(name, G.new_state(G.bank()))
    open_lesson()


def _topic(b, view) -> tuple[str, str]:
    """교육 첫 화면에 보여 줄 (지금 할 것, 버튼 이름)."""
    kind = view["kind"]
    if kind == "done":
        return "교육을 모두 마쳤어요", ""
    if kind == "mock_result":
        return "모의고사 결과가 나왔어요", "결과 보기"
    if view.get("mock"):
        return f"모의고사 {view['n']}번째 문제", "이어서 풀기"
    if kind == "stage_result":
        return f"{view['name']} 단계 결과", "결과 보기"
    return view["concept"].title, "이어서 배우기"


def staff_tab(name: str):
    b = G.bank()
    ss = st.session_state
    stt = store_db.load_guide(name) or G.new_state(b)
    if G.sync(b, stt):
        store_db.save_guide(name, stt)
    st.html(EDU_CSS)
    if ss.get("g_review"):
        return _review_card(b, ss.g_review)
    if ss.get("g_daily"):
        return _daily(b, stt, name)
    if ss.get("g_open"):
        return _lesson(b, stt, name)
    _edu_home(b, stt, name)


STAGE_ICON = {"basic": "waving_hand", "menu": "ramen_dining", "service": "room_service", "label": "label"}


def open_daily():
    st.session_state.g_daily, st.session_state.g_open, st.session_state.g_review = True, False, None
    st.session_state.pop("g_fb", None)


def daily_card(name: str, key: str, go=None):
    """오늘의 3문제 카드 (직원 홈과 교육 첫 화면이 같이 씀)."""
    answers, day = store_db.answers(name), DQ.now_day()
    done, run = DQ.solved(answers, day), DQ.streak(answers, day)
    review = [a for a in store_db.assignments(name, open_only=True)]
    marks = "".join(f'<i class="mi {"o" if d["correct"] else "x"}">{"check" if d["correct"] else "close"}</i>' for d in done) + "".join("<i>·</i>" for _ in range(DQ.N - len(done)))
    if len(done) >= DQ.N:
        sub = f"{run}일째 이어 가고 있어요. 내일 또 만나요!"
    elif review:
        sub = "전에 헷갈렸던 문제를 골라 뒀어요"
    else:
        sub = f"{run}일 연속 기록이 이어지고 있어요" if run else "1분이면 끝나요"
    with st.container(key="g-daily"):
        st.html(f'<div class="dq"><div><div class="t">오늘의 3문제</div><div class="s">{sub}</div></div><div class="pts">{marks}</div></div>')
        if len(done) < DQ.N:
            st.button("이어서 풀기" if done else "풀어 보기", key=key, type="primary", width="stretch", on_click=go or open_daily)


def _edu_home(b, stt, name):
    view = G.current(b, stt)
    passed = {c for c, s in stt["status"].items() if s in G.PASSED}
    total = len(b.concepts)
    run = DQ.streak(store_db.answers(name), DQ.now_day())
    fire = f'<div class="g-fire"><span class="mi">local_fire_department</span>{run}일 연속</div>' if run else ""
    st.html(f'<div class="g-top2"><div><div class="g-h">신입 교육</div><div class="g-sub">{total}개 중 {len(passed)}개를 배웠어요</div></div>{fire}</div>')
    title, button = _topic(b, view)
    with st.container(key="g-now"):
        c = view.get("concept")
        pic = guide_art.picture(c) if c and not view.get("mock") else guide_art.scene("serve")
        where = "모의고사" if view.get("mock") else b.concepts[c.cid].stage if c else ""
        where = next((s.name for s in b.stages if s.sid == where), where) or "신입 교육"
        st.html(f'<div class="g-now"><img alt="" src="{pic}"><div class="k">{escape(where)}</div><div class="t">{escape(title)}</div></div>')
        if button:
            fresh = not stt["seen"] and view["kind"] == "card"
            st.button("교육 시작하기" if fresh else button, type="primary", width="stretch", key="g_start", on_click=open_lesson)
    daily_card(name, "g_daily_go")
    rows = ""
    for i, s in enumerate(b.stages):
        n = sum(1 for c in s.concepts if c in passed)
        over = s.sid in stt["passed_stages"]
        now = stt["mode"] == "learn" and i == stt["stage"]
        rows += (f'<div class="g-node {"done" if over else "now" if now else ""}"><span class="o mi">{"check" if over else STAGE_ICON.get(s.sid, "menu_book")}</span>'
                 f'<div><div class="n">{escape(s.name)}</div><div class="c">{n}/{len(s.concepts)}</div></div></div>')
    last = f'{round(stt["mock_history"][-1]["score"] * 100)}점' if stt["mock_history"] else f"{round(b.pass_mock * 100)}점 이상 합격"
    cls = "done" if stt["mode"] == "done" else "now" if stt["mode"] == "mock" else ""
    st.html(f'<div class="g-map">{rows}<div class="g-node {cls}"><span class="o mi">{"check" if cls == "done" else "trophy"}</span><div><div class="n">모의고사</div><div class="c">{last}</div></div></div></div>')
    with st.expander("라벨 기준표", icon=":material/label:"):          # 근무 중에 바로 찾아볼 수 있게 늘 보여 준다
        st.html(_label_table(label_rules.items()))
    if passed:
        st.html('<div class="sec-t">배운 내용 다시 보기</div>')
        for s in b.stages:
            mine = [c for c in s.concepts if c in passed]
            if mine:
                with st.expander(f"{s.name} {len(mine)}개"):
                    for c in mine:
                        st.button(b.concepts[c].title, key=f"g_rev_{c}", type="tertiary", width="stretch", on_click=_review, args=(c,))
    if view["kind"] == "done":
        with st.expander("처음부터 다시 배우기"):
            st.caption("처음부터 다시 풀면 관리자 화면의 진도도 처음으로 돌아가요.")
            st.button("처음부터 다시", key="g_restart", on_click=_restart, args=(name,))


def _top(done: int, total: int, label: str):
    """배우는 화면 맨 위: 닫기와 진행 막대. 화면이 바뀌면 맨 위부터 보여 준다."""
    st.html(LESSON_CSS)
    with st.container(horizontal=True, vertical_alignment="center", key="g-top"):
        st.button("", icon=":material/close:", type="tertiary", help="교육 첫 화면으로", key="g_close", on_click=_close)
        st.html(f'<div class="g-prog"><div class="g-bar"><i style="width:{round(done / max(total, 1) * 100)}%"></i></div>{escape(label)}</div>', width="stretch")


def _to_top(screen: str):
    st.html(f"<script>/* {escape(screen)} */ document.querySelector('[data-testid=\"stMain\"]')?.scrollTo(0, 0)</script>", unsafe_allow_javascript=True)


def _cta(label: str, key: str, **kw) -> bool:
    with st.container(key="g-cta"):
        return st.button(label, type="primary", width="stretch", key=key, **kw)


def _review_card(b, cid):
    _top(1, 1, "다시 보기")
    if _card_body(b.concepts[cid], "rev", "다 봤어요"):
        _close()
        st.rerun()
    _to_top(f"rev-{cid}")


def _lesson(b, stt, name):
    def save():
        store_db.save_guide(name, stt)

    fb = st.session_state.get("g_fb")
    if fb:
        return _answered(b, fb)
    view = G.current(b, stt)
    kind = view["kind"]
    if kind == "card":
        stage = view["stage"]
        _top(view["done"], view["total"], f"{view['done'] + 1}/{view['total']}")
        if view["review"]:
            st.html('<div class="g-sub">두 번 틀린 내용이에요. 한 번 더 살펴보고 풀어 봐요.</div>')
        if _card_body(view["concept"], stage.sid, "문제 풀기"):
            G.read_card(stt)
            save()
            st.rerun()
        _to_top(f"card-{view['concept'].cid}-{view['review']}")
    elif kind == "question":
        _question(b, stt, view, name, save)
    elif kind in ("stage_result", "mock_result"):
        _result(b, view)
        label = ("다음 단계로" if view["passed"] else "못 넘은 내용 다시 배우기") if kind == "stage_result" else ("교육 마치기" if view["passed"] else "틀린 내용 다시 배우기")
        if _cta(label, "g_cont"):
            G.continue_after_result(b, stt)
            save()
            st.rerun()
        _to_top(f"{kind}-{len(stt['mock_history'])}-{stt['stage']}")
    else:
        _close()
        st.rerun()


def _card_body(c, where: str, end: str) -> bool:
    """학습 카드 한 개념. 다 보고 마지막 버튼을 누르면 True. 그림·라벨이 있는 개념은 눌러 보며 배우고, 나머지는 한 장씩 넘겨 본다."""
    st.html(f'<div class="g-h">{escape(c.title)}</div>')
    if not (c.label or c.scene or c.label_items):
        done = story_card.show(c, f"g_story_{where}_{c.cid}", end)
        st.html(f'<div class="g-src" style="text-align:center">근거: {escape(c.source)}</div>')
        return done
    if c.label:
        label_card.learn(c.label, key=f"g_learn_{where}_{c.cid}")
    elif c.scene:
        tap_scene.learn(c.scene, key=f"g_learn_{where}_{c.cid}")
    st.html('<div class="g-lines">' + "".join(f"<p>{escape(x)}</p>" for x in G.sentences(c.explain)) + "</div>"
            + (_label_table(c.label_items) if c.label_items else "") +
            f'<div class="g-src">근거: {escape(c.source)}</div>')
    return _cta(end, "g_read")


def _label_table(names) -> str:
    """라벨 기준표: 품목 · 구분 · 기한."""
    rows = "".join(f"<tr><th>{escape(i.name)}</th><td>{escape(i.kind)}</td><td>{escape(i.period)}</td></tr>"
                   for i in (label_rules.items()[n] for n in names))
    return f'<table class="g-tab"><thead><tr><th>품목</th><td>구분</td><td>기한</td></tr></thead><tbody>{rows}</tbody></table>'


_COUNTED = ("마리", "개수", "주름", "비율", "제공량")       # 사진을 세어 답하게 되는 문제는 사진 대신 상황 그림을 쓴다


def _head(q, c):
    """문제 위 그림과 질문."""
    pic = ""
    if not q.label and not q.scene:
        src = guide_art.scene(guide_art.BY_CONCEPT.get(c.cid, "serve" if c.stage != "label" else "label")) if any(w in q.text for w in _COUNTED) else guide_art.picture(c)
        pic = f'<img class="g-pic" alt="" src="{src}">'
    st.html(f'{pic}<div class="g-q">{escape(q.text)}</div>')


def _shape(q) -> str:
    """보기 모양: t 말풍선(손님께 하는 말) · s 네 칸(짧은 답) · l 줄."""
    opts = q.options()
    if all(o[:1] in "“\"" for o in opts):
        return "t"
    return "s" if max(map(len, opts)) <= 9 and len(opts) == 4 else "l"


def _ask(q, mode: str) -> str | None:
    """문제를 보여 주고 고른 답을 돌려준다."""
    if q.label:
        return label_card.write(q.label, key=f"g_ask_{mode}_{q.qid}")
    if q.scene:
        return tap_scene.ask(q.scene, key=f"g_ask_{mode}_{q.qid}", show=q.show)
    picked, shape = None, _shape(q)
    with st.container(key="g-opts", gap="small"):
        for i, opt in enumerate(q.options()):
            if st.button(_md(opt), key=f"g_opt_{shape}_{mode}_{q.qid}_{i}", width="stretch"):
                picked = opt
    return picked


def _feedback(c, q, picked, correct, nxt, bar):
    """결과 창에 보여 줄 내용을 준비한다."""
    ss = st.session_state
    ss.g_combo = ss.get("g_combo", 0) + 1 if correct else 0
    text, used = c.explain, False
    if not correct and not q.scene and c.stage != "label":      # 소비기한 설명은 AI 로 다듬지 않는다
        with st.spinner("설명을 준비하고 있어요"):
            text, used = G.explanation(c, picked, q.answer, _rephraser())
    ss.g_fb = {"correct": correct, "next": nxt, "cid": c.cid, "chosen": picked, "qid": q.qid, "text": text, "llm": used, "bar": bar}


def _question(b, stt, view, name, save):
    q = view["question"]
    c = b.concepts[q.qid.split("#")[0]]
    mode = "mock" if view["mock"] else "learn"
    if view["mock"]:
        bar = (view["n"] - 1, view["total"], f"{view['n']}/{view['total']}")
    else:
        bar = (view["done"], view["total"], f"{view['done'] + 1}/{view['total']}")
    _top(*bar)
    if view.get("similar"):
        st.html('<div class="g-sub">비슷한 문제로 한 번 더 해 봐요.</div>')
    _head(q, c)
    picked = _ask(q, mode)
    _to_top(f"q-{mode}-{q.qid}")
    if picked is None:
        return
    res = G.answer(b, stt, picked)
    store_db.log_answer(name, q.qid, mode, res["correct"])
    save()
    if mode == "learn":
        _feedback(res["concept"], q, picked, res["correct"], res["next"], bar)
    st.rerun()


def _daily(b, stt, name):
    """오늘의 3문제: 맞아도 틀려도 바로 결과를 보여 주고, 세 문제를 마치면 기록을 보여 준다."""
    if st.session_state.get("g_fb"):
        return _answered(b, st.session_state.g_fb)
    answers, day = store_db.answers(name), DQ.now_day()
    done = DQ.solved(answers, day)
    nxt = DQ.next_question(b, name, stt, answers, day)
    if nxt is None:
        _top(1, 1, f"{DQ.N}/{DQ.N}")
        run, ok = DQ.streak(answers, day), sum(d["correct"] for d in done)
        st.html(f'<div class="g-end"><img alt="" src="{guide_art.figure("win")}"><div class="g-h">{"다 맞혔어요!" if ok == DQ.N else "오늘 몫을 마쳤어요"}</div>'
                + '<div class="g-marks">' + "".join(f'<i class="mi {"" if d["correct"] else "x"}">{"check" if d["correct"] else "close"}</i>' for d in done) + "</div>"
                + f'<div class="g-fire" style="display:inline-flex"><span class="mi">local_fire_department</span>{run}일 연속</div>'
                + ("" if ok == DQ.N else '<div class="g-sub" style="margin-top:1rem">틀린 문제는 며칠 안에 다시 골라 둘게요.</div>') + "</div>")
        _cta("마치기", "g_daily_end", on_click=_close)
        return _to_top("daily-end")
    c, q, review = nxt
    bar = (len(done), DQ.N, f"{len(done) + 1}/{DQ.N}")
    _top(*bar)
    if review:
        st.html('<div class="g-sub">전에 헷갈렸던 내용이에요.</div>')
    _head(q, c)
    picked = _ask(q, "daily")
    _to_top(f"q-daily-{q.qid}")
    if picked is None:
        return
    DQ.record(name, q, picked == q.answer)
    _feedback(c, q, picked, picked == q.answer, "다음", bar)
    st.rerun()


def _md(text: str) -> str:
    """버튼 글자는 마크다운이라 물결표(2~3회)가 취소선이 되지 않게 한다."""
    return text.replace("~", "\\~")


def _why_lines(q, fb) -> list[str]:
    """맞혔으면 정답이 들어 있는 한 문장만, 틀렸으면 설명 전체."""
    lines = G.sentences(fb["text"])
    if not fb["correct"]:
        return lines
    words = [w.strip("“”\".,?·") for w in q.answer.split()]
    return [max(lines, key=lambda x: sum(len(w) for w in words if w and w in x))]


def _answered(b, fb):
    """푼 문제를 그대로 두고 표시만 한 뒤, 아래에서 결과 창이 올라온다."""
    c = b.concepts[fb["cid"]]
    q = next(x for x in c.questions if x.qid == fb["qid"])
    _top(*fb["bar"])
    _head(q, c)
    if q.label:
        label_card.result(q.label, key=f"g_result_{q.qid}", chosen=fb["chosen"])
        mine = q.label.picks(fb["chosen"])
        bad = [(k, t) for k, t in label_rules.FIELDS if mine[k] != q.label.answer[k]]
        why = "".join(f'<p><b class="{"x" if bad else "a"}">{t}</b><br>{escape(q.label.why[k])}</p>' for k, t in (bad or label_rules.FIELDS))
    elif q.scene:
        sc = G.scenes()[q.scene]
        tap_scene.result(q.scene, key=f"g_result_{q.qid}", right=q.answer, chosen=fb["chosen"])
        why = f'<p><b class="a">{escape(q.answer)}</b><br>{escape(sc.text_of(q.answer))}</p>'
        if not fb["correct"]:
            why += f'<p><b class="x">{escape(fb["chosen"])}</b> (내가 고른 곳)<br>{escape(sc.text_of(fb["chosen"]))}</p>'
    else:
        st.html(f'<div class="g-list {_shape(q)}">' + "".join(f'<div class="g-opt {"right" if o == q.answer else "wrong" if o == fb["chosen"] else "dim"}">{escape(o)}</div>' for o in q.options()) + "</div>")
        why = ("" if fb["correct"] else f'<p><b class="a">{escape(q.answer)}</b></p>') + "".join(f"<p>{escape(x)}</p>" for x in _why_lines(q, fb))
    if fb["llm"]:
        why += '<p class="g-src">설명 문장은 AI 가 매뉴얼 내용으로 다듬었어요.</p>'
    if fb["next"] in ("복습으로", "미통과"):
        why += f'<p class="g-sub">{"이 내용은 이 단계 마지막에 다시 나와요." if fb["next"] == "복습으로" else "이 내용은 단계 결과에서 다시 배워요."}</p>'
    n = st.session_state.get("g_combo", 0)
    combo = f'<span class="g-combo">{n}문제 연속 정답</span>' if n >= 2 else ""
    with st.container(key="g-sheet"):
        st.html(f'<div class="g-res {"" if fb["correct"] else "no"}" role="status"><span class="mi">{"check_circle" if fb["correct"] else "cancel"}</span>'
                f'{"맞았어요" if fb["correct"] else "아쉬워요"}{combo}</div><div class="g-why" style="margin-top:.6rem">{why}</div>')
        if st.button({"유사 문제": "비슷한 문제 풀기"}.get(fb["next"], "다음"), type="primary", width="stretch", key="g_fb_next"):
            del st.session_state["g_fb"]
            st.rerun()
    _to_top(f"a-{fb['qid']}-{fb['chosen']}")


def _result(b, view):
    pct = round(view["score"] * 100)
    _top(1, 1, "결과")
    if view["kind"] == "mock_result":
        head = f"모의고사 {pct}점, 합격이에요" if view["passed"] else f"모의고사 {pct}점이에요"
        sub = "신입 교육을 모두 마쳤어요. 결과는 관리자 화면에도 보여요." if view["passed"] else (
            f"합격은 {round(b.pass_mock * 100)}점부터예요. 가장 많이 틀린 '{b.stages[view['weak_stage']].name}' 단계를 다시 배우고 한 번 더 봐요.")
        rows = [(s.name, f"{round(view['stage_rates'][s.sid] * 100)}%") for s in b.stages]
        failed = []
    else:
        head = f"{view['name']} 단계를 통과했어요" if view["passed"] else "조금만 더 하면 돼요"
        sub = "다음 단계로 넘어갈 수 있어요." if view["passed"] else f"{round(b.pass_stage * 100)}% 이상이면 통과예요. 못 넘은 내용만 다시 배워요."
        rows = [("통과한 내용", f"{pct}%")] + ([("한 번에 맞힌 비율", f"{round(view['first_rate'] * 100)}%")] if view["first_rate"] is not None else [])
        failed = [b.concepts[x].title for x in view["failed"]]
    if view["passed"]:
        st.html(f'<div class="g-end"><img alt="" src="{guide_art.figure("win")}"></div>')
    st.html(f'<div class="g-h">{escape(head)}</div><div class="g-sub" style="margin:.4rem 0 1rem">{escape(sub)}</div>'
            '<div class="g-stat">' + "".join(f"<span>{escape(k)}</span><b>{v}</b>" for k, v in rows) + "</div>")
    if failed:
        st.html('<div class="sec-t">아직 못 넘은 내용</div><div class="g-lines">' + "".join(f"<p>{escape(x)}</p>" for x in failed) + "</div>")


# ---------------- 관리자 ----------------
def review_sheet(b: G.Bank, n: int = REVIEW_N, seed: int = 7) -> str:
    """매장 경험자 검토용 문항 n개 (단계 비율대로 뽑음). CSV 문자열."""
    rnd = random.Random(seed)
    pool = [(c, q) for c in b.concepts.values() for q in c.questions]
    by_stage = {s.sid: [p for p in pool if p[0].stage == s.sid] for s in b.stages}
    picked = []
    for sid, items in by_stage.items():
        k = round(n * len(items) / len(pool))
        picked += rnd.sample(items, min(k, len(items)))
    picked = picked[:n] if len(picked) >= n else picked + rnd.sample([p for p in pool if p not in picked], n - len(picked))
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["번호", "단계", "개념", "문항", "정답", "오답1", "오답2", "오답3", "근거", "검토(맞음/틀림)", "틀린 이유"])
    names = {s.sid: s.name for s in b.stages}
    for i, (c, q) in enumerate(picked, 1):
        wrong = (list(q.wrong) + ["", "", ""])[:3]      # 그림을 누르는 문항은 다른 자리 이름 3개까지만 적는다
        w.writerow([i, names[c.stage], c.title, q.text, q.answer, *wrong, c.source, "", ""])
    return buf.getvalue()


@register("hr.guide")
def guide_progress(leaf: Leaf):
    b = G.bank()
    if b.problems:
        st.warning("문항 파일 점검에서 문제가 있어요: " + " / ".join(b.problems[:5]))
    rows = store_db.guide_all()
    names = sorted(set(rows) | store_db.names_with_pin())
    lead("직원 휴대폰 '교육' 탭의 진도예요.",
         f"단계 {len(b.stages)}개({' → '.join(s.name for s in b.stages)}) → 모의고사(합격 {round(b.pass_mock * 100)}점). "
         f"문항 {sum(len(c.questions) for c in b.concepts.values())}개, 모두 매뉴얼·신입 시험지·라벨 기준표 근거가 있어요.", ":material/school:", key="guide")
    if not names:
        return no_data("아직 교육을 시작한 직원이 없어요. 직원 접속 번호를 만들면 휴대폰에서 교육을 시작할 수 있어요.")
    table = []
    for n in names:
        state, at = rows.get(n, (None, ""))
        s = G.summary(b, state)
        table.append({"이름": n, "진행": s["진행"], "수료": "수료" if s["완료"] else "",
                      "통과 단계": f"{s['통과 단계']}/{len(b.stages)}",
                      "한 번에 맞힌 비율": None if s["1차 정답률"] is None else round(s["1차 정답률"] * 100),
                      "모의고사": None if s["모의고사"] is None else round(s["모의고사"] * 100),
                      "복습 필요": ", ".join(s["복습 필요"]), "마지막 학습": at})
    t = pd.DataFrame(table)
    done = int((t["수료"] == "수료").sum())
    first = t["한 번에 맞힌 비율"].dropna()
    review = t[t["복습 필요"] != ""]
    kpis([("교육 대상", f"{len(t)}명", None), ("수료", f"{done}명", f"{len(t) - done}명 진행 중"),
          ("한 번에 맞힌 비율", f"{first.mean():.0f}%" if len(first) else "-", "평균"),
          ("복습 필요", f"{len(review)}명", None)], key="guide")
    st.dataframe(t, hide_index=True, width="stretch",
                 column_config={"한 번에 맞힌 비율": st.column_config.NumberColumn(format="%d%%"),
                                "모의고사": st.column_config.NumberColumn(format="%d점")})

    stats = store_db.answer_stats()
    if stats:
        qtext = {q.qid: (c.title, q.text) for c in b.concepts.values() for q in c.questions}
        hard = [{"개념": qtext[r["qid"]][0], "문항": qtext[r["qid"]][1], "푼 횟수": r["n"], "정답률": round(r["rate"] * 100)}
                for r in stats if r["qid"] in qtext and r["n"] >= 2][:5]
        if hard:
            st.markdown("**자주 틀리는 문항**")
            st.dataframe(pd.DataFrame(hard), hide_index=True, width="stretch",
                         column_config={"정답률": st.column_config.NumberColumn(format="%d%%")})

    with st.expander("문항 검토지 (매장 경험자용)"):
        st.caption(f"단계 비율대로 {REVIEW_N}문항을 뽑아요. 검토 칸에 맞음/틀림을 적어 주세요.")
        st.download_button("검토지 내려받기 (CSV)", review_sheet(b).encode("utf-8-sig"), "ORDO_문항검토지.csv", "text/csv")
