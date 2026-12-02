"""바이낸스 현물 WBETHETH · WBETHUSDT 일봉을 받는다(LOOP.md 108회차). 공개 시세 API, 키 없음.
  data/ml/wbeth/WBETHETH.csv · WBETHUSDT.csv   (date, open, high, low, close, volume, quote_volume)
사용법: python3 scripts/lab/fetch_wbeth.py
"""
import csv
import json
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "data" / "ml" / "wbeth"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for sym in ("WBETHETH", "WBETHUSDT"):
        rows, start = [], 0
        while True:
            req = urllib.request.Request(f"https://api.binance.com/api/v3/klines?symbol={sym}&interval=1d&startTime={start}&limit=1000", headers={"User-Agent": "python-urllib"})
            b = json.load(urllib.request.urlopen(req, timeout=30))
            if not b:
                break
            for k in b:
                d = datetime.fromtimestamp(k[0] / 1000, timezone.utc).strftime("%Y-%m-%d")
                if d < today:
                    rows.append([d, k[1], k[2], k[3], k[4], k[5], k[7]])
            start = b[-1][0] + 1
            if len(b) < 1000:
                break
            time.sleep(0.4)
        with (OUT / f"{sym}.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["date", "open", "high", "low", "close", "volume", "quote_volume"])
            w.writerows(rows)
        print(f"{sym}: {len(rows)}줄 {rows[0][0]} ~ {rows[-1][0]}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
