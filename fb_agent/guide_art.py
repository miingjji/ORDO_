"""교육 화면의 매장 장면 그림 (SVG). 개념마다 어떤 상황인지 글을 읽기 전에 알아보게 한다. 매뉴얼 사진이 아니라 상황 표시용 그림이다."""
import base64
from functools import lru_cache

import guide as G

W, H = 360, 176
NAVY, BLUE, SKY, PALE, WOOD, SKIN = "#23395D", "#3182F6", "#CFE4FF", "#E8F3FF", "#E7B983", "#F7CDAA"


def _person(x, y, hair="#3B2F2F", top=BLUE, staff=False, mood="smile", arm=None, flip=False):
    """허리 위 사람. (x, y) = 얼굴 가운데."""
    mouth = {"smile": f'<path d="M{x-7} {y+7}q7 7 14 0" stroke="#8A4B32" stroke-width="2.4" fill="none" stroke-linecap="round"/>',
             "sad": f'<path d="M{x-6} {y+11}q6 -6 12 0" stroke="#8A4B32" stroke-width="2.4" fill="none" stroke-linecap="round"/>',
             "talk": f'<ellipse cx="{x}" cy="{y+9}" rx="5" ry="4.2" fill="#8A4B32"/>'}[mood]
    body = f'<path d="M{x-31} {y+76}v-22q0-24 24-26h14q24 2 24 26v22z" fill="{"#fff" if staff else top}"/>'
    if staff:
        body += f'<path d="M{x-19} {y+76}v-36h38v36z" fill="{NAVY}"/><path d="M{x-19} {y+42}l5-15M{x+19} {y+42}l-5-15" stroke="{NAVY}" stroke-width="4"/>'
    cap = f'<path d="M{x-22} {y-5}q0-24 22-24t22 24q-5-9-13-11q-14 8-31 11z" fill="{hair}"/>'
    eyes = f'<circle cx="{x-7.5}" cy="{y-1}" r="2.2" fill="#2B2B2B"/><circle cx="{x+7.5}" cy="{y-1}" r="2.2" fill="#2B2B2B"/><circle cx="{x-13}" cy="{y+6}" r="3" fill="#F4A58A" opacity=".55"/><circle cx="{x+13}" cy="{y+6}" r="3" fill="#F4A58A" opacity=".55"/>'
    s = -1 if flip else 1
    hand = ""
    if arm:
        ax, ay = x + s * arm[0], y + arm[1]
        hand = f'<path d="M{x+s*24} {y+42}Q{(x+s*24+ax)/2} {y+58} {ax} {ay}" stroke="{"#fff" if staff else top}" stroke-width="13" fill="none" stroke-linecap="round"/><circle cx="{ax}" cy="{ay}" r="7.5" fill="{SKIN}"/>'
    return f'<g>{body}<rect x="{x-7}" y="{y+14}" width="14" height="16" fill="{SKIN}"/><circle cx="{x}" cy="{y}" r="21" fill="{SKIN}"/>{cap}{eyes}{mouth}{hand}</g>'


def _steamer(x, y, k=1.0, lid=False, steam=True):
    d = "".join(f'<path d="M{cx} {-11}q-9 0-9 8h18q0-8-9-8z" fill="#FFF8EC" stroke="#E4CFAE" stroke-width="1.2"/><path d="M{cx} -11v4M{cx-4} -9l2 3M{cx+4} -9l-2 3" stroke="#D9BF97" stroke-width="1"/>' for cx in (-20, 0, 20))
    top = f'<path d="M-40 -3q40 -26 80 0z" fill="{WOOD}"/><circle cy="-17" r="3.5" fill="#B98349"/>' if lid else d
    st = '<path d="M-14 -22q-6-8 0-15t0-14M8 -22q-6-8 0-15t0-14" stroke="#fff" stroke-width="4" fill="none" stroke-linecap="round" opacity=".95"/>' if steam and not lid else ""
    return f'<g transform="translate({x} {y}) scale({k})">{st}{top}<rect x="-40" y="-3" width="80" height="18" rx="4" fill="{WOOD}"/><path d="M-40 5h80" stroke="#C9965A" stroke-width="2"/></g>'


def _table(y=140):
    return f'<rect x="60" y="{y}" width="240" height="11" rx="5.5" fill="#B9784A"/><rect x="82" y="{y+11}" width="196" height="40" fill="#A5673C"/>'


def _bubble(x, y, w, h, inner, tail="l"):
    t = f'M{x+18} {y+h-2}l-6 13l17-12z' if tail == "l" else f'M{x+w-18} {y+h-2}l6 13l-17-12z'
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="#fff"/><path d="{t}" fill="#fff"/>{inner}'


def _lines(x, y, w=44):
    return f'<path d="M{x} {y}h{w}M{x} {y+11}h{w*.62}" stroke="#B5D3FB" stroke-width="5" stroke-linecap="round"/>'


def _clock(x, y, r=21):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="#fff" stroke="{NAVY}" stroke-width="4"/><path d="M{x} {y-r*.55}v{r*.55}l{r*.42} {r*.28}" stroke="{BLUE}" stroke-width="4" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'


_GUESTS = _person(118, 78, "#6B4A35", "#F2A65A") + _person(176, 80, "#2F2A28", "#7FB58A")
SCENES = {
    "serve": _person(292, 62, staff=True, arm=(46, 44), flip=True) + _GUESTS + _table() + _steamer(244, 112, .82),
    "greet": f'<rect x="28" y="24" width="84" height="152" rx="6" fill="#fff"/><rect x="36" y="32" width="68" height="144" fill="{SKY}"/><circle cx="94" cy="108" r="4" fill="{NAVY}"/>' + _person(160, 86, "#6B4A35", "#F2A65A") + _person(276, 76, staff=True, mood="talk", arm=(44, 22), flip=True) + _bubble(186, 14, 74, 34, _lines(200, 27), "r"),
    "ask": _person(128, 82, "#6B4A35", "#F2A65A", mood="talk", arm=(38, -14), flip=True) + _person(270, 72, staff=True) + _table(146)
           + _bubble(152, 12, 62, 46, f'<path d="M174 30q1-9 10-9t9 8q0 6-8 9v4" stroke="{BLUE}" stroke-width="5" fill="none" stroke-linecap="round"/><circle cx="185" cy="50" r="3.2" fill="{BLUE}"/>'),
    "wait": _person(122, 82, "#6B4A35", "#F2A65A", mood="sad") + _person(258, 74, staff=True, mood="talk", arm=(40, 34), flip=True) + _table(146) + _clock(186, 42),
    "pay": _person(108, 78, "#2F2A28", "#7FB58A", arm=(52, 48)) + _person(276, 72, staff=True) + f'<rect x="36" y="140" width="288" height="36" fill="#fff"/><rect x="36" y="134" width="288" height="10" rx="5" fill="{NAVY}"/><rect x="200" y="92" width="50" height="36" rx="5" fill="{NAVY}"/><rect x="205" y="97" width="40" height="25" fill="{SKY}"/><rect x="220" y="127" width="10" height="9" fill="{NAVY}"/><rect x="146" y="108" width="36" height="23" rx="4" fill="{BLUE}" transform="rotate(-9 164 119)"/><path d="M148 117l35-5" stroke="#1B4FA8" stroke-width="5"/>',
    "clean": _person(250, 66, staff=True, arm=(58, 66), flip=True) + _table(136) + '<path d="M166 124q26-12 52 0l5 12h-60z" fill="#FFD84D"/><rect x="104" y="100" width="22" height="36" rx="5" fill="#9BD0F5"/><path d="M104 100v-9h20l9 5" stroke="#23395D" stroke-width="6" fill="none"/><g fill="#fff"><circle cx="150" cy="92" r="3"/><circle cx="160" cy="84" r="3"/><circle cx="162" cy="98" r="3"/></g>',
    "seat": _person(76, 78, "#8C8C8C", "#B08BD0") + _person(292, 68, staff=True, arm=(66, 26), flip=True) + f'<rect x="132" y="104" width="64" height="72" rx="12" fill="{BLUE}"/><rect x="126" y="136" width="76" height="26" rx="9" fill="#5B9DF8"/>',
    "drink": "".join(f'<path d="M{x} 62h46l-6 84h-34z" fill="#fff" opacity=".95"/><path d="M{x+3} 84h40l-4.5 58h-31z" fill="{c}"/><path d="M{x+29} 40l-8 80" stroke="{NAVY}" stroke-width="4" stroke-linecap="round"/><rect x="{x+11}" y="92" width="12" height="12" rx="3" fill="#fff" opacity=".6"/>' for x, c in ((84, "#FFD166"), (158, "#FF9AA2"), (232, "#8A5A3C"))),
    "dimsum": _steamer(180, 112, 2.15),
    "bowl": '<path d="M96 84h168q-6 66-58 70h-52q-52-4-58-70z" fill="#fff"/><ellipse cx="180" cy="84" rx="84" ry="17" fill="#C8553D"/><path d="M128 82q14-10 28 0t28 0t28 0t24 0" stroke="#FFE3A8" stroke-width="5" fill="none"/><circle cx="214" cy="80" r="8" fill="#7FB58A"/><path d="M150 54q-7-9 0-17t0-15M190 54q-7-9 0-17t0-15" stroke="#fff" stroke-width="5" fill="none" stroke-linecap="round"/>',
    "label": f'<rect x="64" y="66" width="104" height="96" rx="12" fill="#fff"/><rect x="56" y="54" width="120" height="20" rx="8" fill="{NAVY}"/><rect x="76" y="92" width="80" height="50" rx="4" fill="{SKY}"/>' + _lines(86, 108, 56) + f'<rect x="206" y="36" width="104" height="116" rx="8" fill="#fff"/><path d="M220 62h76M220 88h76M220 114h44" stroke="#B5D3FB" stroke-width="7" stroke-linecap="round"/><path d="M276 132l34-40 10 9-34 40-13 4z" fill="{BLUE}"/>',
}
BY_CONCEPT = {"b-greet": "greet", "b-bow": "greet", "b-five": "greet", "b-seat": "seat", "b-seating": "seat", "b-restroom": "ask", "b-prebus": "clean", "b-bussing": "clean",
              "b-cloth": "clean", "m-drink": "drink", "m-sauce": "bowl", "m-broth": "bowl", "m-spicy": "bowl", "m-beef": "bowl", "m-jizi": "dimsum", "m-xlb": "dimsum", "m-quality": "dimsum",
              "m-shape": "dimsum", "m-sampler": "dimsum", "m-shrimp": "dimsum", "m-set": "ask", "m-recommend": "ask", "s-call": "ask", "s-unknown": "ask", "s-delay": "wait", "s-time": "wait",
              "s-complain": "wait", "s-cushion": "pay", "s-member": "pay", "s-howto": "serve", "s-lid": "serve"}


@lru_cache(maxsize=32)
def scene(kind: str) -> str:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}"><rect width="{W}" height="{H}" fill="#A9CEFF"/><circle cx="304" cy="18" r="66" fill="#BFDBFF"/><circle cx="46" cy="150" r="74" fill="#BFDBFF"/>'
           f'<rect y="158" width="{W}" height="18" fill="#8DBBF5"/>{SCENES[kind]}</svg>')
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


@lru_cache(maxsize=64)
def _photo(image: str) -> str:
    return "data:image/webp;base64," + base64.b64encode((G.IMG_DIR / image).read_bytes()).decode()


def picture(c: G.Concept) -> str:
    """개념을 나타내는 그림 주소. 음식 사진이 있으면 사진, 없으면 상황 그림. 라벨 개념은 해시할 수 없어 개념째로 캐시하지 않는다."""
    if c.image and c.image.startswith("menu/"):
        return _photo(c.image)
    return scene(BY_CONCEPT.get(c.cid, "label" if c.stage == "label" else "serve"))


@lru_cache(maxsize=8)
def figure(kind: str) -> str:
    """직원 첫 화면의 작은 그림 (바탕 없음): work 근무 · edu 교육 · off 쉬는 날 · win 다 풀었을 때."""
    art = {
        "work": _person(74, 52, staff=True, arm=(50, 40)) + _steamer(124, 92, .72),
        "edu": _person(74, 52, staff=True, mood="talk", arm=(46, -6)) + f'<rect x="104" y="80" width="46" height="34" rx="4" fill="#fff"/><path d="M112 90h30M112 100h20" stroke="{BLUE}" stroke-width="4" stroke-linecap="round"/>',
        "off": f'<circle cx="112" cy="40" r="26" fill="#FFE08A"/><circle cx="124" cy="32" r="22" fill="#4E5968"/><path d="M28 116q6-34 44-34h30q26 0 30 34z" fill="{SKY}"/><circle cx="58" cy="76" r="20" fill="{SKIN}"/><path d="M38 72q0-20 20-20t20 18q-12-8-40 2z" fill="#3B2F2F"/><path d="M48 78q4 3 8 0M62 78q4 3 8 0" stroke="#2B2B2B" stroke-width="2" fill="none" stroke-linecap="round"/><path d="M96 66h10l-10 10h10" stroke="#fff" stroke-width="3" fill="none" stroke-linejoin="round"/>',
        "win": f'<circle cx="80" cy="66" r="60" fill="{SKY}"/>' + _person(80, 60, staff=True, arm=(40, -40)) + '<path d="M18 30l5 10 11 1-8 7 2 11-10-6-9 6 2-11-8-7 11-1z" fill="#FFD84D"/><path d="M140 70l4 8 9 1-7 6 2 9-8-5-8 5 2-9-7-6 9-1z" fill="#FFD84D"/><circle cx="40" cy="14" r="4" fill="#FF8A8A"/><circle cx="112" cy="8" r="4" fill="#7FB58A"/>',
    }[kind]
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 128">{art}</svg>'
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
