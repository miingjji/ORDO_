"""학습 카드 컴포넌트 (CCv2): 설명을 한 문장씩 보여 주고, 핵심 낱말은 가려 두었다가 눌러서 확인한다. 끝까지 보면 문제로 넘어간다."""
import re

import streamlit as st
from streamlit.errors import StreamlitAPIException

import guide as G
import guide_art

_QTY = re.compile(r"\d+(?:[.,~]\d+)*\s*(?:°|kg|g|ml|℃|도|%|초|분|시간|회|개월|개|장|잔|알|판|번|명|단계|일)")
_QUOTE = re.compile(r'["“]([^"”]{4,28})["”]')


def blank(text: str, answers: tuple[str, ...]) -> tuple[str, str, str]:
    """(앞, 가릴 말, 뒤). 문제의 정답이 문장에 있으면 그 말, 없으면 수량, 없으면 짧은 멘트를 가린다."""
    hits = [a.strip('“”". ') for a in answers if 2 <= len(a.strip('“”". ')) <= 18 and a.strip('“”". ') in text]
    word = max(hits, key=len) if hits else None
    if word is None:
        m = _QTY.search(text)
        word = m.group(0) if m else None
    if word is None:
        m = _QUOTE.search(text)
        word = m.group(1) if m else None
    if word is None:
        return text, "", ""
    i = text.index(word)
    return text[:i], word, text[i + len(word):]


def pages(c: G.Concept) -> list[dict]:
    answers = tuple(q.answer for q in c.questions if not q.label)
    if "①" in c.explain:                # 번호로 이어지는 말은 한 장에 줄을 나눠 보여 준다
        texts = [re.sub(r"\s*([①-⑩])", r"\n\1", c.explain).strip()]
    else:
        texts = []
        for t in G.sentences(c.explain):        # 아주 짧은 문장은 앞 장에 붙인다
            if texts and len(texts[-1]) + len(t) <= 62:
                texts[-1] += " " + t
            else:
                texts.append(t)
    return [dict(zip(("pre", "word", "post"), blank(t, answers))) for t in texts]


_CSS = """
:host, .root { display: block; font-family: var(--st-font), sans-serif; color: #191F28; word-break: keep-all; }
.pic { width: 100%; aspect-ratio: 360 / 176; object-fit: cover; border-radius: 22px; display: block; }
.dots { display: flex; gap: 6px; justify-content: center; margin: 18px 0 4px; }
.dots i { width: 8px; height: 8px; border-radius: 8px; background: #D1D6DB; transition: width 0.25s cubic-bezier(0.16, 1, 0.3, 1); }
.dots i.on { width: 24px; background: #3182F6; }
.say { font-size: 17px; line-height: 1.6; font-weight: 600; letter-spacing: -0.01em; min-height: 140px; white-space: pre-line; padding: 12px 2px; animation: in 0.3s cubic-bezier(0.16, 1, 0.3, 1); text-wrap: pretty; }
@keyframes in { from { transform: translateX(24px); opacity: 0.2; } to { transform: none; opacity: 1; } }
button { font: inherit; cursor: pointer; -webkit-tap-highlight-color: transparent; }
.key { display: inline; border: 0; border-radius: 10px; padding: 3px 10px; background: #FFE08A; color: transparent; font-weight: 750; box-decoration-break: clone; -webkit-box-decoration-break: clone; }
.key.open { background: #E8F3FF; color: #1B64DA; animation: pop 0.28s cubic-bezier(0.16, 1, 0.3, 1); }
@keyframes pop { from { transform: scale(0.94); } to { transform: none; } }
.hint { font-size: 13px; color: #6B7684; text-align: center; min-height: 20px; }
.bar { position: fixed; left: 0; right: 0; bottom: 0; z-index: 1000; background: #fff; display: flex; gap: 10px; padding: 12px max(16px, calc(50vw - 224px)) calc(12px + env(safe-area-inset-bottom)); }
.ok { flex: 1; min-height: 56px; border: 0; border-radius: 16px; background: #3182F6; color: #fff; font-size: 16px; font-weight: 700; }
.back { width: 76px; min-height: 56px; border: 0; border-radius: 16px; background: #F2F4F6; color: #4E5968; font-size: 15px; font-weight: 650; }
button:focus-visible { outline: 3px solid #1B64DA; outline-offset: 2px; }
@media (prefers-reduced-motion: reduce) { .say, .key.open { animation: none; } .dots i { transition: none; } }
"""
_JS = """
const memory = new WeakMap()
export default function ({ parentElement, data, setTriggerValue }) {
  const root = parentElement.querySelector(".root")
  const make = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x !== undefined) e.textContent = x; return e }
  let m = memory.get(parentElement)
  if (!m || m.sig !== data.sig) { m = { sig: data.sig, at: 0, open: new Set() }; memory.set(parentElement, m) }
  const paint = () => {
    const p = data.pages[m.at], last = m.at === data.pages.length - 1, hidden = p.word && !m.open.has(m.at)
    root.replaceChildren()
    const im = make("img", "pic"); im.src = data.image; im.alt = ""; root.append(im)
    const dots = make("div", "dots"); data.pages.forEach((_, i) => dots.append(make("i", i === m.at ? "on" : ""))); root.append(dots)
    const say = make("div", "say"); say.setAttribute("aria-live", "polite"); say.append(p.pre)
    if (p.word) {
      const k = make("button", hidden ? "key" : "key open", p.word); k.type = "button"
      k.setAttribute("aria-label", hidden ? "가려진 말 확인하기" : p.word)
      k.onclick = () => { m.open.add(m.at); paint() }
      say.append(k, p.post)
    }
    root.append(say, make("div", "hint", hidden ? "가려진 말을 먼저 떠올려 보세요" : ""))
    const bar = make("div", "bar")
    if (m.at > 0) { const b = make("button", "back", "이전"); b.type = "button"; b.onclick = () => { m.at--; paint() }; bar.append(b) }
    const ok = make("button", "ok", hidden ? "확인하기" : last ? data.end : "다음"); ok.type = "button"
    ok.onclick = () => { if (hidden) { m.open.add(m.at); paint() } else if (last) { ok.disabled = true; setTriggerValue("done", true) } else { m.at++; paint() } }
    bar.append(ok); root.append(bar)
  }
  paint()
}
"""


def _register():
    return st.components.v2.component("story_card", html='<div class="root"></div>', css=_CSS, js=_JS)


_COMPONENT = _register()


def show(c: G.Concept, key: str, end: str) -> bool:
    """끝까지 보고 마지막 버튼을 누르면 True."""
    args = dict(key=key, height="content", on_done_change=lambda: None, data={"sig": key, "image": guide_art.picture(c), "pages": pages(c), "end": end})
    try:
        return bool(_COMPONENT(**args).done)
    except StreamlitAPIException as e:
        if "not registered" not in str(e):
            raise
        return bool(_register()(**args).done)
