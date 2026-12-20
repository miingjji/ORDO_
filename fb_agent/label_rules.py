"""라벨 작성 기준과 연습 문제의 정답 계산 (Streamlit 비의존).

기준은 data/guide/라벨.json 한 곳에만 있다. 문항에는 상황(품목·날짜·원라벨 유통기한)만 적고 정답 날짜는 여기서 계산한다.
  · 원원라벨 유통기한을 따르는 품목: 내부소비기한 = 소분한 날, 법적소비기한 = 원라벨 유통기한
  · 매장이 기한을 정한 품목(일·시간): 내부소비기한 = 시작 ~ 끝, 법적소비기한 = 비움
일수는 시작한 날을 1일째로 센다 (라벨 작성 예시: 로즈마리 25.11.19 ~ 25.11.25).
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

PATH = Path(__file__).resolve().parent / "data" / "guide" / "라벨.json"
KINDS = ("소분", "제조", "해동사용")
BLANK = "비워 둔다"
FIELDS = (("kind", "구분"), ("inner", "내부소비기한"), ("legal", "법적소비기한"))


@dataclass(frozen=True)
class Item:
    name: str
    kind: str
    sources: tuple[str, ...] = ()    # 유통기한을 옮겨 적을 원라벨
    days: int | None = None
    hours: int | None = None
    months: int | None = None
    memo: str = ""

    @property
    def day_word(self) -> str:
        """일수를 세기 시작하는 날."""
        return self.memo.removesuffix(" 기준") if self.memo.endswith("기준") else f"{self.kind}한 날"

    @property
    def period(self) -> str:
        """기준표에 적는 기한."""
        if self.sources:
            return "원라벨 유통기한" if self.sources == (self.name,) else " · ".join(self.sources) + " 유통기한"
        base = f"{self.hours}시간" if self.hours else f"{self.day_word}부터 {self.days}일" if self.days else f"제조일로부터 {self.months}개월"
        return f"{base} ({self.memo})" if self.memo and not self.days else base


@dataclass(frozen=True)
class Task:
    """빈 라벨 한 장. answer 와 options 의 열쇠는 kind·inner·legal."""
    item: Item
    answer: dict
    options: dict
    why: dict

    def text(self, picks: dict | None = None) -> str:
        p = picks or self.answer
        return " / ".join(p[k] for k, _ in FIELDS)

    def picks(self, text: str) -> dict:
        return dict(zip([k for k, _ in FIELDS], text.split(" / ")))

    def wrongs(self) -> tuple[str, ...]:
        """한 칸씩만 틀린 라벨 (검토지·테스트용)."""
        return tuple(self.text({**self.answer, k: next(o for o in self.options[k] if o != self.answer[k])}) for k, _ in FIELDS)


@lru_cache(maxsize=1)
def items() -> dict[str, Item]:
    raw = json.loads(PATH.read_text(encoding="utf-8"))["품목"]
    return {r["이름"]: Item(r["이름"], r["구분"], tuple(r.get("유통기한", ())), r.get("일"), r.get("시간"), r.get("개월"), r.get("메모", "")) for r in raw}


def ymd(d: date) -> str:
    return f"{d:%y.%m.%d}"


def _span(start: datetime, *, days=None, hours=None) -> str:
    if days:
        return f"{ymd(start)} ~ {ymd(start + timedelta(days=days - 1))}"
    end = start + timedelta(hours=hours)
    return f"{start.month}/{start.day} {start:%H:%M} ~ {end.month}/{end.day} {end:%H:%M}"


def task(q: dict, seed: str = "") -> Task:
    """q: {"품목", "날짜": "2026-12-19", "시각": "10:00"(시간 기준일 때), "유통기한": {봉투: 날짜}, "다른날짜": 헷갈릴 날짜}."""
    it = items()[q["품목"]]
    start = datetime.fromisoformat(q["날짜"] + "T" + q.get("시각", "00:00"))
    bags = {k: ymd(date.fromisoformat(v)) for k, v in q.get("유통기한", {}).items()}
    other = datetime.fromisoformat(q["다른날짜"]) if q.get("다른날짜") else None
    if it.months:
        raise ValueError(f"{it.name}: 개월 기준은 날짜 채우기 문항으로 만들지 않는다")
    if it.sources:
        many = len(it.sources) > 1 or it.sources != (it.name,)
        full = " · ".join(f"{s} {bags[s]}" if many else bags[s] for s in it.sources)
        inner = [ymd(start), _span(start, days=7), _span(start, days=3)]
        legal = [full, BLANK]
        if len(it.sources) > 1:
            legal += [f"{s} {bags[s]}" for s in (it.sources[0], it.sources[-1])]
        else:
            legal += [f"{k} {v}" for k, v in bags.items() if k not in it.sources] + [_prefix(it, many) + ymd(start + timedelta(days=29))]
        why = {"inner": f"{it.kind}한 날짜만 적어요.",
               "legal": "들어간 세 가지의 유통기한을 모두 적어요." if len(it.sources) > 1 else f"{it.sources[0]} 원라벨의 유통기한을 그대로 옮겨요."}
    else:
        if it.hours:
            inner = [_span(start, hours=h) for h in (it.hours, *[x for x in (6, 12, 24, 48) if x != it.hours][:3])]
            why = {"inner": f"만든 시각부터 {it.hours}시간이라 시각까지 적어요."}
        else:
            inner = [_span(start, days=n) for n in (it.days, *[x for x in (3, 7, 14, 30) if x != it.days])][:3]
            inner.append(_span(other, days=it.days) if other else _span(start, days=14 if it.days != 14 else 10))
            why = {"inner": f"{it.day_word}을 1일째로 세어 {it.days}일째 되는 날까지예요."}
        legal = [BLANK, *(["원라벨 유통기한"] if not bags else list(bags.values())), ymd(start)]
        why["legal"] = "매장에서 정한 기한을 쓰는 품목이라 비워 둬요."
    why["kind"] = f"{it.name}{_josa(it.name)} {it.kind}에 표시해요."
    answer = {"kind": it.kind, "inner": inner[0], "legal": legal[0]}
    options = {"kind": KINDS}
    for k, opts in (("inner", inner), ("legal", legal)):
        opts = list(dict.fromkeys(opts))
        random.Random(seed + k).shuffle(opts)
        options[k] = tuple(opts)
    return Task(it, answer, options, why)


def _prefix(it: Item, many: bool) -> str:
    return f"{it.sources[0]} " if many else ""


def _josa(word: str) -> str:
    """은/는. 괄호·숫자로 끝나면 는."""
    c = word[-1]
    return "은" if "가" <= c <= "힣" and (ord(c) - 0xAC00) % 28 else "는"
