"""승인한 신청을 스케줄에 합쳐 보여 준다 (Streamlit 비의존).

실제 스케줄·배치안은 고치지 않고 읽을 때 합친다. 쉬기로 한 사람은 그날 쉬는 날이 되고, 대체 근무자는 같은 근무 코드로 들어간다.
화면과 안내용이다. 필요 인원 판단은 원래 스케줄에 store_db.adjustments() 를 더해 계산하므로 여기 결과를 넣으면 두 번 빠진다.
"""
from __future__ import annotations

import pandas as pd

import store_db

WORKING = ("근무", "훈련", "교육")


def apply(rows: pd.DataFrame, approved: list[dict] | None = None) -> pd.DataFrame:
    """rows(_foh_rows 와 같은 열) + '변경' 열(승인으로 바뀐 내용, 없으면 ''). 처리한 순서대로 합친다."""
    out = rows.copy()
    out["변경"] = ""
    for r in sorted(store_db.requests(store_db.APPROVED) if approved is None else approved, key=lambda r: (r.get("decided_at") or "", r["id"])):
        day = out["date"] == r["day"]
        me = day & (out["이름"] == r["name"]) & out["종류"].isin(WORKING)
        if not me.any():                       # 원래 근무가 없던 날이면 바꿀 것이 없다
            continue
        was = out[me].iloc[0]
        if r["kind"] == "단축":
            cut = min(float(r["cut_hours"]), float(was["근무시간"]))
            out.loc[me, "근무시간"] = float(was["근무시간"]) - cut
            out.loc[me, "변경"] = f"{cut:g}시간 단축 승인"
            continue
        out.loc[me, ["원문", "종류", "근무시간"]] = ["/" if r["kind"] == "휴무" else r["kind"], r["kind"], 0.0]
        out.loc[me, "변경"] = f"{r['kind']} 승인"
        sub = r["substitute"]
        if not sub:
            continue
        there, note = day & (out["이름"] == sub), f"{r['name']}님 대신 근무"
        if there.any():
            out.loc[there, ["원문", "종류", "근무시간"]] = [was["원문"], was["종류"], float(was["근무시간"])]
            out.loc[there, "변경"] = note
        else:                                  # 그날 칸이 없던 사람: 본인의 다른 날 정보에 근무만 얹는다
            own = out[out["이름"] == sub]
            base = (own if len(own) else out[me]).iloc[0].to_dict()
            base.update({"이름": sub, **{c: was[c] for c in ("월", "날짜", "date", "원문", "종류", "근무시간", "초안") if c in was}, "변경": note})
            out = pd.concat([out, pd.DataFrame([base])], ignore_index=True)
    return out
