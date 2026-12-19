"""화면 문장을 자연스럽게 만드는 작은 도구 (Streamlit 비의존)."""
import re


def josa(word: str, pair: str) -> str:
    """받침에 맞는 조사를 붙인다. josa("짜사이", "이가") → "짜사이가". 괄호 속 말은 빼고 본다."""
    core = re.sub(r"\([^)]*\)|[^0-9A-Za-z가-힣]", "", word)
    last = core[-1:] or "가"
    if "가" <= last <= "힣":
        tail = (ord(last) - 0xAC00) % 28 > 0
    else:
        tail = last.upper() in "013678LMNR"
    return word + (pair[0] if tail else pair[1])


def short(item: str) -> str:
    """'샤오롱바오(소)_2kg/pk' → '샤오롱바오(소)'."""
    return re.sub(r"_.*$", "", item).strip() or item
