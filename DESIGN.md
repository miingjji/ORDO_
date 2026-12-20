---
name: F&B Pilot 업무 화면
description: 옅은 회색 바탕 위 흰 면, 진한 먹색 글자, 행동·선택에만 쓰는 파랑 하나. 토스 비즈니스·배민 사장님광장 수준의 정돈된 매장 관리 화면.
colors:
  blue: "#3182F6"
  blue-deep: "#1B64DA"
  blue-tint: "#E8F3FF"
  ground: "#F2F4F6"
  surface: "#FFFFFF"
  ink-heading: "#191F28"
  ink: "#333D4B"
  ink-subtle: "#4E5968"
  ink-muted: "#6B7684"
  ink-faint: "#8B95A1"
  slate: "#B0B8C1"
  line: "#E5E8EB"
  line-strong: "#D1D6DB"
  table-header: "#F9FAFB"
  danger: "#D63A3F"
  danger-tint: "#FDECEC"
  warn: "#C76A00"
  warn-tint: "#FFF3E0"
typography:
  display:
    fontFamily: "Pretendard, 'Apple SD Gothic Neo', 'Noto Sans KR', sans-serif"
    fontSize: "1.75rem"
    fontWeight: 700
    lineHeight: 1.25
    letterSpacing: "-0.02em"
  headline:
    fontFamily: "Pretendard, 'Apple SD Gothic Neo', 'Noto Sans KR', sans-serif"
    fontSize: "1.3rem"
    fontWeight: 700
    letterSpacing: "-0.015em"
  title:
    fontFamily: "Pretendard, 'Apple SD Gothic Neo', 'Noto Sans KR', sans-serif"
    fontSize: "1.1rem"
    fontWeight: 650
    letterSpacing: "-0.015em"
  panel-title:
    fontFamily: "Pretendard, 'Apple SD Gothic Neo', 'Noto Sans KR', sans-serif"
    fontSize: "1.1rem"
    fontWeight: 700
    letterSpacing: "-0.015em"
  metric:
    fontFamily: "Pretendard, 'Apple SD Gothic Neo', 'Noto Sans KR', sans-serif"
    fontSize: "clamp(1.45rem, 1.75vw, 1.75rem)"
    fontWeight: 700
    letterSpacing: "-0.02em"
    fontFeature: "tnum"
  week-date:
    fontFamily: "Pretendard, 'Apple SD Gothic Neo', 'Noto Sans KR', sans-serif"
    fontSize: "1.15rem"
    fontWeight: 700
    fontFeature: "tnum"
  body:
    fontFamily: "Pretendard, 'Apple SD Gothic Neo', 'Noto Sans KR', sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    fontFeature: "tnum"
  label:
    fontFamily: "Pretendard, 'Apple SD Gothic Neo', 'Noto Sans KR', sans-serif"
    fontSize: "0.87rem"
    fontWeight: 600
  meta:
    fontFamily: "Pretendard, 'Apple SD Gothic Neo', 'Noto Sans KR', sans-serif"
    fontSize: "0.85rem"
    fontWeight: 400
  tag:
    fontFamily: "Pretendard, 'Apple SD Gothic Neo', 'Noto Sans KR', sans-serif"
    fontSize: "0.78rem"
    fontWeight: 700
  micro:
    fontFamily: "Pretendard, 'Apple SD Gothic Neo', 'Noto Sans KR', sans-serif"
    fontSize: "0.76rem"
    fontWeight: 400
    lineHeight: 1.6
    fontFeature: "tnum"
  icon:
    fontFamily: "'Material Symbols Rounded', 'Material Symbols Outlined'"
    fontSize: "1.3rem"
    fontWeight: 300
    lineHeight: 1
    fontVariation: "'FILL' 0, 'wght' 300"
rounded:
  tag: "6px"
  control: "10px"
  box: "12px"
  panel: "14px"
spacing:
  hair: "5px"
  xs: "0.2rem"
  sm: "0.45rem"
  md: "0.75rem"
  lg: "0.9rem"
  panel-x: "1.15rem"
  page-x: "1.75rem"
  page-top: "2.4rem"
components:
  button-primary:
    backgroundColor: "{colors.blue}"
    textColor: "{colors.surface}"
    rounded: "{rounded.control}"
    typography: "{typography.label}"
  button-primary-hover:
    backgroundColor: "{colors.blue-deep}"
    textColor: "{colors.surface}"
  button-secondary:
    backgroundColor: "{colors.ground}"
    textColor: "{colors.ink-subtle}"
    rounded: "{rounded.control}"
    typography: "{typography.label}"
  button-secondary-hover:
    backgroundColor: "{colors.line}"
    textColor: "{colors.ink-heading}"
  button-tertiary:
    textColor: "{colors.blue-deep}"
    typography: "{typography.label}"
  panel:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.panel}"
    padding: "1rem 1.15rem 1.05rem"
  kpi-tile:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink-heading}"
    rounded: "{rounded.panel}"
    padding: "0.95rem 1.15rem 0.9rem"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink-heading}"
    rounded: "{rounded.control}"
  expander:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.box}"
  data-table:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.box}"
  tab:
    textColor: "{colors.ink-muted}"
    typography: "{typography.label}"
    padding: "0.5rem 0.9rem"
  tab-selected:
    textColor: "{colors.ink-heading}"
  task-tag:
    backgroundColor: "{colors.ground}"
    textColor: "{colors.ink-subtle}"
    rounded: "{rounded.tag}"
    typography: "{typography.tag}"
    padding: "0.18rem 0.5rem"
  task-tag-hot:
    backgroundColor: "{colors.danger-tint}"
    textColor: "{colors.danger}"
  task-tag-warn:
    backgroundColor: "{colors.warn-tint}"
    textColor: "{colors.warn}"
  task-tag-ask:
    backgroundColor: "{colors.blue-tint}"
    textColor: "{colors.blue-deep}"
  week-day:
    backgroundColor: "{colors.ground}"
    textColor: "{colors.ink-subtle}"
    rounded: "{rounded.control}"
    padding: "0.45rem 0.5rem 0.5rem"
  week-day-today:
    backgroundColor: "{colors.blue-tint}"
  sidebar:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink-subtle}"
    width: "276px"
  sidebar-menu-selected:
    backgroundColor: "{colors.blue-tint}"
    textColor: "{colors.blue-deep}"
    rounded: "{rounded.control}"
  sidebar-rail-selected:
    backgroundColor: "{colors.blue-tint}"
    textColor: "{colors.blue-deep}"
  login-brand:
    backgroundColor: "{colors.ink-heading}"
    textColor: "{colors.surface}"
---

# Design System: F&B Pilot 업무 화면

## Overview

**Creative North Star: "정돈된 사장님 화면 (The Tidy Back Office)"**

**2026-12-20 갱신 (아래 내용과 다르면 이 문단이 우선).** ORDO 로고의 먹색 인장에서 따온 '매장 장부' 모양을 입혔다. 먹색 #22304A 는 뼈대(면 제목 아래 1.5px 줄, 직원 앱 첫 카드), 고른 메뉴·탭과 에이전트 안내 띠는 같은 연한 회색 #E9EEF5 바탕(안내 띠는 #A9B9CF 테두리)에 먹색 글자, #DCE4EF 는 모든 표의 머리, 파랑 #3182F6 은 누르는 것에만 쓴다. 모서리는 면 5px · 버튼 6px · 직원 앱 카드 10px. 근무 코드 안내는 타일·알약 대신 오전 9시~오후 9시 시간표 막대로, 준비물은 두 칸 목록으로 보여 준다. 화면 머리는 창 폭을 다 쓰는 흰 띠(업무 이름·제목·한 줄 설명, 오른쪽에 매장·에이전트·계정)이고, 묶음 화면의 탭은 그 띠 아래쪽에 먹색 밑줄로 붙는다.

토스 비즈니스·배민 사장님광장 같은 카테고리 표준 업무 화면을 제대로 만든 것이다(2026-12-12 사용자 결정, 이전 '네이비 장부' 체계는 폐기). 옅은 회색 바탕(ground) 위에 흰 면(surface)을 올려 구역을 나누고, 글자는 먹색 계열 다섯 단계로 위계를 만든다. 색은 파랑 하나뿐이고, 그 파랑은 사람이 누르거나 고른 것에만 쓴다. 빨강·주황은 문제가 있는 곳에만 나타나며, 정상 상태는 무채색으로 조용히 둔다.

밀도는 높다. 노트북(1366–1536px) 한 화면에 지표·할 일·이번 주·대화를 빈 여백 없이 담고, 본문은 창 폭을 다 쓴다. 그림자·그라데이션·반짝이·로봇 아이콘처럼 'AI 티' 나는 장식은 쓰지 않는다. 깊이는 회색과 흰색의 톤 차이로만 생긴다. 한글은 앱에 담은 Pretendard Variable 한 가족, 숫자는 자리 폭을 맞춘(tabular) 형태다.

**Key Characteristics:**
- 회색 바탕 + 흰 면, 테두리 없이 톤 차이로 나눈 구역(모서리 14px).
- 파랑 하나 = 행동·선택. 빨강·주황 = 문제. 정상 = 무채색.
- 보조 버튼은 테두리 없는 회색 채움, 주 버튼은 파랑 채움(모서리 10px).
- 그림자·그라데이션 없음. 선은 필요한 곳에만 1px 옅은 회색.
- 아이콘은 Material Symbols Rounded 한 가지, 회색 가는 선(채움 0, 굵기 300).
- 숫자는 tabular-nums, 한글은 단어 단위 줄바꿈(keep-all).

## Colors

중립 회색 열 단계와 파랑 한 계열, 문제 표시용 빨강·주황 둘로만 이뤄진 절제된 팔레트.

### Primary
- **포인트 파랑** (blue): 주 버튼 채움, 선택된 세그먼트·오늘 날짜 칸의 테두리, 입력 칸 포커스 선, 키보드 포커스 고리. 행동과 선택에만 쓴다. 로고 타일의 바탕색이기도 하다.
- **진한 파랑** (blue-deep): 주 버튼 hover, 링크, 글자 버튼(tertiary), 연한 파랑 면 위의 글자('신청' 태그, 선택된 레일 아이콘).
- **연한 파랑** (blue-tint): 오늘 날짜 칸, 승인 대기('신청') 태그, 선택된 레일 버튼, 글자 선택 영역의 면.

### Secondary
- **위험 빨강** (danger): '긴급' 태그 글자, 이번 주 칸의 긴급 발주 수, 나빠진 지표 증감. 면은 위험 연한 면(danger-tint)과 짝을 이룬다.
- **주의 주황** (warn): '지금 발주', 수준이 높지 않은 이상징후 같이 확인이 필요한 상태. 면은 주의 연한 면(warn-tint).

### Neutral
- **바탕 회색** (ground): 앱 바탕, 보조 버튼 채움, 이번 주 날짜 칸, 기본 태그 면, 선택된 사이드바 메뉴, 로그인 입력 칸.
- **흰 면** (surface): 패널·지표 칸·필터 바·폼·표·펼침 상자·입력 칸·사이드바.
- **제목 먹색** (ink-heading): 제목, 지표 숫자, 할 일 제목, 선택된 탭 글자와 밑줄, 로그인 왼쪽 면.
- **본문 먹색** (ink): 사이드바 메뉴 묶음 제목, 로그인 입력 라벨.
- **보조 진회색** (ink-subtle): 지표 라벨, 보조 버튼 글자, 사이드바 메뉴 글자, 표 머리 글자, 날짜 칸 글자.
- **보조 회색** (ink-muted): 캡션, 할 일 설명 줄, 선택 안 된 탭.
- **흐린 회색** (ink-faint): 지표 아이콘, 사이드바 캡션, '휴무' 표시.
- **슬레이트** (slate): 먹색 로그인 면 위의 설명 글자, 차트 범주 두 번째 색.
- **선** (line): 탭 아래 선, 할 일 줄 사이 선, 펼침 상자 테두리, 휴무일 칸 테두리, 보조 버튼 hover 면.
- **진한 선** (line-strong): 입력 칸 테두리, 대화 입력창 테두리, 스크롤바.
- **표 머리** (table-header): 표 머리 바탕.

차트는 config.toml의 chartCategoricalColors(파랑과 회색만 번갈아)와 chartSequentialColors(연한 파랑에서 진한 파랑까지 10단계)를 쓴다. 첫 화면 지표 칸의 추이 선은 회색으로 낮춰 색은 증감 글자만 낸다.

### Named Rules
**The One Blue Rule.** 파랑은 한 가지 계열(blue / blue-deep / blue-tint)뿐이고, 누르는 것과 고른 것, 그리고 사이드바 업무 구역 제목에만 쓴다(2026-12-19 사용자 요청). 상태나 장식에 파랑을 쓰지 않는다.

**The Problems Only Rule.** 빨강·주황은 문제가 있는 곳(긴급·주의·나빠진 지표)에만 쓴다. 정상 상태와 0건은 무채색으로 둔다. 문제는 색만이 아니라 '긴급', '지금 발주' 같은 글자로도 말한다.

## Typography

**Display / Body / Label Font:** Pretendard Variable (앱에 포함, static/fonts/PretendardVariable.woff2, weight 45–920, OFL), 대체 Apple SD Gothic Neo, Noto Sans KR, sans-serif
**Mono:** D2Coding (대체 Noto Sans Mono)
**Icon Font:** Material Symbols Rounded (대체 Material Symbols Outlined)

**Character:** 한 가족의 굵기(400·600·650·700)와 크기만으로 위계를 만든다. 기본 글자 15px, 제목은 자간을 좁혀(-0.015 ~ -0.02em) 단단하게 하고 줄은 균형 있게 나눈다(text-wrap: balance).

### Hierarchy
- **Display** (700, 1.75rem, 1.25): 화면 제목(h1). 첫 화면도 같은 크기. 경로는 제목 아래 0.85rem 보조 회색.
- **Headline** (700, 1.3rem): 구역 제목(h2).
- **Title** (650, 1.1rem): 소제목(h3).
- **Panel Title** (700, 1.1rem): 패널 머리('오늘 할 일', '이번 주').
- **Lead Metric** (700, 화면 폭 따라 1.75–2.2rem): 한 줄에 지표가 셋 이상일 때 첫 지표. 칸도 조금 넓다.
- **Metric** (700, 화면 폭 따라 1.45–1.75rem): 나머지 지표 숫자. 단위(만원·명·%)는 보조 회색으로 낮춘다.
- **Week Date** (700, 1.15rem): 이번 주 칸의 날짜 숫자.
- **Body** (400, 1rem = 15px): 본문, 표 셀. 할 일 제목은 같은 크기에 650.
- **Label** (600, 0.87rem): 지표 라벨, 탭, 버튼, 로그인 입력 라벨.
- **Meta** (400, 0.85rem): 할 일 설명 줄(거래처 · 수량 · 입고일).
- **Tag** (700, 0.78rem): 할 일 상태 태그. 날짜 칸 기본 글자도 0.78rem.
- **Micro** (400, 0.76rem, 1.6): 날짜 칸 안의 '발주 n · 입고 n' 줄.

특수 크기: 구매청구 목록 열기 버튼 1.05rem, 로그인 제목 1.75rem, 로그인 소개 제목 1.7–2.3rem(clamp), 로그인 소개 본문 1rem. 아이콘은 1.3rem.

### Named Rules
**The Tabular Rule.** 앱 전체에 font-variant-numeric: tabular-nums. 숫자 열과 지표가 자리 폭 때문에 흔들리지 않는다. 한글은 word-break: keep-all.

## Layout

사이드바(데스크톱 276px 고정, 흰 면) 옆에 본문이 창 폭을 다 쓴다(max-width 없음). 본문 안쪽 여백은 위 2.4rem·좌우 1.75rem·아래 2.5rem, 1440px 이하에서는 좌우 1.25rem. 위쪽 머리 띠는 2.5rem 높이로 투명하게 얇게 둔다. 최상위 블록 사이 간격은 0.9rem, 사이드바 안은 0.2rem(가로 0.4rem)으로 촘촘하다.

지표 칸은 가로 한 줄(간격 0.75rem)에 같은 폭으로 늘어나고 높이도 맞춘다. 첫 화면 아래는 7:5 두 열: 왼쪽 할 일 패널(높이 560px, 안에서 스크롤), 오른쪽 이번 주 패널 위·에이전트 대화 패널 아래. 이번 주는 7칸 격자(간격 5px, 칸 최소 높이 5.6rem).

로그인 화면만 별도 배치: 왼쪽 먹색 면(전체 높이, 로고·소개) + 오른쪽 흰 면 폼(폭 최대 22.5rem). 640px 이하에서는 먹색 면이 로고만 남은 얇은 띠로 접힌다.

## Elevation & Depth

평면이다. 드롭 그림자로 면을 띄우지 않고, 패널·지표 칸·버튼·사이드바 모두 box-shadow: none. 깊이는 회색 바탕(ground) 위 흰 면(surface)의 톤 차이로만 만든다. 테두리 대신 안쪽 고리(inset ring)를 쓰는 곳은 둘뿐이다: 오늘 날짜 칸의 1.5px 파랑 고리와 휴무일 칸의 1px 선 고리. 로그인 입력 칸 포커스도 2px 파랑 고리다. 이것들은 선의 대용이지 띄우는 그림자가 아니다.

### Named Rules
**The Grey Ground Rule.** 구역은 회색 바탕 위 흰 면으로 나눈다. 흰 면에 테두리나 그림자를 두르지 않는다. 흰 면 안에서 다시 나눌 때는 회색 채움(ground)이나 1px 선(line)을 쓴다.

**The No Ornament Rule.** 그림자로 띄우기, 그라데이션, 반짝이·글로우, 로봇 얼굴 아이콘을 쓰지 않는다. 에이전트는 말풍선(forum) 아이콘으로 나타낸다.

## Motion

- **숫자:** 지표 숫자는 처음 나타날 때 0에서, 기간·월을 바꾸면 이전 값에서 새 값으로 0.65초 동안 움직인다(style.py MOTION_JS). 마지막에는 파이썬이 만든 글자 그대로 멈춘다. 날짜·시각·이름은 움직이지 않는다.
- **차트:** 새로 그려질 때 한 번 왼쪽부터 0.7초 펼쳐진다.
- 운영체제의 '움직임 줄이기'가 켜져 있으면 둘 다 움직이지 않는다. 그 밖의 등장 효과는 넣지 않는다.

## Shapes

모서리는 네 단계다. 상태 태그 6px(tag), 버튼·입력 칸·이번 주 날짜 칸·사이드바 메뉴 10px(control, 테마 baseRadius·buttonRadius), 펼침 상자·표·대화 입력창 12px(box), 패널·지표 칸·필터 바·폼 14px(panel). 바깥 면일수록 모서리가 크다. 로고는 파랑 정사각 타일(48 기준 모서리 11) 위 흰 'F' 한 글자이고, 밝은 바탕용(먹색 글자)과 어두운 바탕용(흰 글자) 두 가지 워드마크가 있다(fb_agent/assets).

## Components

### Buttons
- **Shape:** 10px 모서리, 그림자 없음, 글자 굵기 600.
- **Primary:** 파랑 채움에 흰 글자. hover는 진한 파랑.
- **Secondary:** 테두리 없는 회색 채움(ground)에 보조 진회색 글자. hover는 선 회색(line) 면에 제목 먹색 글자. 흰 패널 안에서도 같은 회색 채움. 할 일 줄의 이동 버튼('발주', '검토', '입고 처리', '보기')이 이 형태다.
- **Tertiary:** 면 없이 진한 파랑 글자(예: '달력 보기' + 달력 아이콘). hover는 제목 먹색.
- **Focus:** 2px 파랑 외곽선, 2px 띄움.

### Chips
- **할 일 상태 태그:** 6px 모서리, 0.78rem 굵게, 최소 폭 3.4rem 가운데 정렬. 기본은 회색 면 + 보조 진회색 글자. '긴급'은 연한 빨강 면 + 빨강, '지금 발주'·주의 이상징후는 연한 주황 면 + 주황, 근무 '신청'은 연한 파랑 면 + 진한 파랑.
- **세그먼트 선택(할 일 종류):** Streamlit segmented control, 선택된 칸만 연한 파랑 면 + 파랑 테두리·글자.

### Cards / Containers
- **Corner Style:** 14px.
- **Background:** 흰 면, 회색 바탕 위.
- **Shadow Strategy:** 없음(Elevation & Depth 참조).
- **Border:** 없음.
- **Internal Padding:** 패널 1rem 1.15rem 1.05rem, 지표 칸 0.95rem 1.15rem 0.9rem, 필터 바 0.9rem 1.15rem.
- **지표 칸:** 라벨(0.87rem 600 보조 진회색) 위, 큰 숫자 아래, 증감 글자, 회색 추이 영역 차트. 오른쪽 위에 흐린 회색 선 아이콘 하나(색 칩 없음). 라벨에 맞춰 아이콘을 고른다(매출 payments, 객수 groups, 인건 badge, 그 밖 analytics 등).
- **펼침 상자:** 흰 면 + 1px 선 + 12px. 사이드바 안에서는 테두리·면 없이 투명.

### Inputs / Fields
- **Style:** 흰 칸 + 1px 진한 선(line-strong), 10px. 흰 면 위에서도 회색 바탕 위에서도 칸이 보인다.
- **Focus:** 테두리가 파랑으로 바뀐다.
- **사이드바 검색·로그인 입력:** 테두리 없는 회색 채움 칸. 로그인 입력은 최소 높이 3rem, 포커스 시 2px 파랑 고리.

### Navigation
- **사이드바:** 흰 면, 데스크톱 276px. 메뉴는 왼쪽 정렬 글자 버튼(보조 진회색, 500). hover는 회색 면(ground), 선택된 메뉴는 연한 파랑 면 + 진한 파랑 굵게(700). 업무 구역 제목(매장 소통·매출·손익·발주·재고·인력·설정)은 진한 파랑 0.92rem 750, 위에 1px 선을 두고 메뉴보다 왼쪽에서 시작한다. 아이콘만 든 좁은 레일 버튼은 선택 시 연한 파랑 면 + 진한 파랑 아이콘. 메뉴 묶음은 테두리 없는 펼침.
- **탭:** 밑줄 하나. 글자 600, 안쪽 0.5rem 0.9rem, 기본 보조 회색, 선택 시 제목 먹색 + 2px 먹색 밑줄. 탭 목록 아래 1px 선.

### 오늘 할 일 목록 (Signature)
흰 패널 안의 줄 목록. 줄마다 왼쪽 상태 태그 · 가운데 제목(650 제목 먹색)과 설명 줄(0.85rem 보조 회색) · 오른쪽 회색 이동 버튼(최소 높이 2.1rem). 줄 사이는 1px 선. 급한 순서(긴급 발주 → 근무 신청 → 지금 발주 → 입고 → 이상징후)로 쌓고, 머리의 세그먼트로 종류를 좁힌다. 넘치면 '외 N건' 캡션.

### 이번 주 줄 (Signature)
7칸 격자, 칸은 회색 면 10px. 위에 날짜 숫자(1.15rem 굵게) + 요일, 아래 '발주 n / 입고 n' 두 줄(0.76rem, 숫자 굵게). 오늘 칸은 연한 파랑 면 + 1.5px 파랑 안쪽 고리, 휴무일은 투명 면 + 1px 선 고리 + 흐린 '휴무'. 긴급 발주가 있는 날만 발주 수가 빨강.

### 로그인 (Signature)
왼쪽 먹색(ink-heading) 면에 어두운 바탕용 로고와 흰 소개 제목, 슬레이트 설명. 오른쪽 흰 면에 제목 1.75rem, 회색 채움 입력 칸, 파랑 주 버튼(최소 높이 3rem). 이 화면에서만 CSS를 따로 주입한다.

## Do's and Don'ts

### Do:
- **Do** 구역은 회색 바탕(ground) 위 흰 면(surface) 14px로 나누고, 면 안의 하위 구분은 회색 채움이나 1px 선(line)으로 한다.
- **Do** 파랑(blue)은 주 버튼·선택·포커스에만, 빨강(danger)·주황(warn)은 문제가 있는 곳에만 쓴다. 문제는 글자('긴급', '지금 발주')로도 말한다.
- **Do** 보조 버튼은 테두리 없는 회색 채움, 주 버튼은 파랑 채움으로 한다(모서리 10px).
- **Do** 모서리는 6px(태그) · 10px(버튼·입력·날짜 칸) · 12px(표·펼침 상자·대화 입력) · 14px(패널·지표 칸) 중 하나를 쓴다.
- **Do** 아이콘은 Material Symbols Rounded 한 가지를 회색 가는 선(FILL 0, wght 300)으로 쓴다.
- **Do** 숫자는 tabular-nums, 캡션은 ink-muted로 써서 대비를 확보한다(Streamlit 기본 캡션의 투명도 0.6은 쓰지 않는다).

### Don't:
- **Don't** 드롭 그림자로 면을 띄우지 않는다(안쪽 1–2px 고리로 테두리를 대신하는 것은 예외).
- **Don't** 그라데이션·반짝이·글로우·로봇 얼굴 아이콘 같은 'AI 티' 나는 장식을 쓰지 않는다.
- **Don't** 파랑 외의 두 번째 포인트 색을 들이지 않는다. 지표마다 다른 색 칩을 붙이지 않는다.
- **Don't** 정상 상태나 0건에 빨강·주황·파랑 면을 입히지 않는다.
- **Don't** 흰 면에 테두리 상자를 겹쳐 상자 안에 상자를 만들지 않는다.
