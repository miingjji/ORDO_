"""만든 엑셀을 검사한다: 시트별 크기·빈칸, 그리고 원본 마크다운에서 따로 읽은 발주수량과의 대조.

    .venv/bin/python analysis/timeseries/verify_excel.py [--xlsx 경로.xlsx]

build_excel.py 의 정제 데이터가 아니라 data/source 의 구매청구 원본을 직접 읽어 비교한다.
"""
import argparse
import csv
import io
import re
import subprocess
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook

from build_excel import CK_PATTERN, DATA_COMMIT, DEFAULT_OUT, END, MERGE, REPO, START


def git(*args) -> str:
    return subprocess.run(["git", "-c", "core.quotepath=false", "-C", str(REPO), *args],
                          check=True, capture_output=True, text=True).stdout


def source_orders() -> dict:
    """{(청구일, 품목코드): 발주수량} — 원본 표에서 직접."""
    files = [f for f in git("ls-tree", "-r", "--name-only", DATA_COMMIT, "fb_agent/data/source").splitlines()
             if "구매청구_리스트" in f]
    out = defaultdict(float)
    seen, copies = set(), []
    for f in files:
        cols = None
        for line in git("show", f"{DATA_COMMIT}:{f}").splitlines():
            if not line.startswith("|"):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if "YMD" in cells and "발주수량" in cells:
                cols = {name: cells.index(name) for name in ("YMD", "발주수량", "O_YYYYMM", "O_NO", "O_SEQ")}
                continue
            if cols is None or not re.fullmatch(r"20\d{6}(\.0)?", cells[cols["YMD"]]):
                continue
            code = next(c for c in cells if re.fullmatch(r"0[1-3]\d{8}", c))
            day = datetime.strptime(cells[cols["YMD"]][:8], "%Y%m%d").date()
            if not START.date() <= day <= END.date():
                continue
            qty = float(cells[cols["발주수량"]].replace(",", ""))
            line_id = tuple(cells[cols[k]] for k in ("O_YYYYMM", "O_NO", "O_SEQ"))
            key = (day, code, qty, *line_id)
            if all(line_id) and key in seen:  # 같은 발주 줄의 사본 (입고일만 다름)
                copies.append(qty)
                continue
            seen.add(key)
            out[day, MERGE.get(code, code)] += qty
    total = sum(out.values())
    print(f"원본 파일 {len(files)}개, 발주수량 합 {total + sum(copies):,.2f} − 사본 {len(copies)}줄 {sum(copies):,.2f} = {total:,.2f}")
    return out


def ck_source() -> dict:
    """{(월, 품목코드): 수불부 입고내역의 '당월합계_수량'} — 날짜별 칸과 별개 열."""
    files = [f for f in git("ls-tree", "-r", "--name-only", DATA_COMMIT, "fb_agent/data/cleaned/수불부").splitlines()
             if f.endswith("입고내역_정제.csv")]
    month = defaultdict(float)
    for f in files:
        ym = f.split("/")[-2]
        for r in csv.DictReader(io.StringIO(git("show", f"{DATA_COMMIT}:{f}").lstrip("\ufeff"))):
            if r["거래처명"] == "CK" and re.search(CK_PATTERN, r["품명"]) and f"{START:%Y-%m}" <= ym <= f"{END:%Y-%m}":
                month[r["품목코드_RMS"], ym] += float(r["당월합계_수량"] or 0)
    return month


def main(path: Path):
    wb = load_workbook(path)
    print("시트", wb.sheetnames)
    tables = {}
    for ws in wb:
        rows = list(ws.iter_rows(values_only=True))
        if ws.title in ("진단요약", "설명"):
            rows = rows[next(i for i, r in enumerate(rows) if r[0] == "품목군"):]
        blank = sum(v is None or v == "" for r in rows[1:] for v in r)
        print(f"{ws.title}: 표 {len(rows) - 1}행 × {len(rows[0])}열, 빈칸 {blank:,}")
        tables[ws.title] = rows

    items = [dict(zip(tables["설명"][0], r)) for r in tables["설명"][1:]]
    shop = {r["열 이름"]: r["품목코드"] for r in items if r["품목군"] != "CK"}
    ck = {r["열 이름"]: r["품목코드"] for r in items if r["품목군"] == "CK" and not r["품목코드"].startswith("합계")}
    src, month = source_orders(), ck_source()
    want = {h: sum(v for (_, k), v in src.items() if k == c) for h, c in shop.items()}
    want |= {h: sum(v for (k, _), v in month.items() if k == c) for h, c in ck.items()}

    for name in ("일별_발주량", "주별_발주량", "월별_발주량"):
        head, *rows = tables[name]
        for label, cols in (("발주 품목", shop), ("CK 품목", ck)):
            sums = {h: sum(r[head.index(h)] or 0 for r in rows) for h in cols}
            diff = sum(abs(sums[h] - want[h]) > 1e-9 for h in cols)
            print(f"{name} {label}: 합 {sum(sums.values()):,.2f} / 원본 {sum(want[h] for h in cols):,.2f} / 다른 품목 {diff}개")

    head, *rows = tables["일별_발주량"]
    bad = sum(abs((r[head.index(h)] or 0) - src.get((r[0].date(), c), 0)) > 1e-9 for r in rows for h, c in shop.items())
    mhead, *mrows = tables["월별_발주량"]
    bad_ck = sum(abs((r[mhead.index(h)] or 0) - month.get((c, r[0]), 0)) > 1e-9 for r in mrows for h, c in ck.items())
    open_blank = sum(r[head.index(h)] is None for r in rows if r[2] != "휴점" for h in shop)
    print(f"발주 품목 일별 칸 중 원본과 다른 칸 {bad}, CK 월별 칸 중 다른 칸 {bad_ck}")
    print(f"날짜 {len(rows)}개(중복 {len(rows) - len({r[0] for r in rows})}), 발주 품목의 영업일 빈칸 {open_blank}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--xlsx", type=Path, default=DEFAULT_OUT)
    main(ap.parse_args().xlsx)
