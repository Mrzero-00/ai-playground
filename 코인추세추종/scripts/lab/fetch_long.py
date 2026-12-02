"""긴 일별 자료를 FRED 공개 CSV 로 받는다(LOOP.md 74회차 — 코인 아닌 몫의 긴 창). 키 없음.
  data/ml/long/<ID>.csv   (observation_date, 값)
사용법: python3 scripts/lab/fetch_long.py
"""
import sys
import time
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "data" / "ml" / "long"
IDS = {
    "NASDAQCOM": "나스닥 종합(1971 ~)",
    "NASDAQ100": "나스닥 100(1986 ~)",
    "NIKKEI225": "닛케이 225(엔)",
    "DEXJPUS": "엔/달러",
    "NASDAQNQKR": "나스닥 한국 지수(2001 ~)",
    "NASDAQNQJP": "나스닥 일본 지수(2001 ~)",
    "DGS10": "미국 10년 금리",
    "DGS20": "미국 20년 금리",
    "DGS30": "미국 30년 금리",
    "DTB3": "미국 3달 국채 금리",
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for sid, name in IDS.items():
        req = urllib.request.Request(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", headers={"User-Agent": "python-urllib"})
        b = urllib.request.urlopen(req, timeout=60).read()
        lines = b.decode("utf-8").strip().splitlines()
        if not lines or not lines[0].startswith("observation_date"):
            print(f"{sid}: 형식이 다르다 — 건너뜀", flush=True)
            continue
        (OUT / f"{sid}.csv").write_bytes(b)
        print(f"{sid} {name}: {len(lines) - 1}줄 {lines[1].split(',')[0]} ~ {lines[-1].split(',')[0]}", flush=True)
        time.sleep(1)
    print("끝", flush=True)


if __name__ == "__main__":
    sys.exit(main())
