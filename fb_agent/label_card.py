"""빈 라벨을 손으로 채우는 컴포넌트. 매장 라벨지와 같은 네 칸(품목명·내부소비기한·법적소비기한·담당자)을 그린다.

learn : 다 적은 라벨의 칸을 눌러 적는 법을 읽는다.
write : 구분 → 내부소비기한 → 법적소비기한을 채우고 '라벨 붙이기'를 누른다. 정답은 브라우저로 보내지 않는다.
result: 틀린 칸에 내가 쓴 것과 맞는 것을 함께 보여 준다.
"""
from __future__ import annotations

import json

import streamlit as st
from streamlit.errors import StreamlitAPIException

import label_rules as L

_CSS = """
:host, .root { display: block; font-family: var(--st-font), sans-serif; color: #333D4B; word-break: keep-all; }
button { font: inherit; color: inherit; cursor: pointer; -webkit-tap-highlight-color: transparent; }
button:focus-visible { outline: 3px solid #1B64DA; outline-offset: 2px; z-index: 3; }
button:disabled { cursor: default; }
.label { border: 2px solid #191F28; border-radius: 4px 18px 4px 4px; background: #fff; overflow: hidden; }
.cell { display: grid; grid-template-columns: 9.4rem 1fr; width: 100%; padding: 0; border: 0; border-bottom: 1px solid #191F28; background: transparent; text-align: left; min-height: 48px; }
.cell:last-child { border-bottom: 0; }
.cell .t { display: flex; flex-direction: column; justify-content: center; gap: 4px; padding: 8px 2px; border-right: 1px solid #191F28; text-align: center; font-size: 13.5px; font-weight: 600; color: #191F28; }
.cell .v { display: flex; flex-direction: column; justify-content: center; padding: 8px 10px; font-size: 14.5px; font-weight: 700; color: #191F28; line-height: 1.4; font-variant-numeric: tabular-nums; }
.cell .v.empty { color: #6B7684; font-size: 13.5px; font-weight: 500; }
.cell.on { background: #E8F3FF; box-shadow: inset 0 0 0 2px #3182F6; }
.kinds { display: flex; justify-content: center; gap: 0; font-size: 13px; font-weight: 500; white-space: nowrap; }
.kinds span { padding: 1px 4px; border: 2px solid transparent; border-radius: 50%; }
.kinds .pick { border-color: #3182F6; font-weight: 700; }
.kinds .bad { border-color: #D63A3F; }
.x { color: #D63A3F; text-decoration: line-through; font-size: 13.5px; font-weight: 600; }
.r { color: #1B64DA; }
h4 { margin: 18px 0 8px; font-size: 13.5px; font-weight: 700; color: #191F28; }
.opts { display: grid; gap: 8px; }
.opt { min-height: 46px; padding: 10px 14px; text-align: left; background: #fff; border: 1.5px solid #D1D6DB; border-radius: 12px; font-size: 14.5px; font-weight: 600; color: #191F28; line-height: 1.4; font-variant-numeric: tabular-nums; }
.opt.on { border-color: #3182F6; background: #E8F3FF; }
.opts.three { grid-template-columns: repeat(3, 1fr); } .three .opt { text-align: center; padding: 10px 4px; }
.note { margin-top: 10px; padding: 10px 12px; min-height: 56px; box-sizing: border-box; border: 1px solid #E5E8EB; border-radius: 12px; font-size: 13.5px; line-height: 1.55; }
.note b { display: block; color: #191F28; font-size: 14.5px; }
.bar { position: fixed; left: 0; right: 0; bottom: 0; z-index: 1000; background: #fff; border-top: 1px solid #E5E8EB; padding: 12px max(16px, calc(50vw - 224px)) calc(12px + env(safe-area-inset-bottom)); }
.ok { display: block; width: 100%; min-height: 46px; border: 0; border-radius: 12px; background: #3182F6; color: #fff; font-size: 14.5px; font-weight: 700; }
.ok:disabled { background: #E5E8EB; color: #4E5968; }
"""

_JS = """
const memos = new WeakMap()
export default function (component) {
  const { parentElement, data, setTriggerValue } = component
  const root = parentElement.querySelector(".root")
  const make = (tag, cls, text) => {
    const e = document.createElement(tag)
    if (cls) e.className = cls
    if (text !== undefined) e.textContent = text
    return e
  }
  let memo = memos.get(parentElement)
  if (!memo || memo.sig !== data.sig) { memo = { sig: data.sig, picks: {}, at: data.mode === "write" ? "kind" : null }; memos.set(parentElement, memo) }
  const order = ["kind", "inner", "legal"], titles = { kind: "소분했나요, 제조했나요?", inner: "내부소비기한에 적을 것은?", legal: "법적소비기한에 적을 것은?" }
  const write = data.mode === "write", learn = data.mode === "learn"

  // 긴 값은 봉투마다, 시각이 있으면 시작과 끝을 나눠 두 줄로
  const lines = s => s.includes(":") ? s.split(" ~ ").map((x, i) => i ? "~ " + x : x) : s.split(" · ")

  const paint = () => {
    root.replaceChildren()
    const picks = write ? memo.picks : data.picks
    const label = make("div", "label")
    const cell = (key, title, fill) => {
      const tap = learn || (write && (key === "inner" || key === "legal"))
      const c = make(tap ? "button" : "div", "cell" + (memo.at === key || (memo.at === "kind" && key === "inner") ? " on" : ""))
      if (tap) { c.type = "button"; c.onclick = () => { memo.at = write && key === "inner" && !memo.picks.kind ? "kind" : key; paint() } }
      const t = make("span", "t", title), v = make("span", "v")
      fill(v, t)
      c.append(t, v); label.append(c)
    }
    const value = key => v => {
      const mine = picks[key], right = data.right && data.right[key]
      if (!mine) { v.classList.add("empty"); v.textContent = "적을 칸"; return }
      const show = s => s === data.blank ? "(비움)" : s
      if (right && right !== mine) [[mine, "x"], [right, "r"]].forEach(([s, c]) => lines(show(s)).forEach(x => v.append(make("span", c, x))))
      else if (mine === data.blank) { v.classList.add("empty"); v.textContent = "(비움)" }
      else lines(mine).forEach(x => v.append(make("span", "", x)))
    }
    cell("name", "품목명", v => v.append(make("span", "", data.name)))
    cell("inner", "내부소비기한", (v, t) => {
      const ks = make("span", "kinds")
      data.kinds.forEach(k => {
        const right = data.right ? data.right.kind : picks.kind
        ks.append(make("span", k === right ? "pick" : k === picks.kind ? "pick bad" : "", k))
      })
      t.append(ks); value("inner")(v)
    })
    cell("legal", "법적소비기한", value("legal"))
    cell("who", "담당자", v => v.append(make("span", "", "내 이름")))
    root.append(label)

    if (learn) {
      const note = make("div", "note")
      note.setAttribute("aria-live", "polite")
      if (memo.at) note.append(make("b", "", data.notes[memo.at][0]), document.createTextNode(data.notes[memo.at][1]))
      else note.textContent = "라벨의 칸을 눌러 무엇을 적는지 보세요."
      root.append(note)
    }
    if (write) {
      const left = order.filter(k => !memo.picks[k])
      if (memo.at) {
        root.append(make("h4", "", titles[memo.at]))
        const box = make("div", "opts" + (memo.at === "kind" ? " three" : ""))
        data.options[memo.at].forEach(o => {
          const b = make("button", "opt" + (memo.picks[memo.at] === o ? " on" : ""))
          o.split(" · ").forEach(x => b.append(make("div", "", x)))
          b.type = "button"
          b.onclick = () => { memo.picks[memo.at] = o; memo.at = order.find(k => !memo.picks[k]) || null; paint() }
          box.append(b)
        })
        root.append(box)
      } else {
        root.append(make("h4", "", "다 적었어요. 고칠 곳이 있으면 눌러서 바꿔요."))
        const box = make("div", "opts")
        const b = make("button", "opt", "구분 바꾸기 (지금: " + memo.picks.kind + ")")
        b.type = "button"; b.onclick = () => { memo.at = "kind"; paint() }
        box.append(b); root.append(box)
      }
      const bar = make("div", "bar"), ok = make("button", "ok", left.length ? `${left.length}칸 남았어요` : "라벨 붙이기")
      ok.type = "button"; ok.disabled = left.length > 0
      ok.onclick = () => { ok.disabled = true; setTriggerValue("done", JSON.stringify(memo.picks)) }
      bar.append(ok); root.append(bar)
    }
  }
  paint()
}
"""


def _register():
    return st.components.v2.component("label_card", html='<div class="root"></div>', css=_CSS, js=_JS)


_COMPONENT = _register()


def _draw(task: L.Task, mode: str, key: str, **extra):
    args = dict(key=key, height="content", on_done_change=lambda: None,
                data={"sig": key, "mode": mode, "name": task.item.name, "kinds": L.KINDS, "blank": L.BLANK, **extra})
    try:
        return _COMPONENT(**args)
    except StreamlitAPIException as e:                      # 서버가 새로 뜬 뒤 모듈만 남아 있으면 다시 등록한다
        if "not registered" not in str(e):
            raise
        return _register()(**args)


def learn(task: L.Task, key: str):
    notes = {"name": ("품목명", "제품 정보에 적힌 이름과 똑같이 적어요."),
             "inner": (f"내부소비기한 · {task.item.kind}", f"{task.why['kind']} {task.why['inner']}"),
             "legal": ("법적소비기한", task.why["legal"]),
             "who": ("담당자", "누가 적었는지 알아볼 수 있게 정확히 적어요.")}
    _draw(task, "learn", key, picks=task.answer, notes=notes)


def write(task: L.Task, key: str) -> str | None:
    """채운 라벨. 아직 '라벨 붙이기'를 누르지 않았으면 None. 보기에 없는 값은 받지 않는다."""
    done = _draw(task, "write", key, options=task.options).done
    if not done:
        return None
    picks = json.loads(done)
    return task.text(picks) if all(picks.get(k) in task.options[k] for k, _ in L.FIELDS) else None


def result(task: L.Task, key: str, chosen: str):
    _draw(task, "result", key, picks=task.picks(chosen), right=task.answer)
