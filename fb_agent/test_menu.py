import testenv  # noqa: F401  (FB_MASTER_DIR=testdata/master 고정)
import re
import unittest

import menu
import views
from menu import RAILS, all_leaves, breadcrumb, get_leaf, has_leaf, rail_of, search

# 요구사항 명세의 기능 화면 (이 목록이 곧 계약: 묶음 화면의 탭이나 메뉴 어딘가에 빠짐없이 있어야 한다)
SPEC = {
    "매출요약": ["월별집계", "일자별", "요일별", "시간대별", "실시간매출", "객단가 및 회전율", "누적대비일별매출", "매출비교", "일자별객수"],
    "메뉴매출분석": ["판매현황", "월별집계", "일자별", "시간대별"],
    "결제수단분석": ["신용카드", "간편결제", "현금"],
    "매출취소분석": ["매출취소", "매출변환", "주문/메뉴취소"],
    "매출정산": ["매출영수증", "매출영수증상세", "정산레포트", "정산레포트(PNC)", "연어입고"],
    "발주관리": ["구매청구", "구매청구 상세내역", "발주 리드타임 관리", "자동 발주 추천", "주간 필요량 예측"],
    "입고관리": ["구매발주서 기준", "일반입고", "입고 상세내역", "반품"],
    "기타입출고": ["손망실 상세내역", "이체 상세내역", "이체요청"],
    "수불관리": ["수불현황", "매장별 재고입력", "매장별 재고입력 이력", "안전재고/소진율 예측"],
    "근태 및 스케줄": ["월간 근무 스케줄표", "휴무·연차·단축 신청", "채팅·공지"],
    "인건비 분석": ["일자별 적정 인력 판단", "매출 대비 인건비율(L%)"],
    "교육": ["1:1 교육자료 만들기"],
    "AI 운영 분석": ["매출 및 재고 리포트 요약", "이상징후 알림"],
}
# 2026-12-13 업무별 통합 메뉴 (사용자 결정): 레일과 메뉴에 보이는 화면
SPEC_RAILS = ["홈", "에이전트", "즐겨찾기", "매출·손익", "발주·재고", "인력", "설정"]
SPEC_MENU = {"오늘": ["오늘 현황", "일일 마감 리포트", "운영 달력"],
             "에이전트": ["에이전트 작업공간"],
             "매출 분석": ["매출 현황", "객수·객단가", "메뉴 분석"],
             "결제·정산": ["결제수단·취소", "정산"],
             "손익": ["원가·인건비 (FL 코스트)"],
             "발주": ["발주 업무", "발주 분석"],
             "입고·재고": ["입고·반품", "재고 관리", "기타 입출고"],
             "근무": ["근무 스케줄", "휴무·연차·단축 신청", "채팅·공지"],
             "인건비": ["적정 인력·인건비"],
             "교육": ["교육 자료·진도"]}


def mids():
    return {mid.title: [lf.title for lf in mid.leaves] for r in RAILS for m in r.majors for mid in m.mids}


class Structure(unittest.TestCase):
    def test_rails_match_spec(self):
        self.assertEqual([r.label for r in RAILS], SPEC_RAILS)

    def test_menu_matches_spec(self):
        have = mids()
        for mid, leaves in SPEC_MENU.items():
            self.assertEqual(have[mid], leaves, mid)

    def test_every_spec_feature_still_reachable(self):
        titles = {lf.title for lf in all_leaves()}
        for mid, leaves in SPEC.items():
            self.assertEqual([t for t in leaves if t not in titles], [], f"{mid}에서 사라진 기능 화면")

    def test_every_unit_has_one_home(self):
        shown = {lf.id for lf in menu.menu_leaves()}
        for lf in all_leaves():
            if lf.id not in shown:
                self.assertIn(menu.hub_of(lf.id)[0], shown, lf.id)

    def test_ids_are_unique_url_slugs(self):
        ids = [lf.id for lf in all_leaves()]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(re.fullmatch(r"[a-z0-9-]+", i) for i in ids))

    def test_every_leaf_has_a_renderer(self):
        missing = [lf.id for lf in all_leaves() if lf.view not in views.REGISTRY]
        self.assertEqual(missing, [], "렌더러가 없어 '준비 중'으로 떨어지는 소메뉴")

    def test_leaf_arg_variants_are_valid(self):
        from agent import TOPIC_QUESTIONS
        for lf in all_leaves():
            if lf.view == "ai.chat":
                self.assertIn(lf.arg, TOPIC_QUESTIONS)

    def test_lookup_helpers(self):
        self.assertEqual(breadcrumb("sales-daily"), ["매출·손익", "매출 현황", "일자별"])
        self.assertEqual(menu.hub_of("sales-daily"), ("sales-overview", "일자별"))
        self.assertEqual(menu.hub_of("po-auto"), ("po-flow", "① 발주 추천"))
        self.assertEqual(menu.hub_of("ai-alerts"), ("agent", ""))
        self.assertIsNone(menu.hub_of("hr-swap"))
        self.assertEqual(rail_of("po-auto").id, "purchase")
        self.assertEqual(get_leaf(menu.DEFAULT_LEAF).view, "home.start")
        self.assertFalse(has_leaf("nope"))


class Search(unittest.TestCase):
    def ids(self, q):
        return {lf.id for lf in search(q)}

    def test_title_and_parent_names(self):
        self.assertEqual(self.ids("시간대"), {"sales-hourly", "menu-hourly"})
        self.assertIn("pay-card", self.ids("결제수단"))          # 묶음 화면 이름으로
        self.assertIn("sales-monthly", self.ids("sales"))         # 대메뉴 영문명으로

    def test_all_tokens_must_match(self):
        self.assertEqual(self.ids("메뉴 분석 일자"), {"menu-daily"})

    def test_choseong(self):
        self.assertTrue({"sales-daily", "menu-daily", "sales-customers"} & self.ids("ㅇㅈㅂ"))
        self.assertIn("sales-daily", self.ids("ㅇㅈㅂ"))

    def test_empty_and_no_match(self):
        self.assertEqual(search(""), [])
        self.assertEqual(search("   "), [])
        self.assertEqual(search("zzzz없는메뉴"), [])

    def test_case_and_spaces_ignored(self):
        self.assertIn("recv-by-po", self.ids("구매 발주서"))


if __name__ == "__main__":
    unittest.main()
