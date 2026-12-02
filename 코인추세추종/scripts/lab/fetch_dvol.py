"""Deribit 내재 변동성 지수(DVOL) 일봉을 받는다(LOOP.md 102회차). 공개 API, 키 없음.
  data/ml/dvol/dvol_<코인>.csv   (date, open, high, low, close)
사용법: python3 scripts/lab/fetch_dvol.py
"""
import csv
import json
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "data" / "ml" / "dvol"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "python-urllib", "Accept": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=60))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    start = int(datetime(2020, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
    for cur in ("BTC", "ETH"):
        end, rows = int(time.time() * 1000), {}
        for _ in range(20):
            r = get(f"https://www.deribit.com/api/v2/public/get_volatility_index_data?currency={cur}&start_timestamp={start}&end_timestamp={end}&resolution=1D")["result"]
            for ts, o, h, l, c in r["data"]:
                rows[datetime.fromtimestamp(ts / 1000, timezone.utc).strftime("%Y-%m-%d")] = [o, h, l, c]
            if not r.get("continuation") or not r["data"]:
                break
            end = r["continuation"]
            time.sleep(0.5)
        with (OUT / f"dvol_{cur}.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["date", "open", "high", "low", "close"])
            for d in sorted(rows):
                w.writerow([d] + rows[d])
        ds = sorted(rows)
        print(f"{cur} DVOL {len(ds)}줄 {ds[0]} ~ {ds[-1]}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
