"""좌측 네비게이션 메뉴 정의 (Streamlit 비의존).

구조: 레일(아이콘) → 대메뉴 → 중메뉴 → 소메뉴(Leaf, 화면 하나).
소메뉴의 view 키가 views 패키지의 렌더러와 연결되고, arg 로 같은 렌더러를 변형해서 쓴다.
"""
from dataclasses import dataclass

from config import STORES  # noqa: F401  (매장 목록은 마스터 종류에 따라 config 에서 정함)

FAV_RAIL = "fav"


@dataclass(frozen=True)
class Leaf:
    id: str            # URL 경로로도 쓰이는 영문 슬러그
    title: str
    view: str          # 렌더러 키 (views.REGISTRY)
    arg: str = ""      # 렌더러에 넘기는 변형 값


@dataclass(frozen=True)
class Mid:
    title: str
    leaves: tuple


@dataclass(frozen=True)
class Major:
    title: str
    en: str
    mids: tuple


@dataclass(frozen=True)
class Rail:
    id: str
    icon: str
    label: str
    majors: tuple = ()


def _mid(title, *leaves):
    return Mid(title, tuple(Leaf(*lf) for lf in leaves))


# ---- 화면 단위 (기능 하나 = 화면 하나). 메뉴에는 직접 나오지 않고, 아래 묶음 화면(HUB)의 탭으로 들어간다 ----
# 2026-12-13 개편: POS 관리자 메뉴를 그대로 옮긴 55개 소메뉴를 업무별 묶음 화면으로 합쳤다. 기능·주소(/sales-daily 등)는 그대로다.
_UNITS = {lf[0]: Leaf(*lf) for lf in (
    ("ai-report", "매출 및 재고 리포트 요약", "ai.report"),
    ("ai-alerts", "이상징후 알림", "ai.alerts"),
    ("ai-chat-order", "발주 추천", "ai.chat", "발주 추천"),
    ("ai-chat-leadtime", "리드타임 조회", "ai.chat", "리드타임 조회"),
    ("ai-chat-schedule", "스케줄 조정 문의", "ai.chat", "스케줄 조정 문의"),
    ("sales-monthly", "월별집계", "sales.monthly"),
    ("sales-daily", "일자별", "sales.daily"),
    ("sales-weekday", "요일별", "sales.weekday"),
    ("sales-hourly", "시간대별", "sales.hourly"),
    ("sales-realtime", "실시간매출", "sales.realtime"),
    ("sales-ticket", "객단가 및 회전율", "sales.ticket"),
    ("sales-cumulative", "누적대비일별매출", "sales.cumulative"),
    ("sales-compare", "매출비교", "sales.compare"),
    ("sales-customers", "일자별객수", "sales.customers"),
    ("menu-status", "판매현황", "menu.status"),
    ("menu-monthly", "월별집계", "menu.monthly"),
    ("menu-daily", "일자별", "menu.daily"),
    ("menu-hourly", "시간대별", "menu.hourly"),
    ("pay-card", "신용카드", "pay.method", "신용카드"),
    ("pay-easy", "간편결제", "pay.method", "간편결제"),
    ("pay-cash", "현금", "pay.method", "현금"),
    ("pay-etc", "상품권·기타", "pay.method", "상품권·기타"),
    ("cancel-sales", "매출취소", "cancel.table", "매출취소"),
    ("cancel-convert", "매출변환", "cancel.table", "매출변환"),
    ("cancel-order", "주문/메뉴취소", "cancel.table", "주문취소,메뉴취소"),
    ("settle-receipts", "매출영수증", "settle.receipts"),
    ("settle-detail", "매출영수증상세", "settle.detail"),
    ("settle-report", "정산레포트", "settle.report"),
    ("settle-pnc", "정산레포트(PNC)", "settle.pnc"),
    ("settle-salmon", "연어입고", "settle.salmon"),
    ("po-request", "구매청구", "po.request"),
    ("po-request-detail", "구매청구 상세내역", "po.request_detail"),
    ("po-leadtime", "발주 리드타임 관리", "po.leadtime"),
    ("po-auto", "자동 발주 추천", "po.auto"),
    ("po-engine", "발주 추천 (이력 기반)", "po.engine"),
    ("po-weekly", "주간 필요량 예측", "po.weekly"),
    ("recv-by-po", "구매발주서 기준", "recv.by_po"),
    ("recv-general", "일반입고", "recv.general"),
    ("recv-detail", "입고 상세내역", "recv.detail"),
    ("recv-returns", "반품", "recv.returns"),
    ("io-loss", "손망실 상세내역", "io.loss"),
    ("io-transfer", "이체 상세내역", "io.transfer"),
    ("io-transfer-request", "이체요청", "io.transfer_request"),
    ("stock-flow", "수불현황", "stock.flow"),
    ("stock-input", "매장별 재고입력", "stock.input"),
    ("stock-history", "매장별 재고입력 이력", "stock.history"),
    ("stock-forecast", "안전재고/소진율 예측", "stock.forecast"),
    ("hr-schedule", "월간 근무 스케줄표", "hr.schedule"),
    ("hr-draft", "다음 달 배치안", "hr.draft"),
    ("hr-staffing", "일자별 적정 인력 판단", "hr.staffing"),
    ("hr-labor", "매출 대비 인건비율(L%)", "hr.labor_ratio"),
    ("hr-guide", "신입 교육 진도", "hr.guide"),
    ("hr-training", "1:1 교육자료 만들기", "hr.training"),
    ("hr-exam", "시험지 인쇄", "hr.exam"),
)}


def _hub(leaf_id, title, *tabs):
    """묶음 화면: tabs = (탭 이름, 화면 단위 id) …. 탭 이름은 묶음 안에서 겹치지 않게 짧게."""
    for _label, uid in tabs:
        assert uid in _UNITS, uid
    return (leaf_id, title, "hub", "|".join(f"{label}={uid}" for label, uid in tabs))


def hub_tabs(leaf: Leaf) -> list[tuple[str, Leaf]]:
    """묶음 화면의 (탭 이름, 화면 단위) 목록."""
    return [(label, _UNITS[uid]) for label, uid in (t.split("=") for t in leaf.arg.split("|"))] if leaf.view == "hub" else []


RAILS = (
    Rail("home", ":material/home:", "홈", (
        Major("홈", "Home", (
            _mid("오늘", ("home", "오늘 현황", "home.start"),
                 ("home-closing", "일일 마감 리포트", "home.closing"),
                 ("home-dashboard", "운영 달력", "home.dashboard")),
        )),
    )),
    Rail("agent", ":material/smart_toy:", "에이전트", (
        Major("ORDO 에이전트", "AI Assistant", (
            _mid("에이전트", ("agent", "에이전트 작업공간", "ai.workspace")),
        )),
    )),
    Rail(FAV_RAIL, ":material/star:", "즐겨찾기"),
    Rail("sales", ":material/payments:", "매출·손익", (
        Major("매출·손익", "Sales & P&L", (
            _mid("매출 분석",
                 _hub("sales-overview", "매출 현황", ("일자별", "sales-daily"), ("월별", "sales-monthly"), ("요일별", "sales-weekday"),
                      ("시간대별", "sales-hourly"), ("실시간", "sales-realtime"), ("누적 대비", "sales-cumulative"),
                      ("기간 비교", "sales-compare")),
                 _hub("sales-guests", "객수·객단가", ("일자별 객수", "sales-customers"), ("객단가·회전율", "sales-ticket")),
                 _hub("menu-analysis", "메뉴 분석", ("판매현황", "menu-status"), ("월별", "menu-monthly"), ("일자별", "menu-daily"),
                      ("시간대별", "menu-hourly"))),
            _mid("결제·정산",
                 _hub("pay-cancel", "결제수단·취소", ("신용카드", "pay-card"), ("간편결제", "pay-easy"), ("현금", "pay-cash"),
                      ("상품권·기타", "pay-etc"), ("매출취소", "cancel-sales"), ("매출변환", "cancel-convert"),
                      ("주문·메뉴취소", "cancel-order")),
                 _hub("settlement", "정산", ("정산레포트", "settle-report"), ("정산레포트(PNC)", "settle-pnc"),
                      ("매출영수증", "settle-receipts"), ("영수증 상세", "settle-detail"), ("연어입고", "settle-salmon"))),
            _mid("손익", ("sales-fl", "원가·인건비 (FL 코스트)", "sales.fl")),
        )),
    )),
    Rail("purchase", ":material/inventory_2:", "발주·재고", (
        Major("발주 및 재고", "ORDO Supply", (
            _mid("발주",
                 _hub("po-flow", "발주 업무", ("① 발주 추천", "po-auto"), ("② 구매청구", "po-request"),
                      ("③ 청구 내역", "po-request-detail"), ("④ 입고 처리", "recv-by-po")),
                 _hub("po-analysis", "발주 분석", ("주간 필요량", "po-weekly"), ("이력 기반 추천", "po-engine"), ("리드타임", "po-leadtime"))),
            _mid("입고·재고",
                 _hub("receiving", "입고·반품", ("일반입고", "recv-general"), ("입고 상세", "recv-detail"), ("반품", "recv-returns")),
                 _hub("stock", "재고 관리", ("수불현황", "stock-flow"), ("재고 입력", "stock-input"), ("입력 이력", "stock-history"),
                      ("안전재고·소진 예측", "stock-forecast")),
                 _hub("stock-io", "기타 입출고", ("손망실", "io-loss"), ("이체 내역", "io-transfer"), ("이체요청", "io-transfer-request"))),
        )),
    )),
    Rail("hr", ":material/groups:", "인력", (
        Major("인력 및 스케줄", "ORDO Team · Guide", (
            _mid("근무",
                 _hub("hr-work", "근무 스케줄", ("월간 스케줄표", "hr-schedule"), ("다음 달 배치안", "hr-draft")),
                 ("hr-swap", "휴무·연차·단축 신청", "hr.request"),
                 ("hr-band", "채팅·공지", "hr.band")),
            _mid("인건비", _hub("hr-cost", "적정 인력·인건비", ("일자별 적정 인력", "hr-staffing"), ("인건비율(L%)", "hr-labor"))),
            _mid("교육", _hub("hr-edu", "교육 자료·진도", ("신입 교육 진도", "hr-guide"), ("시험지 인쇄", "hr-exam"), ("1:1 교육자료", "hr-training"))),
        )),
    )),
    Rail("settings", ":material/settings:", "설정", (
        Major("설정/계정", "Settings & Account", (
            _mid("매장", ("set-store", "매장 설정 (휴무·기준일)", "set.store"),
                 ("set-items", "품목 마스터", "set.items"),
                 ("set-suppliers", "거래처", "set.suppliers")),
            _mid("화면", ("set-agent", "에이전트 패널", "set.agent")),
            _mid("계정", ("set-account", "프로필·로그인", "set.account")),
        )),
    )),
)

DEFAULT_LEAF = "home"
# 묶음 화면에 탭으로 들어가지 않은 옛 에이전트 화면은 작업공간으로 보낸다
_TO_AGENT = ("ai-report", "ai-alerts", "ai-chat-order", "ai-chat-leadtime", "ai-chat-schedule")


# ---- 조회용 색인 ----
def _index():
    """메뉴에 보이는 소메뉴 + 탭으로 들어간 화면 단위. 화면 단위의 위치는 (레일, 대메뉴, 묶음 화면의 중메뉴, 단위)이고 HOME 은 묶음 id."""
    out, home = {}, {}
    for rail in RAILS:
        for major in rail.majors:
            for mid in major.mids:
                for leaf in mid.leaves:
                    assert leaf.id not in out, f"중복 id: {leaf.id}"
                    out[leaf.id] = (rail, major, mid, leaf)
                    for label, unit in hub_tabs(leaf):
                        assert unit.id not in home, f"두 묶음에 들어간 화면: {unit.id}"
                        home[unit.id] = (leaf.id, label)
    for uid, unit in _UNITS.items():
        if uid in home:
            hub_id, label = home[uid]
            rail, major, mid, _hub_leaf = out[hub_id]
            out[uid] = (rail, major, Mid(_hub_leaf.title, ()), unit)
        else:
            rail, major, mid, agent = out["agent"]
            out[uid] = (rail, major, mid, unit)
            home[uid] = ("agent", "")
    return out, home


_INDEX, _HOME = _index()


def menu_leaves() -> list[Leaf]:
    """좌측 메뉴에 보이는 소메뉴."""
    return [lf for r in RAILS for m in r.majors for mid in m.mids for lf in mid.leaves]


def all_leaves() -> list[Leaf]:
    """주소가 있는 모든 화면 (메뉴 소메뉴 + 탭 화면 단위)."""
    return [v[3] for v in _INDEX.values()]


def get_leaf(leaf_id: str) -> Leaf:
    return _INDEX[leaf_id][3]


def has_leaf(leaf_id: str) -> bool:
    return leaf_id in _INDEX


def hub_of(leaf_id: str) -> tuple[str, str] | None:
    """탭 화면 단위면 (묶음 화면 id, 탭 이름). 메뉴에 바로 있는 화면이면 None."""
    return _HOME.get(leaf_id)


def rail_of(leaf_id: str) -> Rail:
    return _INDEX[leaf_id][0]


def rail_by_id(rail_id: str) -> Rail:
    return next(r for r in RAILS if r.id == rail_id)


def breadcrumb(leaf_id: str) -> list[str]:
    _, major, mid, leaf = _INDEX[leaf_id]
    return [major.title, mid.title, leaf.title]


NOTES = {   # 화면 제목 아래 한 줄: 여기서 무엇을 하는지
    "home-closing": "하루 매출과 객수를 확인하고 보고 문구를 만들어요", "home-dashboard": "발주·입고·휴무 일정을 달력으로 봐요",
    "agent": "ORDO가 살펴보고 준비한 일을 확인하고 승인해요",
    "hr-band": "직원과 1:1로 이야기하고 공지를 올려요", "hr-swap": "직원이 보낸 휴무·연차·근무 변경을 처리해요",
    "sales-overview": "일·월·요일·시간대로 매출 흐름을 봐요", "sales-guests": "손님 수와 한 명당 쓴 금액을 나눠 봐요",
    "menu-analysis": "무엇이 언제 얼마나 팔렸는지 봐요", "pay-cancel": "결제수단별 매출과 취소 내역을 봐요",
    "settlement": "영수증과 정산 자료를 확인해요", "sales-fl": "식재료비와 인건비가 매출에서 차지하는 비율을 봐요",
    "po-flow": "추천부터 청구, 입고 처리까지 차례로 진행해요", "po-analysis": "추천 수량의 근거와 앞으로의 필요량을 봐요",
    "receiving": "들어온 물건을 확인하고 반품을 남겨요", "stock": "지금 재고와 언제 떨어질지를 봐요", "stock-io": "손실과 매장 간 이동을 기록해요",
    "hr-work": "이번 달 근무표와 다음 달 배치안을 봐요", "hr-cost": "날짜별로 알맞은 인원과 인건비율을 봐요",
    "hr-edu": "신입 교육 진도를 보고 자료와 시험지를 만들어요",
    "set-store": "휴무일과 기준일을 정해요", "set-items": "발주 품목의 규격과 단위를 관리해요", "set-suppliers": "거래처별 발주 요일과 입고까지 걸리는 날을 봐요",
    "set-agent": "에이전트 창을 어떻게 띄울지 정해요", "set-account": "로그인 정보를 확인해요",
}


def note_of(leaf_id: str) -> str:
    return NOTES.get(leaf_id, "")


def icon_of(leaf_id: str) -> str:
    return _INDEX[leaf_id][0].icon


# ---- 검색 ----
_CHO = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"


def _norm(s: str) -> str:
    return "".join(s.lower().split())


def _choseong(s: str) -> str:
    return "".join(_CHO[(ord(c) - 0xAC00) // 588] if "가" <= c <= "힣" else c for c in _norm(s))


def search(query: str, limit: int = 30) -> list[Leaf]:
    """공백으로 나눈 모든 검색어가 (대·중·소 메뉴명, 영문명) 중에 들어 있는 소메뉴.
    검색어가 초성(ㅁㅊ 등)뿐이면 초성으로도 비교."""
    tokens = query.split()
    if not tokens:
        return []
    out = []
    for rail, major, mid, leaf in _INDEX.values():
        hay = _norm(" ".join([major.title, major.en, mid.title, leaf.title]))
        hay_cho = _choseong(" ".join([major.title, mid.title, leaf.title]))
        ok = all(_norm(t) in hay or (all(c in _CHO for c in _norm(t)) and _norm(t) in hay_cho) for t in tokens)
        if ok:
            out.append(leaf)
    return out[:limit]
