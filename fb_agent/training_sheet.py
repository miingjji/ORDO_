"""1:1 교육자료를 한 장짜리 교육지(HTML)로 그린다 (Streamlit 비의존). 화면과 인쇄용 파일이 같은 모양을 쓴다.

글은 training_agent 가 만든 자료 그대로이고, 여기서는 배치만 한다. 그림은 매장 교육 그림(data/guide/img) 가운데
자료가 실제로 근거로 쓴 매뉴얼 쪽에 이어진 것만 넣는다 — 관계없는 그림이나 새로 만든 그림은 넣지 않는다.
"""
from __future__ import annotations

import base64
import io
import re
from functools import lru_cache
from html import escape
from pathlib import Path

import training_agent as ta

IMG_DIR = Path(__file__).resolve().parent / "data" / "guide" / "img"
MAX_PICTURES = 2

# 매뉴얼 제목에 들어 있는 말 → (그림 파일, 설명, 잘라 쓸 위·아래 비율). A4 그림에서 머리글·바닥글과 아래 표를 뺀다
PICTURES = (
    ("5 Steps", "09_서비스_5Steps.png", "서비스 5 Steps 10단계", (0.16, 0.89)),
    ("2. 좌석 안내", "05_매장_약도.png", "홀 테이블·스테이션 배치", (0.13, 0.94)),
    ("1. 스탠바이 (1)", "02_짜사이_생강채_위치.png", "짜사이·생강채 놓는 위치 (손님 자리에서 본 그림)", (0.155, 0.635)),
    ("집기 제공 (2)", "10_메뉴별_소스_집기.png", "메뉴별로 함께 내는 소스·집기", (0.155, 0.735)),
    ("2. FK 메뉴 제공", "08_딤섬_퀄리티_OX.png", "딤섬 제공 퀄리티 확인", (0.155, 0.91)),
    ("샤오롱바오의 구분", "07_샤오롱바오_샘플러.png", "샤오롱바오 샘플러 구성", (0.13, 0.60)),
    ("1) 버싱", "13_버싱카_배치.png", "버싱카 칸별로 담는 것", (0.16, 0.572)),
    ("3) 테이블 세팅", "01_테이블_기본세팅.png", "테이블 기본 세팅 (4인, 위쪽이 창가)", (0.145, 0.685)),
    ("3M 행주", "12_행주_색_구분.png", "3M 행주 색 구분", (0.16, 0.65)),
)
STEPS = ("안내", "주문", "메뉴 제공", "중간 서비스", "결제")

_QTY = re.compile(r"(\d+(?:[.,]\d+)?(?:\s*~\s*\d+(?:\.\d+)?)?\s*(?:kg|g|ml|oz|cm|℃|도|%|초|분|시간|회|개|장|잔|알|판|번|배|인|명|단계)(?![a-z]))")


def picture_for(chunk) -> tuple[str, str, tuple[float, float]] | None:
    """매뉴얼 쪽에 이어진 그림 (파일, 설명, 자를 범위)."""
    return next(((f, cap, cut) for k, f, cap, cut in PICTURES if k in chunk.title and (IMG_DIR / f).exists()), None)


@lru_cache(maxsize=16)
def picture_bytes(file: str, cut: tuple[float, float], width: int = 1100) -> bytes:
    from PIL import Image
    im = Image.open(IMG_DIR / file).convert("RGB")
    w, h = im.size
    im = im.crop((int(w * 0.055), int(h * cut[0]), int(w * 0.945), int(h * cut[1])))
    im.thumbnail((width, width * 2))
    out = io.BytesIO()
    im.save(out, "JPEG", quality=85)
    return out.getvalue()


def _used(m: dict, p: ta.Plan) -> list:
    """자료가 근거로 적은 매뉴얼 조각 (많이 쓴 순)."""
    src = [str(it.get("source", "")).strip() for k in ("key_points", "practice", "quiz") for it in m.get(k, [])]
    return sorted((c for c in p.chunks if c.id in src), key=lambda c: -src.count(c.id))


def pictures(m: dict, p: ta.Plan) -> list[tuple]:
    out = []
    for c in _used(m, p):
        pic = picture_for(c)
        if pic and (*pic, _ref(c)) not in out:
            out.append((*pic, _ref(c)))
    return out[:MAX_PICTURES]


def _ref(c) -> str:
    """출처 표시: 쪽번호가 있으면 쪽번호, 없으면 매뉴얼 항목 이름."""
    return c.page if c.page[0].isdigit() else ta.topic_label(c.title)


def _t(s) -> str:
    """글자를 안전하게 바꾸고, 놓치기 쉬운 수량·시간을 굵게 표시한다."""
    return _QTY.sub(r"<b class='q'>\1</b>", escape(ta.strip_ids(str(s))))


STYLE = """
.sheet{background:#fff;color:#191F28;font-size:15px;line-height:1.55;word-break:keep-all;overflow-wrap:anywhere}
.sheet *{box-sizing:border-box}
.sheet .top{display:flex;justify-content:space-between;font-size:12px;color:#6B7684;border-bottom:2px solid #191F28;padding-bottom:6px}
.sheet .ttl{font-size:24px;font-weight:700;line-height:1.3;margin:12px 0}
.sheet .meta{display:grid;grid-template-columns:repeat(4,1fr);border:1px solid #D1D6DB;margin-bottom:8px}
.sheet .src{font-size:13px;color:#4E5968;margin-bottom:14px}
.sheet .meta div{padding:7px 10px;border-left:1px solid #D1D6DB;font-weight:600}
.sheet .meta div:first-child{border-left:0}
.sheet .meta span{display:block;font-size:12px;font-weight:400;color:#6B7684}
.sheet .steps{display:flex;gap:4px;margin-bottom:16px}
.sheet .steps div{flex:1;text-align:center;font-size:13px;padding:6px 4px;background:#F2F4F6;color:#6B7684}
.sheet .steps div.on{background:#191F28;color:#fff;font-weight:700}
.sheet .sec{font-size:17px;font-weight:700;margin:22px 0 8px;padding-bottom:5px;border-bottom:1px solid #191F28}
.sheet ol,.sheet ul{list-style:none;margin:0;padding:0}
.sheet .num{display:flex;gap:10px;padding:8px 0;border-bottom:1px solid #E5E8EB;break-inside:avoid}
.sheet .num>i{flex:0 0 24px;height:24px;border:1px solid #A31F1F;border-radius:50%;color:#A31F1F;font-style:normal;font-weight:700;font-size:13px;display:flex;align-items:center;justify-content:center}
.sheet .num>div{flex:1}
.sheet .pg{color:#6B7684;font-size:12px;white-space:nowrap;margin-left:6px}
.sheet b.q{color:#A31F1F;font-weight:700}
.sheet .pics{display:flex;flex-wrap:wrap;gap:16px}
.sheet figure{display:flex;flex-direction:column;flex:1 1 280px;max-width:560px;margin:0 auto;border:1px solid #D1D6DB;break-inside:avoid}
.sheet figure img{display:block;width:100%;margin:auto 0;max-height:520px;object-fit:contain;padding:8px}
.sheet figcaption{border-top:1px solid #D1D6DB;background:#F9FAFB;padding:6px 10px;font-size:13px;font-weight:600}
.sheet table{width:100%;border-collapse:collapse;margin:0}
.sheet th{background:#F2F4F6;font-size:13px;font-weight:600;text-align:left;padding:7px 10px;border:1px solid #D1D6DB}
.sheet td{padding:9px 10px;border:1px solid #D1D6DB;vertical-align:top}
.sheet tr{break-inside:avoid}
.sheet td.sit{width:32%;font-weight:600}
.sheet td.chk{width:48px;text-align:center;font-size:20px;line-height:1.1}
.sheet td.say{font-size:16px}
.sheet .blank{height:26px;border-bottom:1px solid #B0B8C1}
.sheet details{margin-top:4px;font-size:14px}
.sheet summary{cursor:pointer;color:#4E5968}
.sheet .box{border:1px solid #D1D6DB;padding:10px 12px;white-space:pre-line;break-inside:avoid}
.sheet .sign{display:grid;grid-template-columns:repeat(3,1fr);border:1px solid #191F28;margin-top:24px;break-inside:avoid}
.sheet .sign div{height:58px;padding:6px 10px;border-left:1px solid #D1D6DB;font-size:12px;color:#6B7684}
.sheet .sign div:first-child{border-left:0}
@media(max-width:640px){.sheet .meta{grid-template-columns:1fr 1fr}.sheet .meta div:nth-child(3){border-left:0}.sheet .meta div:nth-child(n+3){border-top:1px solid #D1D6DB}.sheet .steps div{font-size:11px}}
"""
_PRACTICE = {"멘트 연습": ("상황", "따라 말할 멘트", "됨"), "체크리스트": ("단계", "확인할 행동", "확인"), "퀴즈": ("유형", "짧은 문답", "됨")}


def body(m: dict, p: ta.Plan, printable: bool = False) -> str:
    """교육지 본문. printable 이면 정답을 접지 않고 맨 아래 교육자용 칸에 모은다."""
    used = _used(m, p)
    ref = {c.id: _ref(c) for c in used}

    def pg(it):     # 근거가 한 쪽뿐이면 맨 위에 한 번만 적고 줄마다 되풀이하지 않는다
        return f'<span class="pg">{escape(ref.get(str(it.get("source", "")).strip(), ""))}</span>' if len(used) > 1 else ""

    when = f"{p.next_shift:%Y-%m-%d} 근무 전" if p.next_shift else "&nbsp;"
    H = ['<div class="sheet"><div class="top"><span>수원점 홀 1:1 교육자료</span><span>외부 반출 금지</span></div>',
         f'<div class="ttl">{escape(ta.strip_ids(m["title"]))}</div>',
         f'<div class="meta"><div><span>대상</span>{escape(p.name or "") or "&nbsp;"}</div><div><span>역할</span>{escape(p.role or "공통")}</div>'
         f'<div><span>교육일</span>{when}</div><div><span>형식</span>{escape(p.fmt)}</div></div>',
         '<div class="src">근거: 매뉴얼 ' + escape(", ".join(ta.topic_label(c.title) + (f" ({c.page})" if c.page[0].isdigit() else "") for c in used)) + "</div>"]
    areas = {ta.topic_area(c.title) for c in used[:1]}
    if areas & set(STEPS):      # 서비스 흐름 가운데 어디인지
        H.append('<div class="steps">' + "".join(f'<div class="{"on" if s in areas else ""}">{i}. {s}</div>' for i, s in enumerate(STEPS, 1)) + "</div>")
    if m.get("goals"):
        H.append('<div class="sec">오늘의 목표</div><ul>' + "".join(f'<li class="num"><i>{i}</i><div>{_t(g)}</div></li>' for i, g in enumerate(m["goals"], 1)) + "</ul>")
    pics = pictures(m, p)
    if pics:
        H.append('<div class="sec">그림으로 보기</div><div class="pics">' + "".join(
            f'<figure><img alt="{escape(cap)}" src="data:image/jpeg;base64,{base64.b64encode(picture_bytes(f, cut)).decode()}">'
            f'<figcaption>{escape(cap)}{f'<span class="pg">{escape(src)}</span>' if len(used) > 1 else ""}</figcaption></figure>' for f, cap, cut, src in pics) + "</div>")
    if m.get("key_points"):
        H.append('<div class="sec">매뉴얼 핵심</div><ol>' + "".join(
            f'<li class="num"><i>{i}</i><div>{_t(k["text"])}{pg(k)}</div></li>' for i, k in enumerate(m["key_points"], 1)) + "</ol>")
    if m.get("practice"):
        a, b, c = _PRACTICE.get(p.fmt, ("상황", "내용", "확인"))
        say = ' class="say"' if p.fmt == "멘트 연습" else ""
        H.append(f'<div class="sec">{escape(p.fmt)}</div><table><thead><tr><th>{a}</th><th>{b}</th><th>{c}</th></tr></thead><tbody>' + "".join(
            f'<tr><td class="sit">{_t(k["situation"])}</td><td{say}>{_t(k["text"])}{pg(k)}</td><td class="chk">☐</td></tr>' for k in m["practice"]) + "</tbody></table>")
    if p.note:
        H.append(f'<div class="sec">관리자 추가 내용</div><div class="box">{escape(p.note)}</div>')
    if m.get("quiz"):
        ans = (lambda q: '<div class="blank"></div>') if printable else (lambda q: f'<details><summary>정답 보기</summary>{_t(q["answer"])}</details>')
        H.append('<div class="sec">확인 퀴즈</div><ol>' + "".join(
            f'<li class="num"><i>{i}</i><div>{_t(q["question"])}{pg(q)}{ans(q)}</div></li>' for i, q in enumerate(m["quiz"], 1)) + "</ol>")
    H.append('<div class="sign"><div>교육자 서명</div><div>교육 대상 서명</div><div>날짜</div></div>')
    tip = f'교육 방법: {_t(m["coach_tip"])}' if m.get("coach_tip") else ""
    if printable:
        tip += "".join(f"\n정답 {i}. {_t(q['answer'])}" for i, q in enumerate(m.get("quiz", []), 1))
    if tip:
        H.append(f'<div class="sec coach">교육자용</div><div class="box">{tip.strip()}</div>')
    return "".join(H) + "</div>"


def screen_html(m: dict, p: ta.Plan) -> str:
    return f"<div><style>{STYLE}</style>{body(m, p)}</div>"


def print_html(m: dict, p: ta.Plan) -> str:
    """혼자 열리는 인쇄용 파일 (그림 포함). 브라우저에서 열어 인쇄하거나 PDF 로 저장한다."""
    return ('<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{escape(ta.strip_ids(m["title"]))}</title><style>@page{{size:A4;margin:14mm}}'
            "body{margin:0;background:#EDEFF2;font-family:Pretendard,'Malgun Gothic','Apple SD Gothic Neo','Noto Sans KR',sans-serif;"
            "-webkit-print-color-adjust:exact;print-color-adjust:exact}"
            ".page{max-width:794px;margin:16px auto;padding:32px;background:#fff}.bar{max-width:794px;margin:16px auto 0;text-align:right}"
            ".bar button{font:inherit;padding:9px 18px;border:0;border-radius:8px;background:#3182F6;color:#fff;cursor:pointer}"
            f'{STYLE}'
            "@media print{body{background:#fff}.sheet{font-size:13.5px;line-height:1.45}.sheet .num{padding:5px 0}.sheet td{padding:6px 10px}"
            ".sheet .sec{margin:15px 0 6px;break-after:avoid}.sheet figure{max-width:440px}.sheet figure img{max-height:300px}.sheet .coach{break-before:page}"
            ".bar{display:none}.page{margin:0;padding:0;max-width:none}}"
            '</style></head><body><div class="bar"><button onclick="print()">인쇄 · PDF 저장</button></div>'
            f'<div class="page">{body(m, p, printable=True)}</div></body></html>')
