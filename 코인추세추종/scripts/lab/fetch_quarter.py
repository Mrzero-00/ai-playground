"""바이낸스 USDⓈ-M 분기물의 이어 붙인 일봉을 받는다(LOOP.md 44회차 — 롱을 드는 값).
  data/ml/quarter_<코인>.csv   CURRENT_QUARTER 이어 붙인 일봉(date, open, high, low, close)
공개 시세 API 만 쓴다(키 없음). 사용법: python3 scripts/lab/fetch_quarter.py
"""
import csv
import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "data" / "ml"
URL = "https://fapi.binance.com/fapi/v1/continuousKlines?pair={pair}&contractType={ct}&interval=1d&startTime={start}&limit=1500"


def get(url):
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "python-urllib"})
    for i in range(4):
        try:
            return json.load(urllib.request.urlopen(req, timeout=30))
        except Exception:
            time.sleep(3 + 2 * i)
    raise RuntimeError(url)


def day(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%d")


def fetch(pair, ct):
    rows, start = [], 1577836800000
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    while True:
        batch = get(URL.format(pair=pair, ct=ct, start=start))
        if not batch:
            break
        rows += [[day(k[0]), k[1], k[2], k[3], k[4]] for k in batch if day(k[0]) < today]
        start = batch[-1][0] + 1
        if len(batch) < 1500:
            break
        time.sleep(0.5)
    return rows


if __name__ == "__main__":
    for coin in ("BTC", "ETH"):
        rows = fetch(f"{coin}USDT", "CURRENT_QUARTER")
        with (OUT / f"quarter_{coin}.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["date", "open", "high", "low", "close"])
            w.writerows(rows)
        print(f"quarter_{coin}.csv: {len(rows)}줄 {rows[0][0]} ~ {rows[-1][0]}")
