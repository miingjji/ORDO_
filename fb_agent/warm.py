"""서버가 켜진 뒤 처음 여는 화면이 느리지 않게, 무거운 계산(매출 예측·배치안·주간 필요량·발주 이력)을 뒤에서 미리 해 둔다.

로그인 화면이 떠 있는 동안 한 번만 돈다. 결과는 각 모듈의 캐시에 남고 화면은 그 캐시를 쓴다. 하나가 실패해도 나머지는 계속하고, 화면은 평소처럼 직접 계산한다."""
import logging
import threading
import time
from datetime import timedelta

import streamlit as st

from config import TEST_MASTER, default_today

log = logging.getLogger(__name__)
_first = threading.Event()      # 첫 화면에 필요한 계산이 끝났나
_shown = threading.Event()      # 첫 화면이 다 그려졌나
FIRST = 7                       # _jobs 앞쪽 몇 개가 첫 화면용인가


def _jobs() -> list:
    import altair  # noqa: F401  (불러오는 데만 0.5초)
    import agent_run
    import insights
    import sales_data as sd
    import staffing_agent as sa
    import team_plan
    import unit_info
    from views import purchase as pu
    day = default_today()
    return [lambda: insights.master_stock_g(day), lambda: insights.sim_on_order(day), lambda: insights.order_forecast(day), unit_info.history_units,
            lambda: sd.forecast_daily(day.replace(day=28) + timedelta(days=7)), team_plan.current, lambda: agent_run._months(day, sa.data_version()),
            lambda: pu._weekly_plan(pu._monday(day)), pu.active_codes, lambda: pu._engine_table(day, pu._engine_stamp())]


def _run():
    logging.getLogger("streamlit.runtime.scriptrunner_utils.script_run_context").setLevel(logging.ERROR)      # 화면 없이 캐시만 채우므로 생기는 안내를 줄인다
    try:
        jobs = _jobs()
    except Exception:
        log.exception("미리 계산할 준비를 하지 못함")
        _first.set()
        return
    for i, job in enumerate(jobs):
        if i == FIRST:
            _first.set()
            _shown.wait(40)      # 첫 화면이 다 그려질 때까지 양보한다
            time.sleep(0.5)
        try:
            job()
        except Exception:
            log.exception("미리 계산 실패")


def wait(seconds: float = 15):
    """첫 화면용 계산이 아직 돌고 있으면 끝나기를 기다린다. 같은 계산을 화면과 뒤에서 동시에 하면 둘 다 느려진다."""
    if not TEST_MASTER:
        _first.wait(seconds)


def shown():
    _shown.set()


@st.cache_resource(show_spinner=False)
def start() -> bool:
    """서버마다 한 번. 테스트 자료로 돌 때는 하지 않는다."""
    if TEST_MASTER:
        return False
    threading.Thread(target=_run, name="ordo-warm", daemon=True).start()
    return True
