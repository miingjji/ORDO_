"""ORDO 공용 저장소 (SQLite, Streamlit 비의존). 직원 휴대폰 화면과 관리자 웹이 같은 파일을 읽고 쓴다.

파일 위치는 환경변수 ORDO_DB, 없으면 data/local/ordo.db (git 에 넣지 않는다).
신청은 '대기'로 들어오고, 관리자가 decide() 를 부르기 전에는 확정되지 않는다.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

KST = timezone(timedelta(hours=9))
PENDING, APPROVED, REJECTED, CANCELED = "대기", "승인", "반려", "취소"

SCHEMA = """
CREATE TABLE IF NOT EXISTS pins (name TEXT PRIMARY KEY, salt BLOB NOT NULL, hash BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL, day TEXT NOT NULL, kind TEXT NOT NULL, cut_hours REAL NOT NULL DEFAULT 0, note TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT '대기', created_at TEXT NOT NULL,
    decided_at TEXT, decided_by TEXT, agent_action TEXT, substitute TEXT NOT NULL DEFAULT '', delta_hours REAL NOT NULL DEFAULT 0);
CREATE UNIQUE INDEX IF NOT EXISTS one_open_request ON requests(name, day) WHERE status IN ('대기', '승인');
CREATE TABLE IF NOT EXISTS availability (
    name TEXT NOT NULL, day TEXT NOT NULL, status TEXT NOT NULL, updated_at TEXT NOT NULL, PRIMARY KEY (name, day));
CREATE TABLE IF NOT EXISTS guide_progress (name TEXT PRIMARY KEY, state TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS notices (
    id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, body TEXT NOT NULL DEFAULT '', author TEXT NOT NULL,
    pinned INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS chat (
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, body TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'msg', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS guide_answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, at TEXT NOT NULL,
    qid TEXT NOT NULL, mode TEXT NOT NULL, correct INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS chat_read (room TEXT NOT NULL, side TEXT NOT NULL, last_id INTEGER NOT NULL, PRIMARY KEY (room, side));
CREATE TABLE IF NOT EXISTS assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, cids TEXT NOT NULL, solved TEXT NOT NULL DEFAULT '{}', reason TEXT NOT NULL,
    created_at TEXT NOT NULL, done_at TEXT);
CREATE TABLE IF NOT EXISTS agent_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT NOT NULL UNIQUE, state TEXT NOT NULL, data TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS agent_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, goal TEXT NOT NULL, step TEXT NOT NULL, body TEXT NOT NULL);
"""
STAFF, ADMIN = "staff", "admin"      # 채팅을 쓴 쪽
MANAGER = "수원점 관리자"             # 직원에게 보이는 관리자 이름 (누가 로그인했든 매장 이름으로 보낸다)


def _migrate(con: sqlite3.Connection) -> None:
    """채팅을 매장 전체 방 하나에서 직원별 1:1 방으로 나눈다. 예전 줄은 누구와 나눈 말인지 찾아 그 방에 넣는다."""
    have = {r["name"] for r in con.execute("PRAGMA table_info(chat)")}
    if {"room", "side", "demo"} <= have:
        return
    with con:
        for col, kind in (("room", "TEXT"), ("side", "TEXT"), ("demo", "INTEGER NOT NULL DEFAULT 0")):
            if col not in have:
                con.execute(f"ALTER TABLE chat ADD COLUMN {col} {kind}")
        room = None
        for r in con.execute("SELECT id, name, body, kind FROM chat WHERE room IS NULL ORDER BY id").fetchall():
            admin = r["kind"] == "decision" or "관리자" in r["name"] or r["name"] == "데모 사용자"
            room = (r["body"].split("님 ")[0] if r["kind"] == "decision" else room) if admin else r["name"]
            con.execute("UPDATE chat SET room = ?, side = ?, name = ? WHERE id = ?",
                        (room or "", ADMIN if admin else STAFF, MANAGER if admin else r["name"], r["id"]))


def path() -> Path:
    return Path(os.environ.get("ORDO_DB") or Path(__file__).resolve().parent / "data" / "local" / "ordo.db")


def _connect() -> sqlite3.Connection:
    p = path()
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p, timeout=10)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    _migrate(con)
    return con


def _query(sql: str, args: tuple = ()) -> list[dict]:
    with closing(_connect()) as con:
        return [dict(r) for r in con.execute(sql, args).fetchall()]


def _execute(sql: str, args: tuple = ()) -> int:
    """바뀐 줄 수."""
    with closing(_connect()) as con, con:
        return con.execute(sql, args).rowcount


def _now() -> str:
    return datetime.now(KST).strftime("%Y-%m-%d %H:%M")


def today_kst() -> date:
    return datetime.now(KST).date()


def version() -> tuple:
    """저장소가 바뀌었는지 알아보는 값 (파일 수정 시각)."""
    p = path()
    return (str(p), p.stat().st_mtime_ns) if p.exists() else (str(p), 0)


# ---------------- 직원 접속 번호 ----------------
def _hash(pin: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, 100_000)


def set_pin(name: str, pin: str) -> None:
    if not (pin.isdigit() and 4 <= len(pin) <= 8):
        raise ValueError("접속 번호는 숫자 4~8자리예요.")
    salt = secrets.token_bytes(16)
    _execute("INSERT OR REPLACE INTO pins(name, salt, hash) VALUES (?, ?, ?)", (name, salt, _hash(pin, salt)))


def check_pin(name: str, pin: str) -> bool:
    row = _query("SELECT salt, hash FROM pins WHERE name = ?", (name,))
    return bool(row) and secrets.compare_digest(row[0]["hash"], _hash(pin, row[0]["salt"]))


def names_with_pin() -> set[str]:
    return {r["name"] for r in _query("SELECT name FROM pins")}


# ---------------- 신청 ----------------
def add_request(name: str, day: date, kind: str, cut_hours: float = 0.0, note: str = "") -> bool:
    """대기 신청을 넣는다. 같은 사람·같은 날에 대기/승인 신청이 이미 있으면 False."""
    try:
        _execute("INSERT INTO requests(name, day, kind, cut_hours, note, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                 (name, day.isoformat(), kind, float(cut_hours) if kind == "단축" else 0.0, note.strip(), _now()))
    except sqlite3.IntegrityError:
        return False
    what = f"{kind} {float(cut_hours):g}시간" if kind == "단축" else kind
    post(name, f"{day:%m/%d}({'월화수목금토일'[day.weekday()]}) {what} 신청했어요" + (f" · {note.strip()}" if note.strip() else ""), kind="request")
    return True


def requests(status: str | None = None, name: str | None = None) -> list[dict]:
    """신청 목록(day 는 date). 대기는 오래 기다린 순, 그 밖에는 최근 것부터."""
    cond, args = [], []
    if status:
        cond.append("status = ?")
        args.append(status)
    if name:
        cond.append("name = ?")
        args.append(name)
    where = f" WHERE {' AND '.join(cond)}" if cond else ""
    order = "ASC" if status == PENDING else "DESC"
    rows = _query(f"SELECT * FROM requests{where} ORDER BY id {order}", tuple(args))
    for r in rows:
        r["day"] = date.fromisoformat(r["day"])
    return rows


def decide(request_id: int, approve: bool, by: str, agent_action: str = "", substitute: str = "", delta_hours: float = 0.0) -> bool:
    """관리자의 승인·반려. 아직 '대기'인 신청만 바뀐다 (이미 처리·취소됐으면 False)."""
    ok = _execute("UPDATE requests SET status = ?, decided_at = ?, decided_by = ?, agent_action = ?, substitute = ?, delta_hours = ? "
                  "WHERE id = ? AND status = ?",
                  (APPROVED if approve else REJECTED, _now(), by, agent_action, substitute if approve else "",
                   float(delta_hours) if approve else 0.0, request_id, PENDING)) == 1
    if ok:
        r = _query("SELECT name, day, kind FROM requests WHERE id = ?", (request_id,))[0]
        d = date.fromisoformat(r["day"])
        post(MANAGER, f"{r['name']}님 {d:%m/%d} {r['kind']} 신청을 {'승인' if approve else '반려'}했어요" + (f" · 대신 {substitute}님" if approve and substitute else ""),
             kind="decision", room=r["name"], side=ADMIN)
    return ok


def cancel(request_id: int, name: str) -> bool:
    """직원 본인의 대기 신청만 취소."""
    return _execute("UPDATE requests SET status = ? WHERE id = ? AND name = ? AND status = ?", (CANCELED, request_id, name, PENDING)) == 1


def adjustments() -> dict:
    """승인한 신청으로 바뀐 근무시간: 날짜 → ±시간."""
    out: dict = {}
    for r in requests(APPROVED):
        out[r["day"]] = out.get(r["day"], 0.0) + r["delta_hours"]
    return out


def unavailable(day: date) -> set[str]:
    """그날 대체 후보에서 빼야 하는 사람: 휴무 등을 신청(대기·승인)했거나 이미 대체로 들어가기로 한 사람."""
    out = set()
    for r in requests():
        if r["day"] == day and r["status"] in (PENDING, APPROVED):
            out.add(r["name"])
            if r["status"] == APPROVED and r["substitute"]:
                out.add(r["substitute"])
    return out


# ---------------- 근무 가능 시간 (다음 달 배치안에 반영) ----------------
AVAIL = ("불가", "가능")       # 못 나오는 날 · 더 나올 수 있는 날


def set_availability(name: str, ym: str, unable: list, extra: list) -> None:
    """그 달 제출을 통째로 바꾼다. 같은 날을 둘 다 고르면 '불가'를 따른다."""
    with closing(_connect()) as con, con:
        con.execute("DELETE FROM availability WHERE name = ? AND day LIKE ?", (name, f"{ym}-%"))
        now = _now()
        for status, days in (("가능", extra), ("불가", unable)):
            for d in days:
                con.execute("INSERT OR REPLACE INTO availability(name, day, status, updated_at) VALUES (?, ?, ?, ?)",
                            (name, d.isoformat(), status, now))


def availability(ym: str, name: str | None = None) -> dict:
    """{이름: {date: '불가'|'가능'}}."""
    sql, args = "SELECT name, day, status FROM availability WHERE day LIKE ?", [f"{ym}-%"]
    if name:
        sql, args = sql + " AND name = ?", args + [name]
    out: dict = {}
    for r in _query(sql, tuple(args)):
        out.setdefault(r["name"], {})[date.fromisoformat(r["day"])] = r["status"]
    return out


def availability_updated(ym: str) -> dict:
    """{이름: 마지막 제출 시각}."""
    return {r["name"]: r["at"] for r in _query("SELECT name, MAX(updated_at) AS at FROM availability WHERE day LIKE ? GROUP BY name", (f"{ym}-%",))}


# ---------------- 교육(Guide) 진도 ----------------
def save_guide(name: str, state: dict) -> None:
    _execute("INSERT OR REPLACE INTO guide_progress(name, state, updated_at) VALUES (?, ?, ?)",
             (name, json.dumps(state, ensure_ascii=False), _now()))


def load_guide(name: str) -> dict | None:
    row = _query("SELECT state FROM guide_progress WHERE name = ?", (name,))
    return json.loads(row[0]["state"]) if row else None


def guide_all() -> dict[str, tuple[dict, str]]:
    """직원 이름 → (학습 상태, 마지막 학습 시각)."""
    return {r["name"]: (json.loads(r["state"]), r["updated_at"]) for r in _query("SELECT * FROM guide_progress")}


def log_answer(name: str, qid: str, mode: str, correct: bool) -> None:
    _execute("INSERT INTO guide_answers(name, at, qid, mode, correct) VALUES (?, ?, ?, ?, ?)", (name, _now(), qid, mode, int(correct)))


def answer_stats() -> list[dict]:
    """문항별 학습 중 첫 응답 정답률 (관리자: 자주 틀리는 문항)."""
    return _query("SELECT qid, COUNT(*) AS n, AVG(correct) AS rate FROM guide_answers WHERE mode = 'learn' GROUP BY qid ORDER BY rate ASC, n DESC")


def reset_guide(name: str) -> None:
    _execute("DELETE FROM guide_progress WHERE name = ?", (name,))


# ---------------- 공지·채팅 (매장 밴드 대신) ----------------
def add_notice(title: str, body: str, author: str, pinned: bool = False) -> int:
    with closing(_connect()) as c, c:
        cur = c.execute("INSERT INTO notices(title, body, author, pinned, created_at) VALUES (?, ?, ?, ?, ?)",
                        (title.strip(), body.strip(), author, int(pinned), _now()))
        return int(cur.lastrowid)


def notices(limit: int = 30) -> list[dict]:
    """고정 공지 먼저, 그다음 최신순."""
    return _query("SELECT * FROM notices ORDER BY pinned DESC, id DESC LIMIT ?", (limit,))


def delete_notice(notice_id: int) -> bool:
    return _execute("DELETE FROM notices WHERE id = ?", (notice_id,)) == 1


def post(name: str, body: str, kind: str = "msg", room: str | None = None, side: str = STAFF, demo: bool = False, at: str = "") -> int:
    """채팅 한 줄을 넣고 번호를 돌려준다 (빈 글이면 0). room = 대화 상대 직원 이름, 비우면 쓴 사람의 방.
    kind: msg(사람이 쓴 말) · request(근무 신청) · decision(승인·반려) · ask(ORDO 가 근무 가능 여부를 묻는 말)."""
    if not body.strip():
        return 0
    with closing(_connect()) as con, con:
        mid = int(con.execute("INSERT INTO chat(name, body, kind, created_at, room, side, demo) VALUES (?, ?, ?, ?, ?, ?, ?)",
                              (name, body.strip(), kind, at or _now(), room or name, side, int(demo))).lastrowid)
        con.execute("INSERT OR REPLACE INTO chat_read(room, side, last_id) VALUES (?, ?, ?)", (room or name, side, mid))   # 쓴 쪽은 여기까지 읽었다
    return mid


def chat(limit: int = 80, room: str | None = None) -> list[dict]:
    """오래된 것부터 (화면에서 아래가 최신). room 을 주면 그 직원과의 대화만."""
    cond, args = ("AND room = ?", (room,)) if room else ("", ())
    return list(reversed(_query(f"SELECT * FROM chat WHERE kind != 'notice' {cond} ORDER BY id DESC LIMIT ?", (*args, limit))))


def rooms() -> list[dict]:
    """직원별 방: 마지막 글과 관리자가 아직 안 읽은 수. 최근 대화가 위."""
    return _query("""SELECT c.room, c.body, c.kind, c.side, c.created_at, c.id AS last_id, c.demo,
        (SELECT COUNT(*) FROM chat x WHERE x.room = c.room AND x.side = 'staff'
           AND x.id > COALESCE((SELECT last_id FROM chat_read r WHERE r.room = c.room AND r.side = 'admin'), 0)) AS unread
        FROM chat c WHERE c.id IN (SELECT MAX(id) FROM chat WHERE kind != 'notice' AND room != '' GROUP BY room) ORDER BY c.id DESC""")


def mark_read(room: str, side: str) -> None:
    _execute("INSERT OR REPLACE INTO chat_read(room, side, last_id) SELECT ?, ?, COALESCE(MAX(id), 0) FROM chat WHERE room = ?", (room, side, room))


def unread(side: str, room: str | None = None) -> list[dict]:
    """side 가 아직 안 읽은 상대편 글 (오래된 것부터)."""
    cond, args = ("AND c.room = ?", (room,)) if room else ("", ())
    return _query(f"""SELECT c.* FROM chat c WHERE c.side != ? AND c.kind != 'notice' {cond}
        AND c.id > COALESCE((SELECT last_id FROM chat_read r WHERE r.room = c.room AND r.side = ?), 0) ORDER BY c.id""", (side, *args, side))


def delete_demo_chat() -> int:
    """시연용으로 넣은 대화만 지운다."""
    return _execute("DELETE FROM chat WHERE demo = 1 OR room IN (SELECT DISTINCT room FROM chat WHERE demo = 1)")


# ---------------- ORDO 에이전트: 맞춤 복습 · 진행 중인 일 · 기록 ----------------
def assign(name: str, cids: list[str], reason: str) -> int:
    with closing(_connect()) as con, con:
        return int(con.execute("INSERT INTO assignments(name, cids, reason, created_at) VALUES (?, ?, ?, ?)",
                               (name, json.dumps(cids), reason, _now())).lastrowid)


def assignments(name: str | None = None, open_only: bool = False) -> list[dict]:
    rows = _query("SELECT * FROM assignments ORDER BY id DESC")
    for r in rows:
        r["cids"], r["solved"] = json.loads(r["cids"]), json.loads(r["solved"])
    return [r for r in rows if (name is None or r["name"] == name) and not (open_only and r["done_at"])]


def solve_assignment(aid: int, cid: str, correct: bool) -> None:
    row = next((r for r in assignments() if r["id"] == aid), None)
    if row is None or cid not in row["cids"]:
        return
    row["solved"].setdefault(cid, bool(correct))
    done = _now() if set(row["cids"]) <= set(row["solved"]) else None
    _execute("UPDATE assignments SET solved = ?, done_at = ? WHERE id = ?", (json.dumps(row["solved"]), done, aid))


def answers(name: str) -> list[dict]:
    """그 직원이 푼 기록 (오래된 것부터)."""
    return _query("SELECT at, qid, mode, correct FROM guide_answers WHERE name = ? ORDER BY id", (name,))


def save_task(key: str, state: str, data: dict) -> None:
    _execute("INSERT INTO agent_tasks(key, state, data, updated_at) VALUES (?, ?, ?, ?) "
             "ON CONFLICT(key) DO UPDATE SET state = excluded.state, data = excluded.data, updated_at = excluded.updated_at",
             (key, state, json.dumps(data, ensure_ascii=False), _now()))


def tasks(state: str | None = None) -> list[dict]:
    rows = _query("SELECT * FROM agent_tasks" + (" WHERE state = ?" if state else "") + " ORDER BY id", (state,) if state else ())
    for r in rows:
        r["data"] = json.loads(r["data"])
    return rows


def log(goal: str, step: str, body: str) -> None:
    """에이전트가 한 일. 바로 앞 기록과 같은 말이면 다시 적지 않는다."""
    last = _query("SELECT body FROM agent_log WHERE goal = ? ORDER BY id DESC LIMIT 1", (goal,))
    if not last or last[0]["body"] != body:
        _execute("INSERT INTO agent_log(at, goal, step, body) VALUES (?, ?, ?, ?)", (_now(), goal, step, body))


def logs(limit: int = 40) -> list[dict]:
    return _query("SELECT * FROM agent_log ORDER BY id DESC LIMIT ?", (limit,))
