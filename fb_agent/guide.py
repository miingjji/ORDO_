"""ORDO Guide: 신입 홀 직원 단계 학습 (Streamlit 비의존).

단계: 기본(인사·기물·매장) → 메뉴 → 서비스(화법) → 모의고사. 문항은 data/guide/문항.json (개념마다 기본·유사 2문항).
분기와 채점은 아래 코드 규칙만으로 정한다. LLM 은 오답 설명 문장을 다듬는 데에만 쓰고, 실패하면 미리 쓴 설명을 그대로 보여 준다.

한 개념의 흐름
  학습 카드 → 기본 문항
    맞힘                     → 통과(1차), 다음 개념
    처음 틀림               → 설명을 다시 보여 주고 유사 문항
      유사 문항 맞힘        → 통과(2차)
      유사 문항도 틀림      → '복습' 표시, 단계 끝에 카드부터 다시 (기본 문항)
        복습에서 맞힘       → 통과(복습)
        복습에서도 틀림     → 미통과
단계 끝: 통과한 개념 비율이 단계통과(0.8) 이상이면 다음 단계, 아니면 미통과 개념만 다시.
세 단계를 다 통과하면 모의고사(개념마다 1문항, 아직 안 본 문항 먼저, 풀이 중 정답 안내 없음).
  모의고사통과(0.7) 이상 → 수료. 미만 → 정답률이 가장 낮은 단계의 틀린 개념을 다시 학습한 뒤 모의고사 재응시.

상태(state)는 JSON 으로 저장할 수 있는 dict 이고 store_db 에 직원별로 저장한다.
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

BANK_PATH = Path(__file__).resolve().parent / "data" / "guide" / "문항.json"
IMG_DIR = BANK_PATH.parent / "img"

FIRST, SECOND, REVIEWED, FAILED, NEEDS_REVIEW = "1차", "2차", "복습 통과", "미통과", "복습 필요"
PASSED = (FIRST, SECOND, REVIEWED)


# ---------------- 문항 ----------------
@dataclass(frozen=True)
class Question:
    qid: str
    text: str
    answer: str
    wrong: tuple[str, ...]
    image: str | None = None         # 문제용 그림 (정답 글자를 지운 그림)

    def options(self, seed: str = "") -> list[str]:
        """보기 순서는 문항마다 고정(같은 직원이 다시 봐도 같은 순서)."""
        opts = [self.answer, *self.wrong]
        random.Random(self.qid + seed).shuffle(opts)
        return opts


@dataclass(frozen=True)
class Concept:
    cid: str
    title: str
    stage: str
    explain: str
    questions: tuple[Question, ...]
    manual: str | None = None        # 매뉴얼 제목 일부 (docs/매뉴얼_텍스트.md '## ' 제목)
    page: str | None = None          # 찾은 매뉴얼 쪽
    manual_title: str | None = None
    manual_text: str | None = None
    sheet: str | None = None         # 신입 교육 시험지 번호
    image: str | None = None

    @property
    def source(self) -> str:
        parts = []
        if self.page:
            where = "" if self.page.startswith("쪽번호") else f" {self.page}"
            parts.append(f"매뉴얼{where} · {self.manual_title.split(' — ')[-1]}")
        if self.sheet:
            parts.append(f"신입 교육 시험지 {self.sheet}")
        return " / ".join(parts)


@dataclass(frozen=True)
class Stage:
    sid: str
    name: str
    concepts: tuple[str, ...]


@dataclass
class Bank:
    stages: tuple[Stage, ...]
    concepts: dict[str, Concept]
    pass_stage: float
    pass_mock: float
    problems: list[str] = field(default_factory=list)

    def stage_of(self, cid: str) -> int:
        return next(i for i, s in enumerate(self.stages) if cid in s.concepts)


def _resolve(key: str | None, chunks) -> tuple:
    if not key:
        return None, None, None, None
    hits = [c for c in chunks if key in c.title]
    if len(hits) != 1:
        return None, None, None, f"매뉴얼 제목 '{key}' 를 {len(hits)}곳에서 찾음"
    return hits[0].page, hits[0].title, hits[0].text, None


def load_bank(path: Path = BANK_PATH, chunks=None) -> Bank:
    if chunks is None:
        import training_agent
        chunks = training_agent.manual_chunks()
    raw = json.loads(path.read_text(encoding="utf-8"))
    stages, concepts, problems = [], {}, []
    for st in raw["단계"]:
        ids = []
        for c in st["개념"]:
            page, mtitle, mtext, err = _resolve(c.get("근거"), chunks)
            if err:
                problems.append(f"{c['id']}: {err}")
            qs = tuple(Question(f"{c['id']}#{i}", q["q"], q["정답"], tuple(q["오답"]), q.get("그림")) for i, q in enumerate(c["문항"]))
            concepts[c["id"]] = Concept(c["id"], c["제목"], st["id"], c["설명"], qs, c.get("근거"), page, mtitle, mtext,
                                        c.get("시험지"), c.get("그림"))
            ids.append(c["id"])
        stages.append(Stage(st["id"], st["이름"], tuple(ids)))
    bank = Bank(tuple(stages), concepts, float(raw["단계통과"]), float(raw["모의고사통과"]), problems)
    bank.problems += check_bank(bank)
    return bank


@lru_cache(maxsize=1)
def bank() -> Bank:
    return load_bank()


def check_bank(b: Bank) -> list[str]:
    """문항 품질 규칙: 근거 있음, 기본·유사 2문항, 보기 4개, 보기 중복 없음, 정답이 오답에 섞이지 않음, 그림 파일 있음."""
    out = []
    for c in b.concepts.values():
        if not (c.page or c.sheet):
            out.append(f"{c.cid}: 매뉴얼·시험지 근거가 없음")
        if len(c.questions) != 2:
            out.append(f"{c.cid}: 문항이 {len(c.questions)}개 (기본·유사 2개여야 함)")
        for q in c.questions:
            opts = [q.answer, *q.wrong]
            if len(opts) != 4 or len(set(opts)) != 4:
                out.append(f"{q.qid}: 보기 4개가 서로 달라야 함")
            if q.image and not (IMG_DIR / q.image).exists():
                out.append(f"{q.qid}: 문제 그림 {q.image} 없음")
        if c.image and not (IMG_DIR / c.image).exists():
            out.append(f"{c.cid}: 그림 {c.image} 없음")
    return out


# ---------------- 상태 ----------------
def new_state(b: Bank) -> dict:
    st = {"mode": "learn", "stage": 0, "status": {}, "seen": {}, "review": [], "queue": list(b.stages[0].concepts),
          "cur": None, "result": None, "first_try": {}, "passed_stages": [], "mock": None, "mock_history": []}
    _advance(st)
    return st


def _advance(st: dict) -> None:
    """다음 개념을 카드부터 시작한다. 큐가 비면 단계 결과(또는 모의고사 결과)를 만든다."""
    if st["queue"]:
        cid = st["queue"].pop(0)
        st["cur"] = {"cid": cid, "phase": "card", "variant": 0, "tries": 0, "review": cid in st["review"]}
    else:
        st["cur"] = None


def current(b: Bank, st: dict) -> dict:
    """지금 화면에 보여 줄 것. kind: card / question / stage_result / mock_result / done."""
    if st["mode"] == "done":
        return {"kind": "done", "score": st["mock_history"][-1]["score"]}
    if st["mode"] == "mock":
        m = st["mock"]
        if m["pos"] >= len(m["items"]):
            return {"kind": "mock_result", **st["mock_history"][-1]}
        cid, v = m["items"][m["pos"]]
        q = b.concepts[cid].questions[v]
        return {"kind": "question", "mock": True, "concept": b.concepts[cid], "question": q, "options": q.options(),
                "n": m["pos"] + 1, "total": len(m["items"])}
    if st["cur"] is None:
        return {"kind": "stage_result", **st["result"]}
    cur = st["cur"]
    c = b.concepts[cur["cid"]]
    stage = b.stages[st["stage"]]
    done = sum(1 for x in stage.concepts if st["status"].get(x) in PASSED)
    base = {"concept": c, "stage": stage, "review": cur["review"], "done": done, "total": len(stage.concepts)}
    if cur["phase"] == "card":
        return {"kind": "card", **base}
    q = c.questions[cur["variant"]]
    return {"kind": "question", "mock": False, "question": q, "options": q.options(), "similar": cur["variant"] == 1, **base}


def read_card(st: dict) -> None:
    if st["cur"] and st["cur"]["phase"] == "card":
        st["cur"]["phase"] = "q"


def answer(b: Bank, st: dict, choice: str) -> dict:
    """보기를 고른다. 돌려주는 값: correct, 정답, (학습 중이면) 설명·근거·다음 안내. 모의고사에서는 정답을 알려 주지 않는다."""
    if st["mode"] == "mock":
        return _answer_mock(b, st, choice)
    cur = st["cur"]
    if cur is None or cur["phase"] != "q":
        raise ValueError("지금은 답할 문항이 없어요.")
    cid = cur["cid"]
    c = b.concepts[cid]
    q = c.questions[cur["variant"]]
    ok = choice == q.answer
    st["seen"].setdefault(cid, [])
    if cur["variant"] not in st["seen"][cid]:
        st["seen"][cid].append(cur["variant"])
    if cur["tries"] == 0 and not cur["review"]:
        st["first_try"][cid] = ok
    fb = {"correct": ok, "정답": q.answer, "concept": c, "chosen": choice}
    if ok:
        st["status"][cid] = REVIEWED if cur["review"] else (FIRST if cur["tries"] == 0 else SECOND)
        fb["next"] = "다음"
        _advance(st)
    elif cur["review"]:
        st["status"][cid] = FAILED
        fb["next"] = "미통과"
        _advance(st)
    elif cur["tries"] == 0:
        cur.update(tries=1, variant=1)                    # 재설명 + 유사 문제
        fb["next"] = "유사 문제"
    else:
        st["status"][cid] = NEEDS_REVIEW
        st["review"].append(cid)
        st["queue"].append(cid)                           # 단계 끝에 카드부터 다시
        fb["next"] = "복습으로"
        _advance(st)
    if st["cur"] is None and st["mode"] == "learn":
        _finish_round(b, st)
    return fb


def _finish_round(b: Bank, st: dict) -> None:
    stage = b.stages[st["stage"]]
    passed = [x for x in stage.concepts if st["status"].get(x) in PASSED]
    score = len(passed) / len(stage.concepts)
    firsts = [st["first_try"].get(x) for x in stage.concepts if x in st["first_try"]]
    ok = score >= b.pass_stage
    st["result"] = {"stage": stage.sid, "name": stage.name, "score": score, "passed": ok,
                    "first_rate": (sum(firsts) / len(firsts)) if firsts else None,
                    "failed": [x for x in stage.concepts if x not in passed]}


def continue_after_result(b: Bank, st: dict) -> None:
    """단계 결과 화면에서 '계속'을 누르면: 통과면 다음 단계(또는 모의고사), 미통과면 못 넘은 개념만 다시."""
    if st["mode"] == "mock":
        h = st["mock_history"][-1]
        if h["passed"]:
            st["mode"] = "done"
            return
        weak = h["weak_stage"]
        st.update(mode="learn", stage=weak, mock=None)
        _retry(st, h["wrong_by_stage"][str(weak)])
        return
    r = st["result"]
    if not r["passed"]:
        _retry(st, r["failed"])
        return
    if r["stage"] not in st["passed_stages"]:
        st["passed_stages"].append(r["stage"])
    nxt = next((i for i, s in enumerate(b.stages) if s.sid not in st["passed_stages"]), None)
    if nxt is None:
        _start_mock(b, st)
    else:
        st.update(stage=nxt, result=None, queue=list(b.stages[nxt].concepts))
        _advance(st)


def _retry(st: dict, cids: list[str]) -> None:
    for x in cids:
        st["status"].pop(x, None)
        if x in st["review"]:
            st["review"].remove(x)
    st["result"] = None
    st["queue"] = list(cids)
    _advance(st)


def _start_mock(b: Bank, st: dict) -> None:
    items = []
    for s in b.stages:
        for cid in s.concepts:
            seen = st["seen"].get(cid, [])
            v = next((i for i in range(len(b.concepts[cid].questions)) if i not in seen), 0)
            items.append([cid, v])
    st.update(mode="mock", cur=None, result=None, mock={"items": items, "pos": 0, "answers": {}})


def _answer_mock(b: Bank, st: dict, choice: str) -> dict:
    m = st["mock"]
    cid, v = m["items"][m["pos"]]
    ok = choice == b.concepts[cid].questions[v].answer
    m["answers"][cid] = ok
    m["pos"] += 1
    if m["pos"] >= len(m["items"]):
        score = sum(m["answers"].values()) / len(m["items"])
        by = {}
        for i, s in enumerate(b.stages):
            res = [m["answers"][x] for x in s.concepts]
            by[i] = (sum(res) / len(res), [x for x in s.concepts if not m["answers"][x]])
        weak = min(by, key=lambda i: (by[i][0], i))
        st["mock_history"].append({"score": score, "passed": score >= b.pass_mock, "weak_stage": weak,
                                   "stage_rates": {b.stages[i].sid: r for i, (r, _) in by.items()},
                                   "wrong_by_stage": {str(i): w for i, (_, w) in by.items()}})
    return {"correct": ok, "mock": True}      # 화면에는 정답 여부를 보여 주지 않는다


def completed(st: dict | None) -> bool:
    return bool(st) and st.get("mode") == "done"


def summary(b: Bank, st: dict | None) -> dict:
    """관리자 진도표 한 줄."""
    if not st:
        return {"진행": "시작 전", "완료": False, "복습 필요": [], "모의고사": None, "1차 정답률": None, "통과 단계": 0}
    firsts = list(st["first_try"].values())
    weak = [b.concepts[c].title for c, s in st["status"].items() if s in (NEEDS_REVIEW, FAILED) and c in b.concepts]
    if st["mode"] == "done":
        prog = "수료"
    elif st["mode"] == "mock":
        prog = f"모의고사 {st['mock']['pos']}/{len(st['mock']['items'])}"
    else:
        s = b.stages[st["stage"]]
        prog = f"{st['stage'] + 1}단계 {s.name}"
    last = st["mock_history"][-1]["score"] if st["mock_history"] else None
    return {"진행": prog, "완료": completed(st), "통과 단계": len(st["passed_stages"]),
            "1차 정답률": (sum(firsts) / len(firsts)) if firsts else None, "복습 필요": weak,
            "모의고사": last, "모의고사 횟수": len(st["mock_history"])}


# ---------------- 오답 설명 (LLM 선택) ----------------
def explanation(c: Concept, chosen: str, answer_text: str, rephrase=None) -> tuple[str, bool]:
    """틀렸을 때 보여 줄 설명. rephrase(prompt)->str 가 있으면 다듬은 문장을, 실패·과장·너무 길면 미리 쓴 설명을 쓴다.
    돌려주는 값: (문장, LLM 으로 다듬었는지)."""
    base = c.explain
    if rephrase is None:
        return base, False
    prompt = ("신입 홀 직원이 퀴즈에서 틀렸어요. 아래 '근거' 안의 내용만 써서, 왜 정답이 맞는지 존댓말 두세 문장으로 설명해 주세요. "
              "근거에 없는 사실은 쓰지 마세요.\n"
              f"문항 주제: {c.title}\n고른 답: {chosen}\n정답: {answer_text}\n근거: {base}")
    try:
        out = (rephrase(prompt) or "").strip()
    except Exception:
        return base, False
    if not out or len(out) > 400 or answer_text.strip('"“”')[:6] not in out.replace('"', ""):
        return base, False      # 정답 문구를 담지 않은 설명은 믿지 않는다
    return out, True


def openrouter_rephraser(api_key: str, model: str | None = None, post=None):
    import training_agent as ta
    post = post or ta._post
    model = model or ta.MODEL

    def call(prompt: str) -> str:
        status, data = post(ta.OPENROUTER_URL, {"Authorization": f"Bearer {api_key}", "X-Title": "ORDO Guide"},
                            {"model": model, "max_tokens": 400, "messages": [{"role": "user", "content": prompt}]})
        if status != 200:
            raise RuntimeError(status)
        return ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    return call
