"""시연용 채팅: 실제 직원이 아닌 가상 인물과의 대화를 넣고 지운다. 모든 줄에 demo 표시가 붙고 화면에 '시연'으로 보인다."""
from datetime import datetime, timedelta

import store_db

S, A = store_db.STAFF, store_db.ADMIN
ROOMS = {   # 명단에 없는 가상 이름. (며칠 전, 시각, 쓴 쪽, 글) — 0 = 오늘. 오늘 글은 지금보다 늦은 시각이면 지금 바로 앞으로 당긴다
    "정하늘": [(1, "16:20", S, "안녕하세요! 다음 주부터 일하게 된 정하늘입니다"), (1, "16:41", A, "반가워요 하늘님. 궁금한 점은 여기에 편하게 남겨 주세요."), (0, "13:52", S, "첫 출근 날 뭐 챙겨가야 하나요?")],
    "오지우": [(0, "13:38", S, "스케줄에 CS라고 적혀 있는데 CS면 몇 시 출근이에요?")],
    "한서준": [(1, "21:08", S, "오늘 샘플러 설명하다가 순서를 틀렸어요ㅠㅠ"), (1, "21:15", A, "괜찮아요. 교육 탭 샘플러 카드 한 번 더 보고 오면 금방 익혀요."), (0, "12:47", S, "샘플러 먹는 순서가 어떻게 되죠? 자꾸 헷갈려요")],
    "서유진": [(0, "11:26", S, "점장님 오늘 쉬는시간 30분 더 써도 될까요?")],
    "배도윤": [(2, "18:30", S, "24일에 가족 모임이 있어서 쉬고 싶은데 될까요?"), (2, "18:52", A, "신청 탭에서 24일로 휴무 신청 보내 주세요. 인원 보고 알려 줄게요."), (2, "18:55", S, "네 방금 보냈어요!")],
    "문채원": [(0, "10:12", S, "어제 마감하면서 보니까 물티슈가 한 박스밖에 안 남았어요"), (0, "10:15", S, "주문 넣어야 할 것 같아요")],
    "임시우": [(1, "09:40", A, "시우님 이번 주 토요일 11시 출근 가능할까요?"), (1, "10:02", S, "네, 가능해요"), (1, "10:05", A, "고마워요. 스케줄에 넣어 둘게요.")],
    "윤다은": [(3, "15:10", S, "보건증 찍어서 보내드려도 되나요?"), (3, "15:22", A, "네, 원본은 첫 출근 날 가져와 주세요."), (2, "11:03", S, "오늘 나왔어요. 토요일에 들고 갈게요")],
    "강이안": [(1, "22:14", S, "우육면 맵기 조절되냐고 물어보시는 손님이 계셨는데 뭐라고 안내하면 돼요?")],
    "송하린": [(3, "20:45", S, "B 구역 테이블 하나가 흔들려요"), (3, "20:58", A, "말해 줘서 고마워요. 내일 오전에 고쳐 놓을게요."), (2, "11:30", A, "테이블 수리했어요. 또 흔들리면 알려 주세요."), (2, "11:34", S, "확인했습니다 감사합니다!")],
}


def add() -> int:
    """아직 없는 방만 넣는다. 명단에 같은 이름의 실제 직원이 있으면 그 방은 넣지 않는다."""
    import accounts
    skip = {s["name"] for s in accounts.staff_roster()} | {r["room"] for r in store_db.rooms()}
    now = datetime.now(store_db.KST).replace(tzinfo=None, second=0, microsecond=0)
    rows = []
    for room, lines in ROOMS.items():
        if room in skip:
            continue
        for i, (ago, hm, side, body) in enumerate(lines):
            h, m = map(int, hm.split(":"))
            at = (now - timedelta(days=ago)).replace(hour=h, minute=m)
            rows.append((min(at, now - timedelta(minutes=len(lines) - i)), room, side, body))
    for at, room, side, body in sorted(rows, key=lambda r: r[0]):       # 최근 대화가 위로 오도록 시각 순으로 넣는다
        store_db.post(room if side == S else store_db.MANAGER, body, room=room, side=side, demo=True, at=f"{at:%Y-%m-%d %H:%M}")
        if side == S and (now - at).days >= 1 and ROOMS[room][-1][0] >= 2:      # 끝난 지난 대화는 읽은 것으로 둔다
            store_db.mark_read(room, A)
    return len(rows)


def seed_if_empty() -> None:
    """시연용 배포(DEMO_PIN 설정)에서 대화가 하나도 없으면 채워 둔다. 배포 앱은 다시 시작하면 DB 가 비기 때문이다."""
    import accounts
    if accounts._setting("DEMO_PIN") and not store_db.rooms():
        add()
