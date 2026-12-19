"""시연용 채팅: 실제 직원이 아닌 가상 인물과의 대화를 넣고 지운다. 모든 줄에 demo 표시가 붙고 화면에 '시연'으로 보인다."""
import store_db

S, A = store_db.STAFF, store_db.ADMIN
ROOMS = {   # 명단에 없는 가상 이름. (쓴 쪽, 글)
    "정하늘": [(S, "안녕하세요! 이번 주부터 일하게 된 정하늘입니다"), (A, "반가워요 하늘님. 궁금한 점은 여기에 편하게 남겨 주세요."), (S, "첫 출근 날 뭐 챙겨가야 하나요?")],
    "오지우": [(S, "스케줄에 CS라고 적혀 있는데 CS면 몇 시 출근이에요?")],
    "한서준": [(S, "샘플러 먹는 순서가 자꾸 헷갈려요ㅠㅠ 순서가 어떻게 되죠?")],
    "윤다은": [(A, "다은님 보건증 확인했어요. 감사합니다."), (S, "네 감사합니다!"), (A, "토요일에 봬요.")],
}


def add() -> int:
    """아직 없는 방만 넣는다. 명단에 같은 이름의 실제 직원이 있으면 그 방은 넣지 않는다."""
    import accounts
    real = {s["name"] for s in accounts.staff_roster()}
    have = {r["room"] for r in store_db.rooms()}
    n = 0
    for room, lines in reversed(ROOMS.items()):
        if room in have | real:
            continue
        for side, body in lines:
            store_db.post(room if side == S else store_db.MANAGER, body, room=room, side=side, demo=True)
            n += 1
    return n
