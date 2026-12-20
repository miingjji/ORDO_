"""테스트는 소형 fixture 마스터(testdata/master)를 전제로 한다. 모든 test_*.py 가 가장 먼저 import 해서 FB_MASTER_DIR 을 고정한다.
(실제 마스터를 쓰는 테스트는 test_real_mode.py / test_real_sales.py 처럼 FB_MASTER_DIR 을 지운 별도 프로세스에서 실행한다.)"""
import os
import tempfile
from pathlib import Path

os.environ["FB_MASTER_DIR"] = str(Path(__file__).resolve().parent / "testdata" / "master")
os.environ.setdefault("ORDO_DB", os.path.join(tempfile.mkdtemp(prefix="ordo-test-"), "ordo.db"))   # 테스트가 실제 신청 DB 를 건드리지 않게

os.environ.setdefault("OPENROUTER_API_KEY", "none")      # 테스트가 실제 AI 를 부르지 않게
