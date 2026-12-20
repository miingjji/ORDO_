"""ORDO Guide: 신입 홀 직원 단계 학습 (Streamlit 비의존).

단계: 기본(인사·기물·매장) → 메뉴 → 서비스(화법) → 라벨(소비기한) → 모의고사. 문항은 data/guide/문항.json (개념마다 기본·유사 2문항).
분기와 채점은 아래 코드 규칙만으로 정한다. LLM 은 오답 설명 문장을 다듬는 데에만 쓰고, 실패하면 미리 쓴 설명을 그대로 보여 준다.

그림이 있는 개념은 그림.json 의 장면으로 가르친다. 학습 카드에서 그림의 자리를 눌러 설명을 읽고, 문항도 매장 상황을 준 뒤
그림에서 알맞은 자리를 누르게 한다 (정답 = 자리 이름, 틀리면 누른 자리와 맞는 자리의 설명을 함께 보여 준다).

라벨 문항은 보기를 고르지 않고 빈 라벨의 칸을 채운다. 정답은 label_rules 가 매장 기준표(라벨.json)로 계산한다.

한 개념의 흐름
  학습 카드 → 기본 문항
    맞힘                     → 통과(1차), 다음 개념
    처음 틀림               → 설명을 다시 보여 주고 유사 문항
      유사 문항 맞힘        → 통과(2차)
      유사 문항도 틀림      → '복습' 표시, 단계 끝에 카드부터 다시 (기본 문항)
        복습에서 맞힘       → 통과(복습)
        복습에서도 틀림     → 미통과
단계 끝: 통과한 개념 비율이 단계통과(0.8) 이상이면 다음 단계, 아니면 미통과 개념만 다시.
모든 단계를 통과하면 모의고사(개념마다 1문항, 아직 안 본 문항 먼저, 풀이 중 정답 안내 없음).
  모의고사통과(0.7) 이상 → 수료. 미만 → 정답률이 가장 낮은 단계의 틀린 개념을 다시 학습한 뒤 모의고사 재응시.

상태(state)는 JSON 으로 저장할 수 있는 dict 이고 store_db 에 직원별로 저장한다.
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import label_rules

BANK_PATH = Path(__file__).resolve().parent / "data" / "guide" / "문항.json"
SCENE_PATH = BANK_PATH.parent / "그림.json"
IMG_DIR = BANK_PATH.parent / "img"

FIRST, SECOND, REVIEWED, FAILED, NEEDS_REVIEW = "1차", "2차", "복습 통과", "미통과", "복습 필요"
PASSED = (FIRST, SECOND, REVIEWED)


# ---------------- 그림 장면 ----------------
@dataclass(frozen=True)
class Spot:
    name: str
    box: tuple[float, ...] | None    # 왼쪽, 위, 폭, 높이 (사진·글자 칸은 없음)
    text: str
    round: bool = False
    decoy: bool = False              # 문제에만 나오는 틀린 자리
    background: bool = False         # 학습에만 나오는 자리
    photo: str | None = None         # 칸에 쓰는 사진 파일


@dataclass(frozen=True)
class Scene:
    sid: str
    image: str | None
    spots: tuple[Spot, ...]
    guide: str
    area: tuple[float, ...] | None   # 잘라 쓸 범위 (칸 배열이면 없음)
    columns: int                     # 0 이면 그림 한 장, 아니면 사진 칸 수
    captions: bool                   # 문제에서도 이름을 보여 준다 (이름이 정답이 아닌 장면)
    ask_dots: bool
    erase: tuple = ()
    max_width: int | None = None
    learn_captions: bool = False     # 학습에서만 이름을 보여 준다
    zoom: bool = False               # 고른 사진을 크게 보여 준다
    base_w: int = 1623               # 좌표를 적을 때의 그림 폭. 0 이면 원본 폭 그대로

    def choices(self) -> list[str]:
        """문제에서 누를 수 있는 자리 이름."""
        return list(dict.fromkeys(s.name for s in self.spots if not s.background))

    def text_of(self, name: str) -> str:
        return next(s.text for s in self.spots if s.name == name)


@lru_cache(maxsize=1)
def scenes() -> dict[str, Scene]:
    raw = json.loads(SCENE_PATH.read_text(encoding="utf-8"))["장면"]
    out = {}
    for sid, r in raw.items():
        spots = tuple(Spot(s["이름"], tuple(s["위치"]) if "위치" in s else None, s["설명"], s.get("모양") == "원", s.get("함정", False),
                           s.get("배경", False), s.get("사진"))
                      for s in r["자리"])
        out[sid] = Scene(sid, r.get("그림"), spots, r["안내"], tuple(r["범위"]) if "범위" in r else None, r.get("배열", 0),
                         r.get("이름표", False), r.get("문제모양") == "점", tuple(tuple(x) for x in r.get("지우기", [])),
                         r.get("최대폭"), r.get("이름표", False) or r.get("학습이름표", False), r.get("크게", False), r.get("기준폭", 1623))
    return out


def check_scenes() -> list[str]:
    """장면 규칙: 그림 파일 있음, 자리마다 설명 있음, 자리가 잘라 쓰는 범위 안에 있음."""
    out = []
    for sc in scenes().values():
        if sc.image and not (IMG_DIR / sc.image).exists():
            out.append(f"장면 {sc.sid}: 그림 {sc.image} 없음")
        if not sc.area and not sc.columns:
            out.append(f"장면 {sc.sid}: 범위가 없음")
        for s in sc.spots:
            if s.photo and not (IMG_DIR / s.photo).exists():
                out.append(f"장면 {sc.sid}: 사진 {s.photo} 없음")
            if not s.text:
                out.append(f"장면 {sc.sid}: {s.name} 설명 없음")
            if sc.area:
                (x, y, w, h), (ax, ay, aw, ah) = s.box, sc.area
                if x < ax or y < ay or x + w > ax + aw or y + h > ay + ah:
                    out.append(f"장면 {sc.sid}: {s.name} 자리가 범위 밖")
    return out


# ---------------- 문항 ----------------
@dataclass(frozen=True)
class Question:
    qid: str
    text: str
    answer: str
    wrong: tuple[str, ...]
    scene: str | None = None         # 있으면 보기 대신 그림에서 자리를 누른다 (answer·wrong = 자리 이름)
    show: tuple[str, ...] = ()       # 힌트로 이름을 남겨 두는 자리
    label: label_rules.Task | None = None    # 있으면 빈 라벨을 채운다 (answer = 채운 라벨)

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
    scene: str | None = None         # 학습 카드에서 눌러 보는 그림 장면
    label: label_rules.Task | None = None    # 학습 카드에서 눌러 보는 다 적은 라벨
    label_items: tuple[str, ...] = ()        # 학습 카드에 보여 줄 기준표 품목
    more: tuple[tuple[str, str], ...] = ()   # 근거 절이 둘 이상일 때 나머지의 (쪽, 제목)

    @property
    def source(self) -> str:
        parts = []
        for page, title in ((self.page, self.manual_title), *self.more):
            if page:
                where = "" if page.startswith("쪽번호") else f" {page}"
                parts.append(f"매뉴얼{where} · {title.split(' — ')[-1]}")
        if self.label_items:
            parts.append("수원점 라벨 기준표")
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


def _resolve(key: str | list | None, chunks) -> tuple:
    """근거(제목 일부, 또는 그 목록) → (쪽, 제목, 본문, 오류)."""
    if isinstance(key, list):
        found = [_resolve(k, chunks) for k in key]
        err = next((f[3] for f in found if f[3]), None)
        if err:
            return None, None, None, err
        return found[0][0], found[0][1], "\n\n".join(f[2] for f in found), None
    if not key:
        return None, None, None, None
    hits = [c for c in chunks if key in c.title]
    if len(hits) != 1:
        return None, None, None, f"매뉴얼 제목 '{key}' 를 {len(hits)}곳에서 찾음"
    return hits[0].page, hits[0].title, hits[0].text, None


def _question(qid: str, q: dict) -> Question:
    if "라벨" in q:
        t = label_rules.task(q["라벨"], seed=qid)
        return Question(qid, q["q"], t.text(), t.wrongs(), label=t)
    sc = scenes().get(q.get("장면"))
    if sc is None:
        return Question(qid, q["q"], q["정답"], tuple(q.get("오답", ())), q.get("장면"))
    show = tuple(q.get("보이기", ()))
    return Question(qid, q["q"], q["정답"], tuple(n for n in sc.choices() if n != q["정답"] and n not in show), sc.sid, show)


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
            keys = c.get("근거")
            more = tuple(_resolve(k, chunks)[:2] for k in keys[1:]) if isinstance(keys, list) else ()
            qs = tuple(_question(f"{c['id']}#{i}", q) for i, q in enumerate(c["문항"]))
            concepts[c["id"]] = Concept(c["id"], c["제목"], st["id"], c["설명"], qs, c.get("근거"), page, mtitle, mtext,
                                        c.get("시험지"), c.get("그림"), c.get("장면"),
                                        label_rules.task(c["라벨"]) if "라벨" in c else None, tuple(c.get("라벨품목", ())), more)
            ids.append(c["id"])
        stages.append(Stage(st["id"], st["이름"], tuple(ids)))
    bank = Bank(tuple(stages), concepts, float(raw["단계통과"]), float(raw["모의고사통과"]), problems)
    bank.problems += check_scenes() + check_bank(bank)
    return bank


@lru_cache(maxsize=1)
def bank() -> Bank:
    return load_bank()


def check_bank(b: Bank) -> list[str]:
    """문항 품질 규칙: 근거 있음, 기본·유사 2문항, 보기 3~4개, 보기 중복 없음, 정답만 길지 않음, 정답이 오답에 섞이지 않음, 그림 파일 있음.
    그림을 누르는 문항은 정답 자리가 장면에 있고, 힌트로 드러나지 않고, 고를 자리가 3곳 이상이어야 한다."""
    out = []
    for c in b.concepts.values():
        if set(c.label_items) - set(label_rules.items()):
            out.append(f"{c.cid}: 기준표에 없는 품목이 있음")
        if not (c.page or c.sheet):
            out.append(f"{c.cid}: 매뉴얼·시험지 근거가 없음")
        if len(c.questions) != 2:
            out.append(f"{c.cid}: 문항이 {len(c.questions)}개 (기본·유사 2개여야 함)")
        for q in c.questions:
            opts = [q.answer, *q.wrong]
            if q.label:
                if any(q.label.answer[k] not in o or len(o) < 3 for k, o in q.label.options.items()):
                    out.append(f"{q.qid}: 라벨 칸마다 정답을 넣은 보기가 3개 이상이어야 함")
                continue
            if q.scene:
                sc = scenes().get(q.scene)
                if sc is None:
                    out.append(f"{q.qid}: 장면 {q.scene} 없음")
                elif q.answer not in sc.choices() or q.answer in q.show or len(opts) < 3:
                    out.append(f"{q.qid}: 그림에서 고를 자리가 맞지 않음")
                elif set(q.show) - set(sc.choices()):
                    out.append(f"{q.qid}: 보이기에 없는 자리 이름이 있음")
                continue
            if len(opts) not in (3, 4) or len(set(opts)) != len(opts):
                out.append(f"{q.qid}: 보기 3~4개가 서로 달라야 함")
            elif len(q.answer) > max(map(len, q.wrong)) + 3:
                out.append(f"{q.qid}: 정답이 다른 보기보다 눈에 띄게 김")
        if c.scene and c.scene not in scenes():
            out.append(f"{c.cid}: 장면 {c.scene} 없음")
        if c.image and not (IMG_DIR / c.image).exists():
            out.append(f"{c.cid}: 그림 {c.image} 없음")
    return out


def sentences(text: str) -> list[str]:
    """설명을 문장으로 나눈다. 따옴표 안의 멘트는 나누지 않는다."""
    out, buf, inside = [], "", False
    for i, ch in enumerate(text):
        buf += ch
        if ch == '"':
            inside = not inside
        elif ch in "“”":
            inside = ch == "“"
        if ch == "." and not inside and text[i + 1:i + 2] == " " and len(buf) > 1 and buf[-2] in "다요":
            out.append(buf.strip())
            buf = ""
    return out + ([buf.strip()] if buf.strip() else [])


# ---------------- 상태 ----------------
def new_state(b: Bank) -> dict:
    st = {"mode": "learn", "stage": 0, "status": {}, "seen": {}, "review": [], "queue": list(b.stages[0].concepts),
          "cur": None, "result": None, "first_try": {}, "passed_stages": [], "mock": None, "mock_history": []}
    _advance(st)
    return st


def sync(b: Bank, st: dict) -> bool:
    """문항 파일에 단계·개념이 늘어난 뒤에도 저장된 진도를 이어 간다. 모의고사 중이면 아직 안 배운 단계로 돌린다. 바꿨으면 True."""
    if st["mode"] != "mock" or {c for c, _ in st["mock"]["items"]} == set(b.concepts):
        return False
    nxt = next((i for i, s in enumerate(b.stages) if s.sid not in st["passed_stages"]), None)
    if nxt is None:
        _start_mock(b, st)
    else:
        st.update(mode="learn", mock=None, stage=nxt, result=None, queue=list(b.stages[nxt].concepts))
        _advance(st)
    return True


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
