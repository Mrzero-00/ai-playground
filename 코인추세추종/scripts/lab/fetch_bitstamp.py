"""비트스탬프 공개 OHLC API 로 BTCUSD 일봉을 받는다(LOOP.md 76회차 — 2020 이전 자료). 키 없음.
  data/ml/old/bitstamp_BTC.csv   (date, open, high, low, close, volume) 2011 ~ 2020-01
사용법: python3 scripts/lab/fetch_bitstamp.py
"""
import csv
import json
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "data" / "ml" / "old"
END = int(datetime(2020, 1, 10, tzinfo=timezone.utc).timestamp())


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "python-urllib", "Accept": "application/json"})
    for i in range(5):
        try:
            return json.load(urllib.request.urlopen(req, timeout=30))
        except Exception:
            time.sleep(3 + 2 * i)
    raise RuntimeError(f"받기 실패: {url}")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    start, rows = int(datetime(2011, 8, 1, tzinfo=timezone.utc).timestamp()), {}
    while start < END:
        o = get(f"https://www.bitstamp.net/api/v2/ohlc/btcusd/?step=86400&limit=1000&start={start}")["data"]["ohlc"]
        if not o:
            break
        for r in o:
            ts = int(r["timestamp"])
            if ts < END:
                rows[datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")] = [r["open"], r["high"], r["low"], r["close"], r["volume"]]
        nxt = int(o[-1]["timestamp"]) + 86400
        if nxt <= start:
            break
        start = nxt
        time.sleep(1)
    with (OUT / "bitstamp_BTC.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "open", "high", "low", "close", "volume"])
        for d in sorted(rows):
            w.writerow([d] + rows[d])
    ds = sorted(rows)
    print(f"BTCUSD 일봉 {len(ds)}줄 {ds[0]} ~ {ds[-1]}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
