"""매장이 매주 올리는 안내 문구 (Streamlit 비의존). 소식 화면의 고정 안내와 에이전트 답장 초안이 같은 내용을 쓴다."""
import re

WEEKLY = "이번 주 스케줄 공지드립니다.\n스케줄 신청은 매주 수요일 17시 이전까지 받습니다."
CODES = (("A", 9), ("B", 10), ("C", 11), ("D", 12), ("E", 13), ("F", 14), ("I", 17), ("J", 18))
CODE_NOTE = "S는 30분 단위예요. 예: CS는 11시 30분 출근"
PAPERS = ("보건증", "통장사본", "주민등록등본")
CLOTHES = ("검정바지", "검정신발(올검)", "검정양말", "흰나시(반팔)", "머리망")
FIRST_DAY = "신입 직원분들은 스케줄을 꼼꼼히 확인해 주시고, 첫 출근 날 10분 정도 일찍 와 주세요."
DEADLINE = "스케줄 신청은 매주 수요일 17시 이전까지 받아요."

_CODE = re.compile(r"(?<![A-Za-z])([A-K])(S?)(?=\s*(?:는|은|면|이면|가|출근|조|코드|\?|\d|$))", re.I)


def code_answer(text: str) -> str | None:
    """'CS면 몇 시 출근이에요?' → 출근 시각. 안내문에 없는 코드는 답하지 않는다."""
    m = _CODE.search(text)
    hour = dict(CODES).get(m.group(1).upper()) if m else None
    if hour is None:
        return None
    half = bool(m.group(2))
    return f"{m.group(1).upper()}{'S' if half else ''}는 {hour}시{' 30분' if half else ''} 출근이에요."
