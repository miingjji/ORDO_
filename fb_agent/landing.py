"""로그인 전 첫 화면. 관리자용 render() = ORDO 소개 홈페이지, 직원용 render_staff() = 휴대폰 앱 모양의 로그인 화면.
소개 홈페이지 구성: 위 메뉴바 · 소개 + 로그인 상자 · 세 가지 판단 · 세 모듈 · 데이터 · 바닥글.
문구는 기말 제안서(ORDO, 2026-12-03)에서 가져오고, 숫자는 모두 실제 데이터에서 센다."""
from base64 import b64encode

import streamlit as st

import guide_art
from config import ASSETS


def _logo(name: str) -> str:
    return "data:image/png;base64," + b64encode((ASSETS / name).read_bytes()).decode()


@st.cache_data(ttl=3600)
def facts() -> list[tuple[str, str, str]]:
    """(큰 숫자, 이름, 설명) — 실제 자료가 없으면 그 칸은 뺀다."""
    out = []
    try:
        import sales_data as sd
        out.append((f"{(sd.last_date().year - sd.first_date().year) * 12 + sd.last_date().month - sd.first_date().month + 1}개월",
                    "POS 매출", f"{sd.first_date():%Y.%m} ~ {sd.last_date():%Y.%m} 수원점 실제 판매"))
    except Exception:
        pass
    try:
        from data import ITEMS, SUPPLIERS
        out.append((f"{len(ITEMS):,}개", "발주 품목", f"거래처 {len(SUPPLIERS)}곳의 입고·청구 이력"))
    except Exception:
        pass
    try:
        import labor_data
        if labor_data.available():
            out.append((f"{len(labor_data.months())}개월", "근무 스케줄", "FOH·BK·FK 실제 스케줄표"))
    except Exception:
        pass
    try:
        import training_agent as ta
        if ta.manual_chunks():
            out.append((f"{len(ta.manual_chunks())}쪽", "매장 매뉴얼", "교육 자료와 문항의 근거"))
    except Exception:
        pass
    return out


NAV = f"""
<nav class="lp-nav"><div class="lp-wrap">
  <a class="lp-brand" href="#top"><img src="{{logo}}" alt="ORDO"></a>
  <div class="lp-links"><a href="#decisions">하는 일</a><a href="#modules">모듈</a><a href="#data">데이터</a></div>
  <a class="lp-cta" href="#login">로그인</a>
</div></nav>"""

def _icon(body: str, color: str = "#FFFFFF") -> str:
    """선 아이콘을 img 로 (st.html 은 인라인 svg 를 지운다). 색 칸 위에는 흰색, 흰 카드 위에는 먹색."""
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="22" height="22" fill="none" ' f'stroke="{color}" '
           f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')
    return f'<img src="data:image/svg+xml;base64,{b64encode(svg.encode()).decode()}" width="22" height="22" alt="">'


ICON_WEB = _icon('<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>')
ICON_PHONE = _icon('<rect x="7" y="2.5" width="10" height="19" rx="2.2"/><path d="M11 18.5h2"/>')

HERO = """
<div class="lp-hero-copy" id="top">
  <h1>복잡한 매장 운영을<br>체계적으로 정돈합니다.</h1>
  <p class="lp-lead">관리자가 매일 하는 세 가지 판단 — 얼마나 발주할지, 누구를 언제 넣을지, 신입을 어디까지 가르쳤는지 —
  를 매장 데이터와 매뉴얼을 근거로 돕습니다. 결정과 승인은 사람이 합니다.</p>
  <div class="lp-who">
    <article>
      <header><i>{icon_web}</i><div><b>관리자 웹</b><span>점장 · 매니저 · 트레이너</span></div></header>
      <ul><li>품목별 발주 추천과 구매청구</li><li>근무 신청 검토 · 승인 · 대체 인원</li><li>매출 · 원가 · 인건비와 교육 진도</li></ul>
    </article>
    <article>
      <header><i>{icon_phone}</i><div><b>휴대폰 화면</b><span>아르바이트 · 1년 미만 사원</span></div></header>
      <ul><li>휴무 · 연차 · 단축 신청</li><li>내 신청 처리 상태 확인</li><li>매뉴얼 교육 카드와 문제 풀기</li></ul>
    </article>
  </div>
</div>"""

DECISIONS = """
<section class="lp-sec" id="decisions"><div class="lp-wrap">
  <h2>감으로 하던 결정을 근거와 함께</h2>
  <div class="lp-grid3">
    <article><h3>얼마나 발주할까</h3>
      <p>품목별 발주 이력·입고 기록·월말 실사에서 이어 계산한 재고로 발주 여부와 수량을 추천합니다.</p></article>
    <article><h3>누구를 언제 넣을까</h3>
      <p>시간대별 예상 매출과 휴대폰으로 들어온 신청을 보고 승인 권장 · 대체 후 승인 · 보류 권장을 이유와 함께 준비합니다.</p></article>
    <article><h3>신입을 어디까지 가르쳤나</h3>
      <p>매장 매뉴얼로 만든 교육 자료와 문제로 진도와 약점을 보고, 교육을 마치지 않은 직원은 혼자 배치하지 않습니다.</p></article>
  </div>
</div></section>"""

MODULES = """
<section class="lp-sec alt" id="modules"><div class="lp-wrap">
  <h2>하나의 매출 예측이 발주와 근무를 잇습니다</h2>
  <div class="lp-mods">
    <article><header><b>ORDO Supply</b><span>발주 · 재고 · 관리자 웹</span></header>
      <dl><dt>관찰</dt><dd>품목별 발주 이력, 입고 기록, 월말 실사에서 이어 계산한 추정 재고</dd>
          <dt>결정</dt><dd>품목별 발주 여부와 수량. 근거가 부족한 품목은 값을 만들지 않고 "데이터 없음"으로 둡니다.</dd></dl></article>
    <article><header><b>ORDO Team</b><span>스케줄 · 인건비 · 휴대폰 + 관리자 웹</span></header>
      <dl><dt>관찰</dt><dd>시간대별 예상 매출, 휴대폰으로 들어온 근무 가능 시간과 신청, 교육 단계, 월 인건비 예산</dd>
          <dt>결정</dt><dd>신청마다 승인 권장 · 대체 후 승인 · 보류 권장과 대체 후보. 승인과 반려는 관리자가 직접 합니다.</dd></dl></article>
    <article><header><b>ORDO Guide</b><span>교육 · 평가 · 휴대폰 + 관리자 웹</span></header>
      <dl><dt>관찰</dt><dd>교육생의 직책, 진행 단계(인사·기물 위치 → 메뉴 → 서비스 매뉴얼), 방금 한 답, 누적 약점</dd>
          <dt>결정</dt><dd>맞히면 다음 내용으로, 틀리면 다시 설명하거나 비슷한 문제를 한 번 더. 모든 문항에 매뉴얼 근거를 붙입니다.</dd></dl></article>
  </div>
</div></section>"""

FOOT = """
<footer class="lp-foot"><div class="lp-wrap">
  <img src="{logo}" alt="ORDO">
  <span>Business Agent Design 기말 프로젝트 · 수원점 실제 데이터로 동작합니다</span>
  <a href="#login">로그인</a>
</div></footer>"""


STAFF_ROWS = [
    ('<rect x="3.5" y="5" width="17" height="15" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/>', "내 스케줄", "이번 주 출근 시간과 쉬는 날"),
    ('<path d="M14 4l6 6L9 21H3v-6z"/>', "근무 신청", "휴무 · 연차 · 단축 신청과 처리 상태"),
    ('<path d="M12 6c-2-1.5-5-2-8.5-2v14c3.5 0 6.5.5 8.5 2 2-1.5 5-2 8.5-2V4c-3.5 0-6.5.5-8.5 2zM12 6v14"/>', "교육", "매뉴얼 카드로 배우고 문제 풀기"),
]


def render_staff(login_form, to_admin):
    """아르바이트·사원용: 휴대폰 한 장 폭, 인사 카드 → 이름·접속 번호 → 앱에서 하는 일. 매장 소개·매출 이야기는 넣지 않는다."""
    with st.container(key="staff-start"):
        st.html(f'<div class="ss-hero"><span>ORDO 직원 앱</span><h1>오늘도<br>잘 부탁드려요</h1><img alt="" src="{guide_art.figure("work")}"></div>')
        with st.container(key="login-box"):
            login_form()
        rows = "".join(f'<li><i>{_icon(icon, '#22304A')}</i><div><b>{name}</b><span>{what}</span></div></li>' for icon, name, what in STAFF_ROWS)
        st.html(f'<ul class="ss-list">{rows}</ul>')
        to_admin()


def render(login_box):
    """login_box(): 오른쪽 로그인 상자를 그리는 함수 (auth_ui 가 넘긴다)."""
    st.html(NAV.replace("{logo}", _logo("logo-horizontal.png")))
    with st.container(key="lp-hero"):
        copy, box = st.columns([1.2, 1], gap="large", vertical_alignment="center")
        copy.html(HERO.replace("{icon_web}", ICON_WEB).replace("{icon_phone}", ICON_PHONE))
        with box:
            st.html('<div id="login"></div>')
            with st.container(key="login-box"):
                login_box()
    st.html(DECISIONS + MODULES)
    cells = "".join(f'<div><b>{n}</b><span>{t}</span><em>{d}</em></div>' for n, t, d in facts())
    st.html(f'<section class="lp-sec" id="data"><div class="lp-wrap">'
            f'<h2>가상 값 없이, 매장의 기록으로</h2><div class="lp-facts">{cells}</div></div></section>')
    st.html(FOOT.replace("{logo}", _logo("logo-horizontal.png")))
