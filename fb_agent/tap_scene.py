"""그림을 직접 누르는 교육 장면 컴포넌트 (CCv2).

learn  : 자리를 누르면 이름과 설명이 그림 아래에 나온다. 서버를 다시 부르지 않는다.
ask    : 이름을 가린 그림에서 자리를 고르고 확인을 누르면 고른 자리 번호를 돌려준다.
result : 누른 자리와 맞는 자리를 그림에 함께 표시한다.
"""
import base64
import io
from functools import lru_cache

import streamlit as st
from streamlit.errors import StreamlitAPIException

import guide as G

_CSS = """
:host, .root { display: block; font-family: var(--st-font), sans-serif; color: #333D4B; word-break: keep-all; }
.stage { position: relative; margin: 0 auto; background: #fff; border: 1px solid #E5E8EB; border-radius: 12px; overflow: hidden; }
.stage img { display: block; width: 100%; }
.tiles { display: grid; gap: 8px; }
button { font: inherit; cursor: pointer; -webkit-tap-highlight-color: transparent; }
.spot { position: absolute; box-sizing: border-box; padding: 0; background: transparent; border: 1.5px solid #8B95A1; border-radius: 3px; color: #191F28; font-size: 12px; font-weight: 700; }
.spot.round { border-radius: 50%; }
.spot.plain:not(.on) { border-color: transparent; }
.spot.hide { background: #fff; }
.spot.dot { width: 38px; height: 38px; margin: -19px 0 0 -19px; border-radius: 50%; background: #fff; }
.spot::after { content: ""; position: absolute; inset: -5px; }
.tile { position: relative; padding: 0; background: #fff; border: 1.5px solid #D1D6DB; border-radius: 10px; overflow: hidden; color: #191F28; font-size: 13px; font-weight: 600; line-height: 1.3; }
.tile img { display: block; width: 100%; aspect-ratio: var(--ar); object-fit: cover; }
.tile span { display: block; padding: 7px 4px; }
.seen { border-color: #3182F6; }
.row { display: block; width: 100%; padding: 6px 12px; text-align: left; font-size: 13.5px; }
.big { margin-top: 10px; border-radius: 12px; overflow: hidden; border: 1px solid #E5E8EB; }
.big img { display: block; width: 100%; max-height: 260px; object-fit: cover; }
.on { border-color: #3182F6; box-shadow: 0 0 0 2px #3182F6; z-index: 2; }
.spot.on.hide, .spot.on.dot { background: #E8F3FF; }
.right { border-color: #3182F6; box-shadow: 0 0 0 2px #3182F6; z-index: 2; }
.wrong { border-color: #D63A3F; box-shadow: 0 0 0 2px #D63A3F; z-index: 2; }
button:focus-visible { outline: 3px solid #1B64DA; outline-offset: 2px; z-index: 3; }
button:disabled { cursor: default; }
.note { margin-top: 10px; padding: 10px 12px; min-height: 56px; box-sizing: border-box; background: #fff; border: 1px solid #E5E8EB; border-radius: 12px; font-size: 13.5px; line-height: 1.55; }
.note.float { position: sticky; bottom: calc(88px + env(safe-area-inset-bottom)); z-index: 5; box-shadow: 0 6px 18px rgba(25, 31, 40, 0.12); background: #1F3A5F; border-color: #1F3A5F; color: #E8F3FF; }
.note b { display: block; color: #191F28; font-size: 14.5px; }
.note.float b { color: #FFFFFF; }
.count { margin-top: 6px; font-size: 13px; color: #4E5968; }
.bar { position: fixed; left: 0; right: 0; bottom: 0; z-index: 1000; background: #fff; border-top: 1px solid #E5E8EB; padding: 12px max(16px, calc(50vw - 224px)) calc(12px + env(safe-area-inset-bottom)); }
.ok { display: block; width: 100%; min-height: 46px; border: 0; border-radius: 12px; background: #3182F6; color: #fff; font-size: 14.5px; font-weight: 700; }
.ok:disabled { background: #E5E8EB; color: #4E5968; }
"""

_JS = """
const seenByHost = new WeakMap()
export default function (component) {
  const { parentElement, data, setTriggerValue } = component
  const root = parentElement.querySelector(".root")
  const make = (tag, cls, text) => {
    const e = document.createElement(tag)
    if (cls) e.className = cls
    if (text !== undefined) e.textContent = text
    return e
  }
  // 같은 장면으로 다시 그려질 때는 눌러 본 표시를 이어 간다
  let memo = seenByHost.get(parentElement)
  if (!memo || memo.sig !== data.sig) { memo = { sig: data.sig, seen: new Set(), pick: null }; seenByHost.set(parentElement, memo) }
  root.replaceChildren()

  const stage = make("div", data.tiles ? "tiles" : "stage")
  if (data.max_width) stage.style.maxWidth = data.max_width + "px"
  if (data.tiles) stage.style.gridTemplateColumns = `repeat(${data.tiles}, 1fr)`
  else { const im = make("img"); im.src = data.image; im.alt = ""; stage.append(im) }

  const big = make("div", "big")
  big.hidden = true
  const note = make("div", "note"), count = make("div", "count")
  note.setAttribute("aria-live", "polite")
  const ok = make("button", "ok", "자리를 눌러 주세요")
  ok.disabled = true
  const names = new Set(data.spots.map(s => s.name).filter(Boolean))

  const els = data.spots.map((s, i) => {
    const b = make("button", data.tiles ? (s.image ? "tile" : "tile row") : "spot")
    b.type = "button"
    b.setAttribute("aria-label", s.label)
    if (data.tiles) {
      if (s.image) {
        const im = make("img"); im.src = s.image; im.alt = ""
        b.style.setProperty("--ar", data.ratio)
        b.append(im)
      }
      if (s.caption) b.append(make("span", "", s.caption))
    } else {
      if (s.round) b.classList.add("round")
      if (s.plain) b.classList.add("plain")
      if (s.hide) b.classList.add("hide")
      if (s.dot) b.classList.add("dot")
      b.style.left = (s.dot ? s.x + s.w / 2 : s.x) + "%"
      b.style.top = (s.dot ? s.y + s.h / 2 : s.y) + "%"
      if (!s.dot) { b.style.width = s.w + "%"; b.style.height = s.h + "%" }
    }
    if (s.mark) b.classList.add(s.mark)
    if (data.mode === "result" || s.fixed) b.disabled = true
    else b.onclick = () => { memo.pick = i; if (s.name) memo.seen.add(s.name); paint() }
    stage.append(b)
    return b
  })

  const paint = () => {
    const p = memo.pick
    els.forEach((b, i) => {
      const s = data.spots[i]
      const same = p !== null && s.group === data.spots[p].group
      b.classList.toggle("on", same)
      if (data.mode === "learn") b.classList.toggle("seen", memo.seen.has(s.name))
      if (!b.disabled) b.setAttribute("aria-pressed", String(same))
    })
    if (data.zoom && p !== null) {
      const im = make("img"); im.src = data.spots[p].image; im.alt = ""
      big.replaceChildren(im); big.hidden = false
    }
    if (data.mode === "learn") {
      note.replaceChildren()
      if (p === null) note.textContent = data.guide
      else note.classList.add("float"), note.append(make("b", "", data.spots[p].name), document.createTextNode(data.spots[p].text))
      count.textContent = memo.seen.size >= names.size ? "모두 봤어요. 이제 직접 해 봐요." : `${names.size}곳 중 ${memo.seen.size}곳을 봤어요`
    } else if (data.mode === "ask" && p !== null) {
      ok.disabled = false
      ok.textContent = "여기로 할게요"
    }
  }
  root.append(stage)
  if (data.zoom && data.mode !== "result") root.append(big)
  if (data.mode === "learn") root.append(note, count)
  if (data.mode === "ask") {
    ok.onclick = () => { ok.disabled = true; setTriggerValue("pick", data.spots[memo.pick].id) }
    const bar = make("div", "bar")
    bar.append(ok)
    root.append(bar)
  }
  if (data.mode !== "result") paint()
}
"""

def _register():
    return st.components.v2.component("tap_scene", html='<div class="root"></div>', css=_CSS, js=_JS)


_COMPONENT = _register()


def _uri(im) -> str:
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=88)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()


@lru_cache(maxsize=64)
def _pictures(sid: str, erase: bool, keep: tuple = ()):
    """장면 그림. 칸 배열이면 자리마다 한 장, 아니면 잘라 낸 한 장. erase 면 keep 에 없는 물건을 그림에서 지운다."""
    from PIL import Image, ImageDraw
    sc = G.scenes()[sid]
    if sc.columns and not sc.image:
        return tuple(_uri(Image.open(G.IMG_DIR / s.photo).convert("RGB")) if s.photo else None for s in sc.spots)
    im = Image.open(G.IMG_DIR / sc.image).convert("RGB")
    k = im.width / (sc.base_w or im.width)

    def crop(box, width):
        x, y, w, h = (v * k for v in box)
        out = im.crop((round(x), round(y), round(x + w), round(y + h)))
        return out if out.width <= width else out.resize((width, round(out.height * width / out.width)), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    boxes = [(b[:4], b[4] if len(b) > 4 else "#FFFFFF") for b in sc.erase]
    if erase:      # 점으로 묻는 장면은 물건 모양도 지운다 (모양만 보고 맞히지 않게)
        boxes += [((s.box[0] - 4, s.box[1] - 4, s.box[2] + 8, s.box[3] + 8), "#FFFFFF") for s in sc.spots
                  if not s.decoy and not s.background and s.name not in keep]
    for (x, y, w, h), color in boxes:
        d.rectangle((x * k, y * k, (x + w) * k, (y + h) * k), fill=color)
    if sc.columns:
        return tuple(_uri(crop(s.box, 400)) for s in sc.spots)
    if erase:      # 지우면서 끊긴, 남겨 두는 물건(매트지 등)의 테두리를 다시 긋는다
        for x, y, w, h in (s.box for s in sc.spots if s.background or (s.name in keep and not s.round)):
            d.rectangle((x * k, y * k, (x + w) * k, (y + h) * k), outline="#222222", width=round(2 * k))
    return (_uri(crop(sc.area, 1000)),)


def _draw(sid: str, mode: str, key: str, show=(), right: str | None = None, chosen: str | None = None):
    sc = G.scenes()[sid]
    dots = mode == "ask" and sc.ask_dots
    pics = _pictures(sid, dots, tuple(show) if dots else ())
    spots = []
    groups = {}                                             # 이름이 같은 자리(샘플러의 같은 맛 두 알)는 함께 고른다
    for i, s in enumerate(sc.spots):
        if (mode == "learn" and s.decoy) or (mode == "ask" and s.background) or (mode == "result" and s.decoy and s.name != chosen):
            continue
        hidden = mode == "ask" and not sc.captions and s.name not in show
        if dots and not hidden:
            continue                                        # 힌트로 남긴 물건은 그림에 그대로 보인다
        # 이름을 가린 자리는 이름을 브라우저로 보내지 않는다
        e = {"id": i, "group": groups.setdefault(s.name, i), "label": f"자리 {i + 1}" if hidden else s.name, "round": s.round, "fixed": mode == "ask" and s.name in show}
        if mode == "learn":
            e.update(name=s.name, text=s.text)
        if sc.columns:
            e.update(image=pics[i], caption="" if hidden or (mode == "learn" and not sc.learn_captions) else s.name)
        else:
            ax, ay, aw, ah = sc.area
            x, y, w, h = s.box
            e.update(x=(x - ax) / aw * 100, y=(y - ay) / ah * 100, w=w / aw * 100, h=h / ah * 100, hide=hidden, dot=dots, plain=s.background)
        if mode == "result":
            e["mark"] = "right" if s.name == right else "wrong" if s.name == chosen else ""
        spots.append(e)
    data = {"sig": key, "mode": mode, "guide": sc.guide, "spots": spots, "tiles": sc.columns, "max_width": sc.max_width, "zoom": sc.zoom,
            "image": None if sc.columns else pics[0]}
    if sc.columns:
        b = sc.spots[0].box
        data["ratio"] = f"{b[2]} / {b[3]}" if b else "3 / 2"
    args = dict(key=key, data=data, height="content", on_pick_change=lambda: None)
    try:
        return _COMPONENT(**args)
    except StreamlitAPIException as e:                      # 서버가 새로 뜬 뒤 모듈만 남아 있으면 다시 등록한다
        if "not registered" not in str(e):
            raise
        return _register()(**args)


def learn(sid: str, key: str):
    _draw(sid, "learn", key)


def ask(sid: str, key: str, show=()) -> str | None:
    """고른 자리 이름. 아직 확인을 누르지 않았으면 None."""
    pick = _draw(sid, "ask", key, show=show).pick
    return None if pick is None else G.scenes()[sid].spots[int(pick)].name


def result(sid: str, key: str, right: str, chosen: str):
    _draw(sid, "result", key, right=right, chosen=chosen)
