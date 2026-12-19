"""매뉴얼 기반 1:1 교육자료 에이전트 (Streamlit 비의존).

화면에서는 역할·부족한 부분(매뉴얼 쪽)을 고르고 추가 내용을 적는다(plan_topics). 글로만 요청해도 된다(plan):
"김OO 알바생, 서버인데 스탠바이 때 짜사이 위치를 자주 틀려. 보완 교육자료 만들어 줘"처럼 요청하면
1) 요청을 읽어 대상·역할·부족한 점을 뽑고  2) 그 역할에 해당하는 매뉴얼 쪽에서 관련 부분을 찾은 뒤(RAG)
3) 에이전트가 행동을 고른다 — 되묻기 / 매뉴얼에 없어 거절 / 형식(멘트 연습·체크리스트·퀴즈)을 골라 생성.
4) 생성은 LLM(OpenRouter 경유, 기본 Claude)이 찾은 매뉴얼 조각만 근거로 하고, 모든 항목에 근거 조각 id 를 붙인다(없는 id 는 버린다).
   LLM 도 발췌가 요청을 다루는지(covered) 한 번 더 판단한다 — 매뉴얼에 없는 내용을 지어내지 않게 하는 두 번째 관문.

역할 연결(사용자 결정 2026-11-30): STEP1 안내 = 캐셔+서버, STEP2 주문 = 서버, STEP3 메뉴 제공·BAR = 러너,
STEP5 결제·SPG(안내 컨트롤러·캐셔 업무) = 캐셔, STEP4 중간 서비스·클리닝·Ⅱ. 서비스 = 공통.
직원 이름은 API 로 보내지 않는다('대상 직원'으로 바꿔 보낸다).
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path

MANUAL_PATH = Path(__file__).resolve().parent.parent / "docs" / "매뉴얼_텍스트.md"
ROLES = ("캐셔", "서버", "러너")
COMMON = "공통"
MODEL = "nvidia/nemotron-3.5-super-vl:free"   # OpenRouter 무료 모델 (사용자 결정 2026-12-01: 무료). 실제 생성 확인한 모델. secrets 의 OPENROUTER_MODEL 로 바꿀 수 있다
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
TOP_K = 5             # 생성에 넘기는 매뉴얼 조각 수
MIN_COVERAGE = 0.6    # 부족한 점 낱말(idf 가중) 중 관련 조각에 들어 있는 비율이 이보다 낮으면 '매뉴얼에 없음'
NEW_HIRE_DAYS = 15    # 홀 근무일이 이 이하이면 신입으로 본다

FORMATS = {
    "멘트 연습": "상황별로 매뉴얼 멘트를 그대로 따라 말해 보는 연습",
    "체크리스트": "순서·위치·수량을 하나씩 확인하는 체크리스트",
    "퀴즈": "헷갈리는 지식(메뉴 구분·제조 기준 등)을 문답으로 확인",
}
_FORMAT_HINTS = {   # 부족한 점에 들어 있는 낱말 → 형식
    "멘트 연습": ("멘트", "말투", "말을", "말이", "응대", "인사", "안내", "설명", "화법", "전화", "목소리", "대답", "표현"),
    "체크리스트": ("순서", "방법", "절차", "세팅", "정리", "교체", "청소", "버싱", "준비", "소분", "위치", "놓", "닦", "치우", "빠뜨", "까먹", "잊"),
    "퀴즈": ("구분", "종류", "헷갈", "외우", "모르", "몰라", "이름", "레시피", "제조", "용량", "몇 g", "기준"),
}
_ROLE_WORDS = {"캐셔": ("캐셔", "캐시어", "cashier"), "서버": ("서버", "server"), "러너": ("러너", "runner")}
_FILLER = ("알바생", "알바", "아르바이트생", "아르바이트", "파트타이머", "직원", "친구", "부족", "부분", "보완", "교육자료", "교육",
           "자료", "만들어", "만들", "해줘", "해 줘", "주세요", "줘", "좀", "자주", "많이", "너무", "잘", "못해", "못 해", "못하",
           "이런", "그런", "것", "같아", "같은", "인데", "이고", "라서", "있어", "있는", "하는", "해서", "할 때", "때", "에서",
           # 불평 동사 — 매뉴얼에는 안 나오는 말이라 검색·포함 비율을 흐린다 (형식 고르기에는 원문을 쓴다)
           "빠뜨려", "빠뜨리", "빠뜨", "틀려", "틀리", "몰라", "모르", "헷갈려", "헷갈", "어색해", "어색", "불안해", "불안",
           "안 지켜", "지켜", "까먹어", "까먹", "잊어버려", "잊어", "놓쳐", "놓치", "어려워", "어려", "실수", "자꾸", "계속", "항상")
_NAME_SUFFIX = r"(?:\s*(?:알바생|알바|아르바이트생|아르바이트|파트타이머|PT|씨|님|직원|이가|이는|이|은|는|가))"
_PARTICLE = re.compile(r"(을|를|가|은|는|에서|에게|에|의|도|으로|로|과|와|할|하는|한|하고|해|때)$")
_GENERIC = {"드는", "법이", "법을", "법도", "하는", "되는", "있는", "없는", "말을", "말이", "거", "걸", "게"}   # 낱말 단위로 버리는 군말


# ---------------- 매뉴얼 조각 ----------------
@dataclass(frozen=True)
class Chunk:
    id: str
    title: str
    page: str            # "7쪽", "쪽번호 없음", "추가 자료" 등 화면·인쇄에 쓰는 출처
    roles: frozenset
    text: str


def roles_for(title: str) -> frozenset:
    """제목으로 역할을 정한다. 위에서부터 먼저 맞는 규칙을 쓴다."""
    t = title
    if "STEP 1" in t:
        return frozenset({"캐셔", "서버"})
    if "STEP 2" in t:
        return frozenset({"서버"})
    if "STEP 3" in t or "BAR" in t or "라웨이황" in t:
        return frozenset({"러너"})
    if "STEP 5" in t or "SPG" in t or "결제 방법" in t:
        return frozenset({"캐셔"})
    return frozenset({COMMON})    # STEP 4, 클리닝, Ⅱ. 서비스, 5 Steps 개요, 월별 CS 교육자료


_SKIP = ("매뉴얼 개정 리스트", "Contents", "서명부")
_SRC = re.compile(r"<!--\s*원본:\s*(.+?)(?:\s*/\s*쪽번호\s*(.+?))?\s*-->")


def _page_label(src: str | None, no: str | None) -> str:
    if no:
        m = re.match(r"(\d+)", no.strip())
        if m:
            return f"{m.group(1)}쪽" + (" (추정)" if "추정" in no else "")
        return "쪽번호 없음"
    return "추가 자료"


def parse_manual(text: str) -> list[Chunk]:
    """'## ' 제목 하나가 매뉴얼 한 쪽. 월별 CS 교육자료는 '### ' 달마다 한 조각. 개정 리스트·목차·서명부는 뺀다."""
    out: list[Chunk] = []
    for b in re.split(r"(?m)^## ", text)[1:]:
        title, _, body = b.partition("\n")
        title = title.strip()
        if any(s in title for s in _SKIP):
            continue
        parts = [(title, body)]
        if "월별 교육자료" in title:
            subs = re.split(r"(?m)^### ", body)[1:]
            parts = [(f"{title} / {s.partition(chr(10))[0].strip()}", s.partition("\n")[2]) for s in subs] or parts
        m = _SRC.search(body)
        page = _page_label(*(m.groups() if m else (None, None)))
        for t, bd in parts:
            clean = re.sub(r"(?m)^\s*---+\s*$", "", _SRC.sub("", bd)).strip()      # 쪽 나눔 줄만 지운다 (표의 |---| 는 남겨야 표로 보인다)
            if clean:
                out.append(Chunk(f"S{len(out) + 1:03d}", t, page, roles_for(t), clean))
    return out


@lru_cache(maxsize=1)
def manual_chunks() -> tuple[Chunk, ...]:
    return tuple(parse_manual(MANUAL_PATH.read_text(encoding="utf-8"))) if MANUAL_PATH.exists() else ()


# ---------------- 고를 수 있는 업무·항목 ----------------
_AREAS = (   # 제목에 들어 있는 말 → 화면의 업무 이름. 위에서부터 먼저 맞는 규칙
    ("STEP 1", "안내"), ("STEP 2", "주문"), ("STEP 3", "메뉴 제공"), ("라웨이황", "BAR"), ("BAR", "BAR"),
    ("STEP 4", "중간 서비스"), ("STEP 5", "결제"), ("결제 방법", "결제"),
    ("안내 컨트롤러", "대기·예약"), ("안내컨트롤러", "대기·예약"), ("예약", "대기·예약"), ("SPG", "전화·기타"),
    ("클리닝 /", "클리닝"), ("불만 고객", "불만·비상 응대"), ("마음가짐", "불만·비상 응대"), ("기타 고객", "불만·비상 응대"),
    ("월별 교육자료", "월별 교육"),
)
_OVERVIEW = ("5 Steps", "(목록)", "SPG역할별")      # 개요·목록 쪽은 고르는 항목에서 뺀다 (검색에는 그대로 쓴다)
_LABELS = {  # 제목에서 번호만 떼면 뜻이 모자라는 쪽
    "고객 착석)": "스탠바이 (고객 착석)", "(1) 기본)": "유니폼 기본", "(2) 두발)": "두발 기준", "(3) 얼굴": "얼굴·손·명찰 기준",
    "STEP 1. 안내 / SPG 업무": "SPG 업무 전체", "# 제공 시간 확인": "메뉴 제공 시간 확인",
    "1-1. MOT": "MOT (1)", "1-2. MOT": "MOT (2)", "1-1. 불만 고객의 정의": "불만 고객의 정의", "1-2. 불만 고객의 정의": "불만 고객 관리의 중요성",
    "(1) 장애인": "장애인·노약자·어린이·음주 고객", "(4) 부상자": "부상자·화재", "(6) 정전": "정전·천정 누수",
    "(①~②)": "전문가형·우유부단한 고객", "(③~⑤)": "빈정거림·반복·흥분한 고객", "(⑥~⑧)": "호의적·뽐내는·과장하는 고객",
    "(⑨~⑪)": "무리한 요구·말 많은·소리 지르는 고객", "(⑫~⑭)": "과묵한·깐깐한·성급한 고객",
    "집기 제공 (1)": "메뉴별 소스·집기 (1)", "집기 제공 (2)": "메뉴별 소스·집기 (2)",
    "근무수칙 (1)": "근무수칙 (1~6)", "근무수칙 (7)": "근무수칙 (7~8)",
}


def topic_area(title: str) -> str:
    return next((a for k, a in _AREAS if k in title), "서비스 태도")


def topic_label(title: str) -> str:
    """매뉴얼 제목에서 장·번호를 뗀 짧은 이름 ('… / 3. 시팅 멘트' → '시팅 멘트')."""
    for k, v in _LABELS.items():
        if k in title:
            return v
    t = title.split(" / ", 1)[-1] if " / " in title else title.split("— ")[-1]
    t = re.sub(r"^.*업무 — ", "", t)
    t = re.sub(r"(?:^|(?<=[\s(,]))(?:\d+(?:[-~]\d+)?[.)]|#)\s*", "", t)
    t = re.sub(r"(?:이미지 메이킹|태도)_", "", t)
    t = t.replace("_시즌메뉴", " · 시즌")
    if not re.match(r"\d+월", t):
        t = t.split(" — ")[-1]      # '테이블 정리 — 버싱' → '버싱'
    return re.sub(r"\s+", " ", t).strip()


def topics(role: str | None) -> dict[str, list[Chunk]]:
    """역할에서 고를 수 있는 항목 {업무: [매뉴얼 조각]}. 그 역할의 업무가 먼저, 공통 업무가 뒤. role=None 이면 공통만."""
    own: dict[str, list[Chunk]] = {}
    common: dict[str, list[Chunk]] = {}
    for c in manual_chunks():
        if any(s in c.title for s in _OVERVIEW):
            continue
        if role and role in c.roles:
            own.setdefault(topic_area(c.title), []).append(c)
        elif COMMON in c.roles:
            common.setdefault(topic_area(c.title), []).append(c)
    return own | common


# ---------------- 검색 (글자 2개 조각 BM25) ----------------
def _plain(s: str) -> str:
    return re.sub(r"[#*|>\[\]()<>`_~\-:=/.,!?\"'“”‘’·…]", " ", s.lower())


def _grams(s: str) -> list[str]:
    out = []
    for tok in _plain(s).split():
        out += [tok] if len(tok) < 2 else [tok[i:i + 2] for i in range(len(tok) - 1)]
    return out


class Index:
    def __init__(self, chunks):
        self.chunks = list(chunks)
        self.tf = [Counter(_grams(c.title) * 3 + _grams(c.text)) for c in self.chunks]   # 제목 가중
        self.len = [sum(t.values()) for t in self.tf]
        self.avg = sum(self.len) / max(1, len(self.len))
        df = Counter(g for t in self.tf for g in t)
        n = len(self.chunks)
        self.idf = {g: math.log(1 + (n - d + 0.5) / (d + 0.5)) for g, d in df.items()}
        self.top_idf = max(self.idf.values(), default=1.0)

    def _word_weight(self, word: str) -> float:
        gs = _grams(word)
        return sum(self.idf.get(g, self.top_idf) for g in gs) / max(1, len(gs))

    @staticmethod
    def _word_in(word: str, tf: Counter) -> bool:
        """낱말의 2글자 조각 절반 이상이 들어 있으면 포함. 끝의 '이'(조사일 수도 있음)를 뗀 꼴도 본다."""
        for w in {word, word[:-1] if word.endswith("이") and len(word) >= 3 else word}:
            gs = _grams(w)
            if gs and sum(1 for g in gs if tf[g]) / len(gs) >= 0.5:
                return True
        return False

    def search(self, query: str, roles: set[str] | None = None, k: int = TOP_K) -> list[tuple[Chunk, float, float]]:
        """(조각, BM25 점수, 포함 비율). 포함 비율 = 질의 낱말(idf 가중) 중 그 매뉴얼 조각에 들어 있는 몫.
        매뉴얼 어디에도 없는 낱말은 가중치가 최대라 '매뉴얼에 없는 내용'일수록 낮아진다. roles 를 주면 그 역할 + 공통만."""
        allq = set(_grams(query))
        ww = {w: self._word_weight(w) for w in _plain(query).split() if len(w) >= 2}
        total = sum(ww.values()) or 1.0
        res = []
        for c, tf, ln in zip(self.chunks, self.tf, self.len):
            if roles and not (c.roles & (roles | {COMMON})):
                continue
            s = sum(self.idf[g] * tf[g] * 2.2 / (tf[g] + 1.2 * (0.25 + 0.75 * ln / self.avg)) for g in allq if g in self.idf and tf[g])
            if s > 0:
                res.append((c, s, sum(v for w, v in ww.items() if self._word_in(w, tf)) / total))
        res.sort(key=lambda r: -r[1])
        return res[:k]


@lru_cache(maxsize=1)
def manual_index() -> Index:
    return Index(manual_chunks())


# ---------------- 요청 읽기 ----------------
def find_role(text: str) -> str | None:
    hits = [r for r, ws in _ROLE_WORDS.items() if any(w in text.lower() for w in ws)]
    return hits[0] if len(hits) == 1 else None


def find_name(text: str, roster: list[str] | None = None) -> str | None:
    for n in sorted(roster or [], key=len, reverse=True):
        if n and n in text:
            return n
    m = re.match(r"\s*([가-힣][O○0]{2}|[가-힣]{2,4})" + _NAME_SUFFIX + r"?(?=[\s,.]|$)", text)
    if m and not any(m.group(1).startswith(w) for ws in _ROLE_WORDS.values() for w in ws):
        return m.group(1)
    return None


def weakness_text(text: str, name: str | None) -> str:
    """요청에서 이름·역할을 지운 '부족한 점' (요청 문구는 남긴다 — 형식 고르기에 쓴다)."""
    t = text
    if name:
        t = re.sub(re.escape(name) + _NAME_SUFFIX + "?", " ", t)
    for ws in _ROLE_WORDS.values():
        for w in ws:
            t = re.sub(w + r"(?:인데|이고|라서|이라서|이야|예요|에요|는|가|이|로)?", " ", t, flags=re.I)
    return re.sub(r"\s+", " ", t).strip(" ,.")


def content_query(weak: str) -> str:
    """검색에 쓰는 부족한 점: 요청 문구·불평 동사를 지우고 낱말 끝 조사를 뗀다."""
    t = weak
    for f in sorted(_FILLER, key=len, reverse=True):
        t = t.replace(f, " ")
    toks = [_PARTICLE.sub("", w) if len(_PARTICLE.sub("", w)) >= 2 else w for w in _plain(t).split()]
    return " ".join(w for w in toks if len(w) >= 2 and w not in _GENERIC)


def choose_format(weak: str) -> tuple[str, str]:
    scores = {f: sum(1 for w in ws if w in weak) for f, ws in _FORMAT_HINTS.items()}
    best = max(scores, key=lambda f: (scores[f], f == "체크리스트"))
    if scores[best] == 0:
        return "체크리스트", "부족한 점에서 형식 단서를 못 찾아 기본 형식(체크리스트)을 골랐어요."
    words = [w for w in _FORMAT_HINTS[best] if w in weak]
    return best, f"부족한 점에 '{'·'.join(words[:3])}'이(가) 있어 {FORMATS[best]} 형식을 골랐어요."


# ---------------- 에이전트 판단 ----------------
@dataclass
class StaffInfo:
    """스케줄에서 관찰한 대상 정보 (없으면 None)."""
    work_days: int | None = None
    next_shift: date | None = None
    last_day: date | None = None


@dataclass
class Plan:
    action: str                     # "generate" | "ask" | "refuse"
    message: str = ""
    name: str | None = None
    role: str | None = None
    role_note: str = ""
    weakness: str = ""
    fmt: str = ""
    fmt_reason: str = ""
    level: str = "알 수 없음"
    next_shift: date | None = None
    hits: list = field(default_factory=list)     # [(Chunk, score, coverage)]
    notes: list[str] = field(default_factory=list)
    note: str = ""                               # 관리자가 추가로 적은 내용 (자료에 그대로 싣는다)
    note_sent: str = ""                          # 이름을 가린 꼴 — LLM 에는 이것만 보낸다

    @property
    def chunks(self) -> list[Chunk]:
        return [h[0] for h in self.hits]

    @property
    def coverage(self) -> float:
        return max((h[2] for h in self.hits[:3]), default=0.0)


_ROTATE = ["체크리스트", "멘트 연습", "퀴즈"]
ASK_DETAIL = ("어떤 부분이 부족한지 조금 더 구체적으로 알려 주세요. 매뉴얼에서 찾을 수 있게 상황이나 업무를 적어 주시면 돼요. "
              "예: '좌석 안내 멘트를 빠뜨려', '샤오롱바오 종류를 헷갈려', '테이블 세팅 순서가 틀려'")
NOT_IN_MANUAL = ("매뉴얼에서 이 내용을 찾지 못했어요. 매뉴얼에 없는 내용은 교육자료로 만들지 않아요"
                 " (지어낸 절차가 들어가지 않도록). 매뉴얼에 있는 업무 이름으로 다시 적어 주세요.")


def _infer_role(p: Plan, hits) -> str | None:
    """역할을 안 적었을 때 찾은 조각으로 정한다. 되물어야 하면 질문 문장을 돌려준다."""
    top = hits[0][0].roles - {COMMON}
    singles = Counter(next(iter(c.roles)) for c, _, _ in hits[:3] if len(c.roles) == 1 and COMMON not in c.roles)
    if len(top) > 1:
        p.role_note = f"가장 관련 있는 매뉴얼 부분이 {'·'.join(sorted(top))} 공통 업무라 역할 구분 없이 만들어요."
    elif len(top) == 1 and (len(singles) <= 1 or singles.most_common(1)[0][0] in top):
        p.role = next(iter(top))
        p.role_note = f"요청에 역할이 없어 찾은 매뉴얼 부분으로 '{p.role}'(으)로 추정했어요."
    elif not top and len(singles) <= 1:
        p.role_note = "역할 공통 내용이라 역할 구분 없이 만들어요."
    else:
        return f"찾은 매뉴얼 부분이 여러 역할({', '.join(sorted(singles))})에 걸쳐 있어요. 이 직원의 역할(캐셔·서버·러너)을 알려 주세요."
    return None


def plan(request: str, *, roster: list[str] | None = None, staff: dict[str, StaffInfo] | None = None,
         history: list[dict] | None = None, index: Index | None = None) -> Plan:
    """요청을 관찰하고 행동을 고른다. LLM 을 부르지 않는 결정 단계라 결과가 늘 같고 테스트할 수 있다."""
    index = index or manual_index()
    text = (request or "").strip()
    if not text:
        return Plan("ask", "누구에게, 어떤 부분이 부족한지 적어 주세요. 예: '김OO 알바생, 서버인데 스탠바이 때 짜사이 위치를 자주 틀려'")
    name = find_name(text, roster)
    role = find_role(text)
    weak = weakness_text(text, name)
    p = Plan("generate", name=name, role=role, weakness=weak)
    query = content_query(weak)
    if len(_grams(query)) < 2:
        p.action, p.message = "ask", ASK_DETAIL
        return p

    hits = index.search(query, {role} if role else None)
    p.hits = hits
    if not hits or p.coverage < MIN_COVERAGE:
        p.action, p.message = "refuse", NOT_IN_MANUAL
        return p
    if role is None:
        q = _infer_role(p, hits)
        if q:
            p.action, p.message = "ask", q
            return p
        if p.role:
            p.hits = index.search(query, {p.role})

    p.fmt, p.fmt_reason = choose_format(weak)
    _rotate_format(p, history)
    _observe_staff(p, roster, staff)
    return p


def _rotate_format(p: Plan, history: list[dict] | None):
    """같은 사람·같은 부분으로 이미 만들었으면 형식을 바꾼다."""
    name = p.name
    ids = {c.id for c in p.chunks[:2]}
    prev = [h for h in (history or []) if name and h.get("name") == name and ids & set(h.get("chunk_ids", []))]
    if prev:
        last = prev[-1].get("fmt", p.fmt)
        if last in _ROTATE:
            p.fmt = _ROTATE[(_ROTATE.index(last) + 1) % 3]
            p.fmt_reason = f"같은 부분으로 이미 '{last}' 자료를 만든 적이 있어 이번엔 '{p.fmt}'(으)로 바꿨어요."


def _observe_staff(p: Plan, roster: list[str] | None, staff: dict[str, StaffInfo] | None):
    """스케줄에서 본 숙련도·다음 근무일을 붙인다."""
    name = p.name
    info = (staff or {}).get(name) if name else None
    if name and roster and name not in roster:
        p.notes.append(f"'{name}'은(는) 홀 스케줄 명단에 없어요. 이름을 확인해 주세요 (자료는 만들어요).")
    if info:
        if info.work_days is not None:
            p.level = "신입" if info.work_days <= NEW_HIRE_DAYS else "경력"
            p.notes.append(f"홀 근무 {info.work_days}일 → {p.level} 기준으로 "
                           + ("기본 동작부터 설명해요." if p.level == "신입" else "실수 포인트 위주로 짧게 만들어요."))
        if info.next_shift:
            p.next_shift = info.next_shift
            p.notes.append(f"다음 근무일 {info.next_shift:%m/%d} → 그날 근무 시작 전 교육으로 날짜를 넣었어요.")
        elif info.last_day:
            p.notes.append(f"스케줄 자료가 {info.last_day:%Y-%m-%d}까지라 다음 근무일은 몰라요.")


ISSUES = {   # 화면에서 고르는 '어떻게 부족한가' → 자료 형식
    "멘트·말투가 어색해요": "멘트 연습",
    "순서·방법을 틀려요": "체크리스트",
    "구분·기준을 헷갈려요": "퀴즈",
}


def _redact(text: str, names) -> str:
    """직원 이름(성을 뺀 이름 포함)을 '대상 직원'으로 바꾼다."""
    full = {n for n in names if n}
    for n in sorted(full, key=len, reverse=True):
        text = text.replace(n, "대상 직원")
    return text


def plan_topics(role: str | None, chunk_ids: list[str], *, issue: str | None = None, note: str = "", name: str | None = None,
                roster: list[str] | None = None, staff: dict[str, StaffInfo] | None = None,
                history: list[dict] | None = None, index: Index | None = None) -> Plan:
    """화면에서 고른 역할·부족한 부분으로 행동을 고른다. 고른 쪽이 첫 근거이고, 추가로 적은 내용은 매뉴얼에서 관련 쪽을 더 찾는다.
    고른 부분 없이 글만 있으면 글로 검색하고, 매뉴얼에 없으면 만들지 않는다. LLM 을 부르지 않는다."""
    index = index or manual_index()
    note = (note or "").strip()
    picked = [c for c in index.chunks if c.id in set(chunk_ids)][:TOP_K]
    # 이름은 성을 뺀 꼴로도 적는다. 다른 직원은 온 이름만 가린다(짧은 이름은 보통 낱말과 겹칠 수 있다)
    sent = _redact(note, [*(roster or []), name or "", name[1:] if name and len(name) >= 3 else ""])
    labels = ", ".join(topic_label(c.title) for c in picked)
    p = Plan("generate", name=name or None, role=role, weakness=labels or sent, note=note, note_sent=sent)
    if issue:
        p.weakness += f" — {issue}"

    query = content_query(sent.replace("대상 직원", " "))
    found = index.search(query, {role or COMMON}) if len(_grams(query)) >= 2 else []
    good = [h for h in found if h[2] >= MIN_COVERAGE]
    if picked:
        ids = {c.id for c in picked}
        extra = [h for h in good if h[0].id not in ids][:min(2, TOP_K - len(picked))]
        p.hits = [(c, 0.0, 1.0) for c in picked] + extra
        if extra:
            p.notes.append("추가로 적은 내용으로 매뉴얼을 더 찾아 " + ", ".join(f"'{topic_label(h[0].title)}'" for h in extra) + "도 근거에 넣었어요.")
        elif note and not good:
            p.notes.append("추가로 적은 내용은 매뉴얼에서 관련 쪽을 찾지 못했어요. 자료에는 관리자가 적은 글로만 실려요.")
    elif len(_grams(query)) < 2:
        p.action, p.message = "ask", "부족한 부분을 하나 이상 고르거나, 어떤 업무가 부족한지 적어 주세요."
        return p
    elif not found or max(h[2] for h in found[:3]) < MIN_COVERAGE:
        p.hits = found
        p.action, p.message = "refuse", NOT_IN_MANUAL
        return p
    else:
        p.hits = found

    if issue:
        p.fmt, p.fmt_reason = ISSUES[issue], f"'{issue}'를 골라 {ISSUES[issue]} 형식으로 만들어요."
    else:
        p.fmt, p.fmt_reason = choose_format(f"{labels} {note}")
        _rotate_format(p, history)
    _observe_staff(p, roster, staff)
    return p


# ---------------- 생성 (OpenRouter 채팅 완성 API) ----------------
def _items(*props: str) -> dict:
    return {"type": "array", "items": {"type": "object", "properties": {k: {"type": "string"} for k in props},
                                       "required": list(props), "additionalProperties": False}}


SCHEMA = {
    "type": "object",
    "properties": {
        "covered": {"type": "boolean"},
        "title": {"type": "string"},
        "goals": {"type": "array", "items": {"type": "string"}},
        "key_points": _items("text", "source"),
        "practice": _items("situation", "text", "source"),
        "quiz": _items("question", "answer", "source"),
        "coach_tip": {"type": "string"},
    },
    "required": ["covered", "title", "goals", "key_points", "practice", "quiz", "coach_tip"],
    "additionalProperties": False,
}

SYSTEM = """너는 딘타이펑 수원점 홀 아르바이트생에게 줄 1:1 교육자료를 만드는 교육 담당자다.

규칙:
- 먼저 발췌가 관리자가 적은 부족한 점을 실제로 다루는지 판단해 covered 에 적는다. 다루지 않으면 covered=false 로 하고 나머지 목록은 비워 둔다.
- <매뉴얼_발췌> 안의 내용만 근거로 쓴다. 발췌에 없는 절차·수치·멘트·메뉴 정보는 만들지 않는다.
- 각 항목의 source 에는 근거가 된 발췌의 id(예: S012)를 하나만 적는다.
- 고객에게 하는 멘트는 매뉴얼 문구를 그대로 옮긴다.
- 교육 대상은 '대상 직원'이라고만 부른다.
- 관리자가 적은 부족한 점을 직접 고치는 내용을 먼저 다룬다. 숙련도가 신입이면 기본 동작부터, 경력이면 실수 포인트 위주로 쓴다.
- '관리자가 추가로 적은 내용'은 자료에 따로 그대로 실린다. 무엇을 강조할지 정할 때만 쓰고, 발췌에 없는 사실을 거기서 가져와 항목으로 만들지 않는다.
- 분량은 한 장: goals 3개, key_points 3~6개, practice 3~6개, quiz 3개, coach_tip 은 교육하는 관리자에게 주는 한두 문장.
- practice 는 지정된 주 형식에 맞춘다: 멘트 연습이면 situation=고객 상황, text=따라 말할 멘트 / 체크리스트면 situation=업무 단계, text=확인할 행동 / 퀴즈면 situation=문제 유형, text=짧은 문답.
- 현장에서 바로 읽히게 짧은 문장으로, 지시형('~한다')으로 쓴다."""


def build_prompt(p: Plan) -> str:
    excerpts = "\n".join(f'<발췌 id="{c.id}" 쪽="{c.page}" 제목="{c.title}">\n{c.text}\n</발췌>' for c in p.chunks)
    weak = p.weakness.replace(p.name, "대상 직원") if p.name else p.weakness
    added = f"관리자가 추가로 적은 내용: {p.note_sent}\n" if p.note_sent else ""
    return (f"역할: {p.role or '역할 공통'}\n숙련도: {p.level}\n관리자가 적은 부족한 점: {weak}\n{added}"
            f"주 형식: {p.fmt} ({FORMATS[p.fmt]})\n\n<매뉴얼_발췌>\n{excerpts}\n</매뉴얼_발췌>")


class GenerationError(Exception):
    pass


def _tidy(v):
    """모델이 문장 앞뒤에 붙인 찌꺼기(인용·목록 기호, 'type: checklist' 같은 형식 이름)를 뗀다. 문장 내용은 건드리지 않는다."""
    if isinstance(v, dict):
        return {k: _tidy(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_tidy(x) for x in v]
    if isinstance(v, str):
        v = re.sub(r"^\s*(?:[>*•-]\s+)+", "", v)
        v = re.sub(r"(?:\s*[|｜])+\s*$", "", v)                       # 줄 끝에 남은 표 구분선
        return re.sub(r"\s*\b(?:type|source|format)\s*:\s*[\w-]+\s*$", "", v, flags=re.I).strip()
    return v


_BROKEN = re.compile(r"[가-힣]+[a-z]{2,}[가-힣]*")


def broken(v, source: str) -> bool:
    """한글 단어 한가운데가 영문 소문자로 깨진 글(예: '롱zut')인지. 매뉴얼에 그대로 있는 말은 괜찮다."""
    text = " ".join(map(str, v.values())) if isinstance(v, dict) else str(v)
    return any(w not in source for w in _BROKEN.findall(text))


def validate(data: dict, chunks: list[Chunk]) -> tuple[dict, int]:
    """근거 id 가 발췌에 없는 항목을 버린다. (정리된 자료, 버린 항목 수)."""
    if not data.get("covered", True):
        raise GenerationError("LLM 이 찾은 매뉴얼 부분이 요청한 내용을 다루지 않는다고 판단했어요. 매뉴얼에 있는 업무 이름으로 다시 적어 주세요.")
    ok = {c.id for c in chunks}
    dropped = 0
    out = _tidy(data)
    source = " ".join(f"{c.title} {c.text}" for c in chunks)
    out["goals"] = [g for g in out.get("goals", []) if not broken(g, source)]
    dropped += len(data.get("goals", [])) - len(out["goals"])
    if broken(out.get("coach_tip", ""), source):
        out["coach_tip"] = ""
    for key in ("key_points", "practice", "quiz"):
        keep = [it for it in out.get(key, []) if str(it.get("source", "")).strip() in ok and not broken(it, source)]
        dropped += len(data.get(key, [])) - len(keep)
        out[key] = keep
    if not out["key_points"]:
        raise GenerationError("근거가 확인되는 핵심 내용이 하나도 없어 자료를 버렸어요. 다시 만들어 보세요.")
    return out, dropped


def _post(url: str, headers: dict, body: dict, timeout: int = 180) -> tuple[int, dict]:
    import requests
    r = requests.post(url, headers=headers, json=body, timeout=timeout)
    try:
        return r.status_code, r.json()
    except ValueError:
        return r.status_code, {}


HTTP_ERRORS = {401: "OpenRouter 키가 올바르지 않아요. .streamlit/secrets.toml 의 OPENROUTER_API_KEY 를 확인해 주세요.",
               402: "OpenRouter 크레딧이 모자라요. openrouter.ai 에서 잔액을 확인해 주세요.",
               429: "요청이 많아 잠시 막혔어요. 1분쯤 뒤에 다시 시도해 주세요."}


def generate(p: Plan, api_key: str, model: str = MODEL, post=_post) -> tuple[dict, int]:
    """OpenRouter(채팅 완성 API)로 자료를 만든다. 답은 SCHEMA 형식의 JSON 으로 받는다. post 는 테스트에서 가짜로 바꾼다."""
    body = {"model": model, "max_tokens": 8000,
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": build_prompt(p)}],
            "response_format": {"type": "json_schema", "json_schema": {"name": "training_material", "strict": True, "schema": SCHEMA}}}
    # 무료 모델 서버는 형식 강제를 지원하지 않는 곳이 많아 강제하지 않는다(require_parameters 를 켜면 404).
    # 대신 답에서 JSON 을 골라 읽고(parse_json), validate 가 근거 없는 항목을 버린다.
    try:
        status, data = post(OPENROUTER_URL, {"Authorization": f"Bearer {api_key}", "X-Title": "ORDO"}, body)
    except Exception as e:      # 연결 실패·시간 초과
        raise GenerationError(f"OpenRouter 에 연결하지 못했어요 ({type(e).__name__}). 인터넷 연결을 확인해 주세요.")
    if status != 200 or "error" in data:
        msg = (data.get("error") or {}).get("message", "") if isinstance(data.get("error"), dict) else str(data.get("error", ""))
        raise GenerationError(HTTP_ERRORS.get(status, f"OpenRouter 오류({status}): {msg[:200]}"))
    choice = (data.get("choices") or [{}])[0]
    if choice.get("finish_reason") == "length":
        raise GenerationError("자료가 너무 길어져 중간에 끊겼어요. 부족한 점을 하나로 좁혀 다시 요청해 주세요.")
    material = parse_json((choice.get("message") or {}).get("content") or "")
    if not isinstance(material, dict):
        raise GenerationError("생성 결과를 읽지 못했어요(형식이 맞지 않음). 다시 시도해 주세요.")
    return validate(material, p.chunks)


def parse_json(text: str):
    """모델 답에서 JSON 객체를 꺼낸다: 그대로 → ```json 울타리 안 → 첫 '{' 부터 마지막 '}' 까지."""
    for cand in (text, *re.findall(r"```(?:json)?\s*(.*?)```", text, flags=re.S), text[text.find("{"): text.rfind("}") + 1]):
        try:
            return json.loads(cand)
        except (json.JSONDecodeError, TypeError):
            continue
    return None


def excerpt_material(p: Plan) -> dict:
    """API 키가 없을 때: 생성 없이 찾은 매뉴얼 원문을 그대로 묶는다."""
    return {"title": f"{p.role or '공통'} 보완 교육 — 매뉴얼 원문 발췌", "goals": [], "key_points": [], "practice": [], "quiz": [],
            "coach_tip": "OpenRouter API 키가 없어 교육자료를 생성하지 않고, 관련 매뉴얼 원문만 모았어요.",
            "excerpts": [{"source": c.id, "title": c.title, "text": c.text} for c in p.chunks]}


def strip_ids(text: str) -> str:
    """모델이 문장 안에 적은 조각 번호 '(S004)'를 지운다. 출처는 쪽번호로 따로 붙는다."""
    return re.sub(r" ?[(\[]S\d{3}(?:, ?S\d{3})*[)\]]", "", text)


def to_markdown(m: dict, p: Plan, target: str | None = None) -> str:
    """화면·인쇄·내려받기용. 근거 id 를 쪽번호로 바꿔 보여 준다."""
    ref = {c.id: c.page for c in p.chunks}

    def src(it):
        return f" _({ref.get(str(it.get('source', '')).strip(), '?')})_"

    who = target or p.name or "____________"
    when = f"{p.next_shift:%Y-%m-%d} 근무 시작 전" if p.next_shift else "____년 __월 __일"
    L = [f"# {m['title']}", "", f"**대상** {who} · **역할** {p.role or '공통'} · **교육일** {when} · **형식** {p.fmt or '원문 발췌'}", ""]
    if m.get("goals"):
        L += ["## 오늘의 목표"] + [f"{i}. {g}" for i, g in enumerate(m["goals"], 1)] + [""]
    if m.get("key_points"):
        L += ["## 매뉴얼 핵심"] + [f"- {it['text']}{src(it)}" for it in m["key_points"]] + [""]
    if m.get("practice"):
        L += [f"## {p.fmt}"] + [f"- [ ] **{it['situation']}** — {it['text']}{src(it)}" for it in m["practice"]] + [""]
    if p.note:
        L += ["## 관리자 추가 내용", "  \n".join(p.note.splitlines()), ""]
    if m.get("quiz"):
        L += ["## 확인 퀴즈"] + [f"{i}. {q['question']}{src(q)}" for i, q in enumerate(m["quiz"], 1)] + [""]
    for e in m.get("excerpts", []):
        L += [f"## {e['title']} _({ref.get(e['source'], '?')})_", "", e["text"], ""]
    if m.get("coach_tip"):
        L += [f"> 교육자 메모: {m['coach_tip']}", ""]
    if m.get("quiz"):
        L += ["---", "**정답**"] + [f"{i}. {q['answer']}" for i, q in enumerate(m["quiz"], 1)] + [""]
    L += ["---", "교육자 ____________ (서명)　　교육 대상 ____________ (서명)　　날짜 ____________"]
    return strip_ids("\n".join(L))


# ---------------- 스케줄에서 관찰 ----------------
def staff_from_schedule(today: date) -> tuple[list[str], dict[str, StaffInfo]]:
    """홀(FOH) 명단과 사람별 홀 근무일 수(오늘 전까지)·다음 근무일. 스케줄 정제 파일이 없으면 빈 값."""
    import labor_data
    if not labor_data.available():
        return [], {}
    d = labor_data._t("근무일별")
    d = d[d["부서"] == "FOH"].copy()
    d["날짜"] = d["날짜"].astype(str)
    last = date.fromisoformat(d["날짜"].max())
    t = today.isoformat()
    info = {}
    for n, g in d[d["종류"] == "근무"].groupby("이름"):
        nxt = g.loc[g["날짜"] >= t, "날짜"].min()
        info[n] = StaffInfo(int(g.loc[g["날짜"] < t, "날짜"].nunique()),
                            date.fromisoformat(nxt) if isinstance(nxt, str) else None, last)
    return sorted(d["이름"].unique()), info
