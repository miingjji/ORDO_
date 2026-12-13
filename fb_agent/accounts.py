"""누가 어느 화면을 쓰는가 (Streamlit 비의존). 명단은 스케줄 정제 자료의 마지막 달에서 읽는다.

직원 휴대폰 화면 = PT·PT리더(비정규직)와 사원. 그 밖의 직급(점장·매니저·트레이너 등)은 관리자 웹.
"""
from __future__ import annotations

import os

import labor_data

STAFF_RANKS = ("PT", "PT리더", "사원")


def demo_staff() -> str:
    """시연용 직원 이름 (환경변수 또는 secrets 의 DEMO_STAFF). 실제 직원 이름 대신 시연자 본인 이름으로 로그인할 때 쓴다."""
    name = os.environ.get("DEMO_STAFF", "")
    if not name:
        try:
            import streamlit as st
            name = str(st.secrets.get("DEMO_STAFF", ""))
        except Exception:      # secrets 파일 없음
            name = ""
    return name.strip()


def staff_roster() -> list[dict]:
    """직원 화면 대상: [{name, rank, dept}] (이름 순)."""
    if not labor_data.available():
        return []
    p = labor_data._t("인원월별")
    p = p[p["월"] == p["월"].max()]
    p = p[p["직급"].isin(STAFF_RANKS) | p["구분"].isin(["PT", "PT리더"])]
    out = [{"name": r["이름"], "rank": r["직급"], "dept": r["주부서"]} for _, r in p.sort_values("이름").iterrows()]
    demo = demo_staff()
    if demo and all(s["name"] != demo for s in out):
        out.append({"name": demo, "rank": "PT", "dept": "FOH"})
    return out


def find_staff(name: str) -> dict | None:
    return next((s for s in staff_roster() if s["name"] == name.strip()), None)
