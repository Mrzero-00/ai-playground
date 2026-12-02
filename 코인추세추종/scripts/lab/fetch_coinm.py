"""바이낸스 COIN-M(코인 마진) 무기한의 일봉 · 펀딩을 받는다(LOOP.md 79회차). 공개 시세 API, 키 없음.
  data/ml/coinm/perp_<코인>.csv      일봉(date, open, high, low, close, volume)
  data/ml/coinm/funding_<코인>.csv   펀딩(time, rate)
사용법: python3 scripts/lab/fetch_coinm.py
"""
import sys
import time
from datetime import datetime, timezone

import fetch_perps as F

OUT = F.OUT / "coinm"
BASE = "https://dapi.binance.com"
SYMS = {"BTC": "BTCUSD_PERP", "ETH": "ETHUSD_PERP"}
DAY = 86400000


def klines(symbol):
    rows, start = {}, int(datetime(2020, 8, 1, tzinfo=timezone.utc).timestamp() * 1000)
    now = int(time.time() * 1000)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    while start < now:
        end = min(start + 190 * DAY, now)   # COIN-M 일봉은 한 번에 200일까지
        batch = F.get(f"{BASE}/dapi/v1/klines?symbol={symbol}&interval=1d&startTime={start}&endTime={end}&limit=500") or []
        for k in batch:
            d = F.day(k[0])
            if d < today:
                rows[d] = [d, k[1], k[2], k[3], k[4], k[5]]
        start = end + 1
        time.sleep(0.4)
    return [rows[d] for d in sorted(rows)]


def funding(symbol):
    rows, start = [], int(datetime(2020, 8, 1, tzinfo=timezone.utc).timestamp() * 1000)
    while True:
        batch = F.get(f"{BASE}/dapi/v1/fundingRate?symbol={symbol}&startTime={start}&limit=1000")
        if not batch:
            break
        rows += [[datetime.fromtimestamp(b["fundingTime"] / 1000, timezone.utc).isoformat(timespec="seconds"), b["fundingRate"]] for b in batch]
        start = batch[-1]["fundingTime"] + 1
        if len(batch) < 1000:
            break
        time.sleep(0.8)
    return rows


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    keep, F.OUT = F.OUT, OUT
    for coin, sym in SYMS.items():
        k, f = klines(sym), funding(sym)
        F.save(f"perp_{coin}.csv", ["date", "open", "high", "low", "close", "volume"], k)
        F.save(f"funding_{coin}.csv", ["time", "rate"], f)
        print(f"{sym}: 일봉 {len(k)}줄 {k[0][0]} ~ {k[-1][0]} · 펀딩 {len(f)}줄 {f[0][0][:10]} ~ {f[-1][0][:10]}", flush=True)
    F.OUT = keep
    print("끝", flush=True)


if __name__ == "__main__":
    sys.exit(main())
