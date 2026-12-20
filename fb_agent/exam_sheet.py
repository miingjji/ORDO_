"""인쇄용 시험지 (Streamlit 비의존): 휴대폰 교육과 같은 문항으로 종이 시험지와 답안지를 만든다.

그림에서 자리를 고르던 문항은 그림에 번호를 찍고 번호를 적게, 라벨 문항은 빈 라벨에 쓰게 바꾼다.
답안지는 따로 한 장이고 근거(매뉴얼 쪽·시험지 번호)를 함께 적는다.
"""
from __future__ import annotations

import random
from html import escape

import guide as G
import label_rules
import tap_scene

MOCK = "모의고사 (전체 범위)"
WEAK = "약한 내용 맞춤"
MARK = "①②③④⑤⑥"


def pick(b: G.Bank, scope: str, n: int, seed: int, weak: list[str] = ()) -> list[tuple[G.Concept, G.Question]]:
    """문항 고르기. scope = MOCK · WEAK · 단계 id. 같은 seed 면 같은 시험지. 개념마다 한 문항씩 돌아가며 뽑는다."""
    rnd = random.Random(seed)
    if scope == WEAK:
        cids = [c for c in weak if c in b.concepts]
    elif scope == MOCK:                                 # 단계 크기에 맞춰 고르게
        total = len(b.concepts)
        share = {s.sid: len(s.concepts) * n / total for s in b.stages}
        take = {k: int(v) for k, v in share.items()}
        for k in sorted(share, key=lambda k: take[k] - share[k])[:n - sum(take.values())]:
            take[k] += 1
        out = []
        for s in b.stages:
            out += pick(b, s.sid, take[s.sid], seed)
        return out
    else:
        cids = list(next(s.concepts for s in b.stages if s.sid == scope))
        rnd.shuffle(cids)
    rounds = [[(b.concepts[c], q) for c in cids for q in [rnd.sample(list(b.concepts[c].questions), len(b.concepts[c].questions))[k]]] for k in range(min((len(b.concepts[c].questions) for c in cids), default=0))]
    chosen = [x for r in rounds for x in r][:n]
    order = {c: i for i, c in enumerate(b.concepts)}
    return sorted(chosen, key=lambda x: order[x[0].cid])


def _scene(q: G.Question) -> tuple[str, str]:
    """(번호를 찍은 그림 HTML, 정답 번호)."""
    sc = G.scenes()[q.scene]
    names = [x for x in sc.choices() if x not in q.show]
    num = {x: i + 1 for i, x in enumerate(names)}
    pics = tap_scene._pictures(q.scene, sc.ask_dots, tuple(q.show) if sc.ask_dots else ())
    if sc.columns:
        cells = "".join(f'<div class="c"><b>{num[s.name]}</b>' + (f'<img src="{pics[i]}">' if pics[i] else "") + (f"<span>{escape(s.name)}</span>" if sc.captions else "") + "</div>"
                        for i, s in enumerate(sc.spots) if s.name in num and not s.background)
        return f'<div class="tiles">{cells}</div>', f"{num[q.answer]}번 ({q.answer})"
    ax, ay, aw, ah = sc.area
    tags = ""
    for s in sc.spots:
        if s.background or (s.name not in num and sc.ask_dots):
            continue
        x, y, w, h = s.box
        label = str(num[s.name]) if s.name in num else escape(s.name)
        hide = not sc.ask_dots and not sc.captions and s.name in num
        tags += (f'<i class="{"cover" if hide else ""}" style="left:{(x - ax) / aw * 100:.2f}%;top:{(y - ay) / ah * 100:.2f}%;width:{w / aw * 100:.2f}%;height:{h / ah * 100:.2f}%">'
                 f'<b class="{"t" if s.name not in num else ""}">{label}</b></i>')
    return f'<div class="spotpic" style="max-width:{min(sc.max_width or 520, 520)}px"><img src="{pics[0]}">{tags}</div>', f"{num[q.answer]}번 ({q.answer})"


def _question(i: int, q: G.Question) -> tuple[str, str]:
    """(문항 HTML, 정답 글)."""
    head = f'<div class="q"><div class="qt"><b>{i}.</b> {escape(q.text.replace("눌러 보세요", "골라 번호를 적으세요"))}</div>'
    if q.label:
        rows = "".join(f"<tr><th>{t}</th><td>{'제조 · 소분 · 해동사용 (○표)' if k == 'kind' else ''}</td></tr>" for k, t in label_rules.FIELDS)
        return head + f'<table class="lb"><tr><th>품목명</th><td>{escape(q.label.item.name)}</td></tr>{rows}<tr><th>담당자</th><td></td></tr></table></div>', q.answer
    if q.scene:
        pic, ans = _scene(q)
        return head + pic + '<div class="ans">답: <u></u> 번</div></div>', ans
    opts = q.options()
    short = " two" if max(map(len, opts)) <= 20 else ""
    return (head + f'<ol class="o{short}">' + "".join(f"<li>{MARK[k]} {escape(o)}</li>" for k, o in enumerate(opts)) + "</ol></div>",
            f"{MARK[opts.index(q.answer)]} {q.answer}")


STYLE = """
.ex{background:#fff;color:#191F28;font-size:14.5px;line-height:1.5;word-break:keep-all}.ex *{box-sizing:border-box}
.ex .top{display:flex;justify-content:space-between;font-size:12px;color:#4E5968;border-bottom:2px solid #191F28;padding-bottom:6px}
.ex h1{font-size:24px;margin:12px 0 10px;font-weight:700;line-height:1.3;padding:0;color:#191F28}
.ex .me{display:grid;grid-template-columns:2fr 2fr 1.4fr;border:1px solid #191F28;margin-bottom:8px}.ex .me div{padding:9px 12px;border-left:1px solid #D1D6DB}.ex .me div:first-child{border-left:0}.ex .me span{font-size:12px;color:#6B7684;margin-right:8px}
.ex .how{font-size:13px;color:#4E5968;margin-bottom:14px}
.ex .st{font-size:16px;font-weight:700;border-bottom:1px solid #191F28;padding-bottom:4px;margin:20px 0 4px;break-after:avoid}
.ex .q{padding:11px 0;border-bottom:1px solid #E5E8EB;break-inside:avoid}.ex .qt{font-weight:650;font-size:15.5px;margin-bottom:6px}
.ex ol.o{list-style:none;margin:0;padding:0 0 0 20px}.ex ol.o li{padding:3px 0;margin:0}.ex ol.two{display:grid;grid-template-columns:1fr 1fr;gap:0 16px}
.ex .spotpic{position:relative;margin:4px 0 4px 20px}.ex .spotpic img{display:block;width:100%}
.ex .spotpic i{position:absolute;display:grid;place-items:center;font-style:normal}.ex .spotpic i.cover{background:#fff;border:1px solid #191F28}
.ex .spotpic b{min-width:24px;height:24px;border-radius:12px;background:#191F28;color:#fff;display:grid;place-items:center;font-size:13px;padding:0 6px}.ex .spotpic b.t{background:#fff;color:#191F28;border:1px solid #191F28;font-size:11px;height:20px;white-space:nowrap}
.ex .tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-left:20px}.ex .tiles .c{position:relative;border:1px solid #D1D6DB;text-align:center;font-size:12px;padding-bottom:2px;min-height:34px}.ex .tiles img{width:100%;height:92px;object-fit:cover;display:block}
.ex .tiles b{position:absolute;left:4px;top:4px;width:22px;height:22px;border-radius:50%;background:#191F28;color:#fff;display:grid;place-items:center;font-size:12px}.ex .tiles span{display:block;padding:4px 4px 4px 26px}
.ex .ans{padding:6px 0 0 20px;font-weight:600}.ex .ans u{display:inline-block;width:70px;border-bottom:1px solid #191F28;text-decoration:none}
.ex table.lb{border-collapse:collapse;margin:4px 0 0 20px;width:420px;max-width:100%}.ex .lb th,.ex .lb td{border:1px solid #191F28;padding:8px 10px;height:38px;text-align:left;font-size:13.5px;font-weight:400}.ex .lb th{width:130px;background:#F2F4F6;font-weight:600}
.ex.key{break-before:page}.ex.key table{width:100%;border-collapse:collapse}.ex.key th,.ex.key td{border:1px solid #D1D6DB;padding:6px 9px;text-align:left;vertical-align:top;font-size:13px}.ex.key th{background:#F2F4F6;font-weight:600}.ex.key td:first-child{width:44px;text-align:center}.ex.key td.s{width:38%;color:#4E5968;font-size:12px}
"""


def body(b: G.Bank, items: list, title: str, store: str, name: str = "", with_key: bool = True) -> str:
    names = {s.sid: s.name for s in b.stages}
    out = [f'<div class="ex"><div class="top"><span>딘타이펑 {escape(store)} 신입 교육</span><span>ORDO Guide</span></div><h1>{escape(title)}</h1>'
           f'<div class="me"><div><span>이름</span>{escape(name)}</div><div><span>날짜</span></div><div><span>점수</span>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;/ {len(items)}</div></div>'
           f'<div class="how">모두 {len(items)}문제예요. 맞다고 생각하는 답에 ○표를 하거나 빈칸에 적어 주세요. 합격은 {-(-len(items) * round(b.pass_mock * 100) // 100)}개 이상이에요.</div>']
    keys, stage = [], None
    for i, (c, q) in enumerate(items, 1):
        if c.stage != stage:
            stage = c.stage
            out.append(f'<div class="st">{escape(names[stage])}</div>')
        html, ans = _question(i, q)
        out.append(html)
        keys.append(f'<tr><td>{i}</td><td><b>{escape(ans)}</b></td><td class="s">{escape(c.title)}<br>{escape(c.source)}</td></tr>')
    out.append("</div>")
    if with_key:
        out.append(f'<div class="ex key"><div class="top"><span>관리자용</span><span>직원에게 나눠 주지 마세요</span></div><h1>{escape(title)} 답안지</h1><table><tr><th>번호</th><th>정답</th><th>내용 · 근거</th></tr>{"".join(keys)}</table></div>')
    return "".join(out)


def print_html(inner: str, title: str, bar: bool = True) -> str:
    """혼자 열리는 인쇄용 문서. 브라우저에서 열어 인쇄하거나 PDF 로 저장한다. bar=False 는 앱 안 미리보기용(인쇄 버튼은 화면 머리에 있다)."""
    button = '<div class="bar"><button onclick="print()">인쇄 · PDF 저장</button></div>' if bar else ""
    return ('<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{escape(title)}</title><style>@page{{size:A4;margin:13mm}}body{{margin:0;background:#fff;font-family:Pretendard,'Malgun Gothic','Apple SD Gothic Neo','Noto Sans KR',sans-serif;"
            "-webkit-print-color-adjust:exact;print-color-adjust:exact}.page{max-width:794px;margin:0 auto;padding:30px 34px;box-sizing:border-box}.ex.key{border-top:1px dashed #8B95A1;padding-top:30px;margin-top:44px}"
            ".bar{max-width:794px;margin:0 auto;padding:20px 34px 0;box-sizing:border-box;text-align:right}.bar button{font:inherit;font-size:14px;font-weight:600;padding:9px 16px;border:0;border-radius:6px;background:#3182F6;color:#fff;cursor:pointer}"
            f"{STYLE}@media print{{body{{background:#fff}}.bar{{display:none}}.page{{padding:0;max-width:none;margin:0}}.ex.key{{border:0;padding:0;margin:0}}}}</style></head>"
            f'<body>{button}<div class="page">{inner}</div></body></html>')
