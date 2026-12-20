"""관리자 질문에 답하는 AI (Streamlit 비의존). OpenRouter 모델이 질문을 이해해 매장 자료 조회 도구를 골라 부르고, 그 결과를 엮어 답한다.

숫자는 모두 도구(assistant.TOOLS)가 실제 자료로 계산하고 모델은 고르기·비교·설명만 한다. 직원 이름은 '직원001' 로 바꿔 보내고 답에서 되돌린다.
모델이 막히거나 답을 못 내면 AiError 를 내고, 부르는 쪽이 규칙 답(assistant.reply)으로 넘어간다."""
from __future__ import annotations

import json
import re

import assistant as A
import notice_text as N
import training_agent as ta
from ops_agent import when

BACKUPS = ("z-ai/glm-5.3:free", "nvidia/nemotron-3.5-lightning:free")      # 고른 모델이 붐비면 OpenRouter 가 차례로 넘긴다 (모두 무료)
MAX_ROUNDS = 4          # 도구를 부르는 횟수 상한. 마지막에는 모은 자료로 답하게 한다
KEEP_TURNS = 6          # 이어 묻기를 이해하도록 함께 보내는 앞 대화 수
SYSTEM = """당신은 ORDO. 딘타이펑 수원점 점장을 돕는 매장 운영 에이전트다. 오늘은 {today}.
일하는 방법
- 매장 숫자·근무·재고·매출·매뉴얼 질문은 반드시 도구로 확인한 뒤 답한다. 한 번으로 모자라면 여러 도구를 부른다.
- 이름은 '직원001' 처럼 가려져 있으니 줄이지 말고 그대로 쓴다.
- 도구의 query 에는 날짜를 '12/25'처럼 숫자로, 품목·직원 이름은 그대로 적는다.
- '어떻게 짜지', '어떡하지' 처럼 판단을 묻는 질문에는 자료를 나열하지 말고 무엇을 하면 좋을지 먼저 한 문장으로 권하고, 이유가 되는 수치와 실행 순서를 붙인다.
- 자료끼리 어긋나면(예: 예측보다 작년 실적이 훨씬 높음) 그 차이를 짚어 준다.
- 도구 결과에 없는 숫자·이름·이유·추측은 쓰지 않는다. 왜 그런지 자료에 없으면 이유를 덧붙이지 않는다. 자료가 없으면 없다고 말한다.
- 발주·승인·스케줄 변경을 직접 했다고 말하지 않는다. 결정은 점장이 한다.
- 인사나 매장과 무관한 말에는 도구 없이 짧게 답한다.
매장 규칙
- 쉬는 시간: {breaks}
- 근무 코드: 알파벳이 출근 시각({codes}), S는 30분 늦게, 뒤 숫자는 퇴근 시각(20.5 = 20:30), + 는 주말·공휴일 근무.
- {deadline}
말투: 한국어 존댓말('~예요'), 짧고 구체적으로. 결론 한 문장 → 근거 2~4개 → 필요하면 할 일. 제목(#)·표·이모지는 쓰지 않고 굵은 글씨는 핵심 수치에만 쓴다. 규칙이나 사실을 하나만 묻는 질문과 인사에는 1~2문장으로 끝낸다. 그 밖에는 200~450자."""


class AiError(Exception):
    pass


def _specs() -> list[dict]:
    q = {"type": "object", "properties": {"query": {"type": "string", "description": "조회할 내용. 날짜·품목·직원 이름을 넣은 짧은 한국어 문장"}}, "required": ["query"]}
    return [{"type": "function", "function": {"name": k, "description": d, "parameters": q}} for k, (_, d) in A.TOOLS.items()]


class Mask:
    """직원 이름 ↔ '직원001'. 모델에 보낼 글에서 이름을 바꾸고, 받은 글에서 되돌린다."""

    def __init__(self, names):
        self.to = {n: f"직원{i:03d}" for i, n in enumerate(sorted(set(names), key=lambda x: (-len(x), x)), 1)}
        self.back = {v: k for k, v in self.to.items()}

    def hide(self, text: str) -> str:
        for n, t in self.to.items():
            text = text.replace(n, t)
        return text

    def show(self, text: str) -> str:
        return re.sub(r"직원\s?(\d{2,3})(?!\d)", lambda m: self.back.get(f"직원{int(m.group(1)):03d}", m.group(0)), text)


def _call(messages: list, key: str, model: str, post, tools: bool) -> dict:
    body = {"model": model, "models": [model, *(m for m in BACKUPS if m != model)][:3], "max_tokens": 6000, "temperature": 0.3,
            "reasoning": {"effort": "low"}, "messages": messages, "tools": _specs(), "tool_choice": "auto" if tools else "none"}
    try:
        status, data = post(ta.OPENROUTER_URL, {"Authorization": f"Bearer {key}", "X-Title": "ORDO"}, body)
    except Exception as e:
        raise AiError(f"연결하지 못했어요 ({type(e).__name__})") from e
    if status != 200 or "error" in data or not data.get("choices"):
        if status == 429 and "per-day" in str(data.get("error")):
            raise AiError("오늘 쓸 수 있는 무료 AI 횟수를 다 썼어요. 내일 오전 9시에 다시 채워져요")
        raise AiError({401: "API 키가 올바르지 않아요", 402: "크레딧이 모자라요", 429: "무료 모델 요청이 몰렸어요"}.get(status, f"AI 오류 {status}"))
    return data["choices"][0].get("message") or {}


def _clean(text: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    return re.sub(r"^#{1,6}\s*(.+)$", r"**\1**", text, flags=re.M).strip()


def ask(q: str, ctx, key: str, model: str, history: list[dict] = (), plans: list | None = None, step=lambda name, query: None, post=ta._post) -> A.Reply:
    """질문 하나에 답한다. history = [{role, content}], step(도구, 질의) = 지금 무엇을 찾는지 화면에 알리는 함수."""
    mask = Mask(A._staff_names())
    msgs = [{"role": "system", "content": SYSTEM.format(today=f"{ctx.today:%Y년} {when(ctx.today)}", breaks=N.BREAK, codes=", ".join(f"{c}={h}시" for c, h in N.CODES), deadline=N.DEADLINE)}]
    msgs += [{"role": m["role"], "content": mask.hide(m["content"])[:1500]} for m in list(history)[-KEEP_TURNS:]]
    msgs.append({"role": "user", "content": mask.hide(q)})
    used, links, facts, seen = [], [], [], {}

    def look(name: str, query: str) -> str:
        if (name, query) not in seen:
            step(name, query)
            r = A.run_tool(name, query, ctx, plans)
            seen[name, query] = r.text
            used.extend(r.used)
            links.extend(r.links)
            facts.append((A.TOOLS[name][1].split(":")[0] if name in A.TOOLS else name, query, r.text))
        return mask.hide(seen[name, query])[:4000]

    first = A.choose(q, ctx)            # 낱말만 봐도 필요한 자료가 분명하면 미리 찾아 함께 보낸다 (모델을 한 번 덜 부른다)
    if first:
        msgs.append({"role": "assistant", "content": "", "tool_calls": [{"id": f"pre{i}", "type": "function", "function": {"name": t, "arguments": json.dumps({"query": mask.hide(q)}, ensure_ascii=False)}} for i, t in enumerate(first)]})
        msgs += [{"role": "tool", "tool_call_id": f"pre{i}", "content": look(t, q)} for i, t in enumerate(first)]
    for i in range(MAX_ROUNDS):
        m = _call(msgs, key, model, post, tools=i < MAX_ROUNDS - 1)
        calls = m.get("tool_calls") or []
        if not calls:
            text = _clean(mask.show(m.get("content") or ""))
            if not text:
                raise AiError("답을 만들지 못했어요")
            return A.Reply(text, list(dict.fromkeys(used)), list(dict.fromkeys(links))[:3], facts)
        msgs.append({"role": "assistant", "content": m.get("content") or "", "tool_calls": calls})
        for c in calls[:5]:
            name = (c.get("function") or {}).get("name", "")
            try:
                query = str(json.loads(c["function"].get("arguments") or "{}").get("query") or q)
            except (ValueError, AttributeError):
                query = q
            msgs.append({"role": "tool", "tool_call_id": c.get("id", ""), "content": look(name, mask.show(query))})
        for c in calls[5:]:
            msgs.append({"role": "tool", "tool_call_id": c.get("id", ""), "content": "한 번에 5개까지만 조회할 수 있어요."})
    raise AiError("답을 만들지 못했어요")


def draft_reply(text: str, today, key: str, model: str, post=ta._post) -> str:
    """직원 채팅에 보낼 답장 초안. 매장 규칙과 매뉴얼에서 찾은 내용만 근거로 쓴다."""
    manual, _ = A.manual_answer(text)
    body = (f"음식점 점장이 직원 채팅에 보낼 답장을 2문장 이내, 친근한 존댓말로 써 주세요. 오늘은 {when(today)}. 이모지와 이름은 쓰지 마세요.\n"
            f"아래에 없는 규칙·숫자·약속은 만들지 말고, 점장이 정해야 하는 일이면 확인해 보고 알려 주겠다고 쓰세요.\n"
            f"매장 규칙: 쉬는 시간 {N.BREAK} {N.DEADLINE} 첫 출근 준비물 {', '.join(N.CLOTHES)}. 서류 {', '.join(N.PAPERS)}.\n"
            + (f"매뉴얼: {manual[:600]}\n" if manual else "") + f"직원의 글: {text}\n답장만 쓰세요.")
    m = _call([{"role": "user", "content": Mask(A._staff_names()).hide(body)}], key, model, post, tools=False)
    out = _clean(m.get("content") or "").strip('"“” ')
    if not out:
        raise AiError("초안을 만들지 못했어요")
    return out[:400]
