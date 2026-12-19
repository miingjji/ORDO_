"""Guide 화면: 직원 휴대폰 '교육' 탭(단계 학습·모의고사)과 관리자 '신입 교육 진도'."""
import csv
import io
import random

import pandas as pd
import streamlit as st

import guide as G
from style import ACCENT, LINE
import store_db
from menu import Leaf
from views import register
from views.common import lead, kpis, no_data

REVIEW_N = 30          # 매장 경험자 검토용으로 뽑는 문항 수
OPTION_CSS = f"""<style>
.stMainBlockContainer .st-key-g-opts button[kind="secondary"] {{ background: #fff !important; border: 1px solid {LINE} !important; border-radius: 10px; min-height: 3.2rem; color: #191F28 !important; font-weight: 500;
  justify-content: flex-start; padding: 0.7rem 1rem; }}
.stMainBlockContainer .st-key-g-opts button[kind="secondary"]:hover {{ border-color: {ACCENT} !important; color: {ACCENT} !important; }}
.st-key-g-opts button p {{ text-align: left; }}
</style>"""


def _rephraser():
    from views.training import _api_key, _model
    import training_agent as ta
    key = _api_key()
    if not key:
        return None
    return G.openrouter_rephraser(key, _model(), post=lambda u, h, b: ta._post(u, h, b, timeout=20))


# ---------------- 직원 휴대폰 ----------------
def staff_tab(name: str):
    b = G.bank()
    ss = st.session_state
    stt = store_db.load_guide(name) or G.new_state(b)

    def save():
        store_db.save_guide(name, stt)

    fb = ss.get("g_fb")
    if fb:
        return _feedback(fb)
    view = G.current(b, stt)
    kind = view["kind"]
    if kind == "card":
        _card(view)
        if st.button("문제 풀기", type="primary", width="stretch", key="g_read"):
            G.read_card(stt)
            save()
            st.rerun()
    elif kind == "question":
        _question(b, stt, view, name, save)
    elif kind == "stage_result":
        _stage_result(view)
        label = "다음 단계로" if view["passed"] else "못 넘은 개념 다시 풀기"
        if st.button(label, type="primary", width="stretch", key="g_cont"):
            G.continue_after_result(b, stt)
            save()
            st.rerun()
    elif kind == "mock_result":
        pct = round(view["score"] * 100)
        st.markdown(f"#### 모의고사 {pct}점")
        if view["passed"]:
            st.success(f"합격이에요 (합격선 {round(b.pass_mock * 100)}점). 교육을 모두 마쳤어요.")
        else:
            weak = b.stages[view["weak_stage"]].name
            st.error(f"합격선 {round(b.pass_mock * 100)}점에 못 미쳤어요. 가장 많이 틀린 '{weak}' 단계에서 틀린 문제를 복습한 뒤 다시 봐요.")
        st.caption(" · ".join(f"{s.name} {round(view['stage_rates'][s.sid] * 100)}%" for s in b.stages))
        if st.button("확인", type="primary", width="stretch", key="g_mock_ok"):
            G.continue_after_result(b, stt)
            save()
            st.rerun()
    else:
        st.markdown("#### 교육 수료")
        st.success(f"모의고사 {round(view['score'] * 100)}점으로 신입 교육을 마쳤어요. 결과는 관리자 화면에 반영됐어요.")
        with st.expander("다시 공부하기"):
            st.caption("처음부터 다시 풀면 관리자 화면의 진도도 처음으로 돌아가요.")
            if st.button("처음부터 다시", key="g_restart"):
                store_db.save_guide(name, G.new_state(b))
                st.rerun()


def _progress(view):
    stage = view["stage"]
    st.caption(f"{stage.name} · {view['done']}/{view['total']}" + (" · 복습" if view.get("review") else ""))
    st.progress(view["done"] / view["total"])


def _source(c):
    st.caption(f"근거: {c.source}")


def _card(view):
    c = view["concept"]
    _progress(view)
    st.markdown(f"#### {c.title}")
    if view["review"]:
        st.warning("두 번 틀린 개념이에요. 설명을 다시 읽고 풀어 봐요.")
    st.markdown(c.explain)
    if c.image:
        st.image(str(G.IMG_DIR / c.image), width="stretch")
    _source(c)


def _question(b, stt, view, name, save):
    q = view["question"]
    if view["mock"]:
        st.caption(f"모의고사 {view['n']}/{view['total']} · 다 풀면 점수를 알려 드려요")
        st.progress((view["n"] - 1) / view["total"])
    else:
        _progress(view)
        if view["similar"]:
            st.caption("비슷한 문제를 한 번 더 풀어 봐요")
    st.markdown(f"**{q.text}**")
    if q.image:
        st.image(str(G.IMG_DIR / q.image), width="stretch")
    st.html(OPTION_CSS)
    opts = st.container(key="g-opts", gap="small")
    for i, opt in enumerate(view["options"]):
        if opts.button(opt, key=f"g_opt_{q.qid}_{i}", width="stretch"):
            mode = "mock" if view["mock"] else "learn"
            res = G.answer(b, stt, opt)
            store_db.log_answer(name, q.qid, mode, res["correct"])
            save()
            if mode == "learn":
                text, used = (G.explanation(res["concept"], opt, res["정답"], _rephraser()) if not res["correct"]
                              else (res["concept"].explain, False))
                st.session_state.g_fb = {"correct": res["correct"], "answer": res["정답"], "next": res["next"],
                                         "cid": res["concept"].cid, "text": text, "llm": used}
            st.rerun()


def _feedback(fb):
    c = G.bank().concepts[fb["cid"]]
    if fb["correct"]:
        st.success("맞았어요.")
    else:
        st.error(f"정답: {fb['answer']}")
        st.markdown(fb["text"])
        if fb["llm"]:
            st.caption("설명 문장은 AI 가 매뉴얼 내용으로 다듬었어요.")
        if c.image:
            st.image(str(G.IMG_DIR / c.image), width="stretch")
        _source(c)
        if fb["next"] == "복습으로":
            st.info("이 개념은 이 단계 마지막에 다시 나와요.")
        elif fb["next"] == "미통과":
            st.info("이 개념은 단계 결과에서 다시 풀게 돼요.")
    label = {"유사 문제": "비슷한 문제 풀기"}.get(fb["next"], "다음")
    if st.button(label, type="primary", width="stretch", key="g_fb_next"):
        del st.session_state["g_fb"]
        st.rerun()


def _stage_result(view):
    b = G.bank()
    st.markdown(f"#### {view['name']} 결과")
    st.metric("통과한 개념", f"{round(view['score'] * 100)}%",
              help=f"다음 단계로 가려면 {round(b.pass_stage * 100)}% 이상")
    if view["first_rate"] is not None:
        st.caption(f"한 번에 맞힌 비율 {round(view['first_rate'] * 100)}%")
    if view["passed"]:
        st.success("이 단계를 통과했어요.")
    else:
        st.error("아직 통과 기준에 못 미쳤어요. 못 넘은 개념만 다시 풀어요.")
    if view["failed"]:
        st.caption("못 넘은 개념: " + ", ".join(b.concepts[x].title for x in view["failed"]))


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
        w.writerow([i, names[c.stage], c.title, q.text, q.answer, *q.wrong, c.source, "", ""])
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
         f"문항 {sum(len(c.questions) for c in b.concepts.values())}개, 모두 매뉴얼·신입 시험지 근거가 있어요.", ":material/school:", key="guide")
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
