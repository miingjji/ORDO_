---
version: 1
slug: "fb-agent-views-start-py"
primary_target: "fb_agent/views/start.py"
related_targets: ["fb_agent/style.py"]
---

# 관리자 웹 전체 · 첫 화면(home)

Mode: Operate. 대상: 점주·매장 관리자, 노트북(1366–1536px)에서 영업 전후에 훑어본다.
일: 로그인하자마자 오늘 상황(매출·객수·인건비율, 오늘 발주·입고·근무 신청·이상징후, 이번 주 일정)을 한 화면에서 보고, 필요한 화면으로 바로 가거나 에이전트에 묻는다.
제약: 각 화면 기능·메뉴 구조·세션 키는 유지. 색은 파랑 하나 + 빨강(긴급)·주황(주의).

## Direction contract
THESIS: 토스 비즈니스·배민 사장님광장 수준의 정돈된 업무 화면을 그대로 제대로 만든다(카테고리 표준). 넓은 여백과 장식 카드로 채우는 'AI 대시보드' 배치를 거부한다.
OWN-WORLD: 바탕 #F2F4F6, 면 흰색, 글자 #191F28 / #4E5968 / #8B95A1, 선 #E5E8EB, 포인트 파랑 #3182F6(행동·선택만), 빨강 #E5484D 긴급, 주황 #C76A00 주의. Pretendard, 숫자 tabular. 면 모서리 14px, 버튼 10px, 그림자 없음. 보조 버튼은 회색 채움(#F2F4F6), 테두리 없음. 흰 사이드바, 선택 메뉴는 회색 면 + 굵은 글자.
STORY: 관리자는 첫 줄 숫자로 어제 장사를 알고, 할 일 목록에서 급한 것부터 눌러 처리하고, 오른쪽에서 이번 주와 에이전트를 본다.
FIRST VIEWPORT: 위 한 줄 날짜·매장 제목 + 오른쪽 매장/계정. 지표 4칸(매출·객수/객단가·인건비율·이상징후, 각 전주 대비와 최근 추이). 아래 좌 7: '오늘 할 일' 표(상태·내용·거래처/직원·수량·이동) 화면 높이까지; 우 5: 이번 주 7일 줄(날마다 발주·입고 건수) 위, 에이전트 대화(입력창 포함) 아래. 주 행동은 할 일 줄마다의 이동 버튼.
FORM: 카테고리 표준(canon), 사용자 선택 · 기준 제품 토스 비즈니스, 배민 사장님광장. seed:547e6681ea4339b6
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
