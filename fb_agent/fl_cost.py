"""월별 FL 코스트 (Streamlit 비의존): 식재료 원가(F)와 변동 인건비(L)를 POS 순매출과 견준다. 가상 값 없음.

· 식재료 원가 = 수불부 수불마감 '합계' 행의 원재료비 + 잡비 + 재고자산 폐기손실 (원재료·반제품 사용분, 소모품비 제외).
  = 그 달 실사 기준으로 실제 쓴 식재료 금액. 수불 항등식은 전 기간 성립해 믿을 수 있다(ledger 정제 결과).
· 매출은 수불부의 매출(오타가 있던 달이 있음)이 아니라 POS 순매출(POS_대조_월별.csv)을 쓴다.
· 인건비는 PT·PT리더 시급 인건비(주휴 포함)만이다. 정직원 급여는 자료가 없어 들어가지 않는다 → 화면에 꼭 밝힌다.
"""
from functools import lru_cache
from pathlib import Path

import pandas as pd

import labor_data

LEDGER = Path(__file__).resolve().parent / "data" / "cleaned" / "수불부"
COLUMNS = ["월", "순매출", "식재료원가", "폐기손실", "원가율", "인건비", "인건비율", "FL", "FL율"]


def available() -> bool:
    return (LEDGER / "POS_대조_월별.csv").exists()


def _food_cost(ym: str) -> tuple[float, float] | None:
    f = LEDGER / ym[:4] / ym / "수불요약_수불마감_정제.csv"
    if not f.exists():
        return None
    t = pd.read_csv(f, encoding="utf-8-sig").set_index("계정명").loc["합계"]
    waste = float(t["출고_재고자산폐기손실"])
    return float(t["출고_원재료비"] + t["출고_잡비"]) + waste, waste


@lru_cache(maxsize=1)
def monthly() -> pd.DataFrame:
    """월, 순매출, 식재료원가, 폐기손실, 원가율(%), 인건비(PT), 인건비율(%), FL, FL율(%). 수불부가 있는 달만."""
    if not available():
        return pd.DataFrame(columns=COLUMNS)
    pos = pd.read_csv(LEDGER / "POS_대조_월별.csv", encoding="utf-8-sig")[["월", "POS_순매출"]]
    labor = labor_data.monthly_cost()[["월", "합계(원)"]] if labor_data.available() else pd.DataFrame(columns=["월", "합계(원)"])
    rows = []
    for ym, sales in zip(pos["월"], pos["POS_순매출"]):
        food = _food_cost(ym)
        if food is None or not sales:
            continue
        lab = labor.loc[labor["월"] == ym, "합계(원)"]
        lab = float(lab.iloc[0]) if len(lab) and lab.iloc[0] > 0 else None
        cost, waste = food
        fl = cost + lab if lab is not None else None
        rows.append({"월": ym, "순매출": int(sales), "식재료원가": round(cost), "폐기손실": round(waste),
                     "원가율": round(cost / sales * 100, 1), "인건비": round(lab) if lab is not None else None,
                     "인건비율": round(lab / sales * 100, 1) if lab is not None else None,
                     "FL": round(fl) if fl is not None else None, "FL율": round(fl / sales * 100, 1) if fl is not None else None})
    return pd.DataFrame(rows, columns=COLUMNS)
