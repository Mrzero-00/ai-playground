"""다른 견적 통화(FDUSD · USDC) 쪽 현물 일봉을 받는다(LOOP.md 111회차). 공개 시세 API, 키 없음.
  data/ml/quote/<심볼>.csv   (date, open, high, low, close, volume, quote_volume)
사용법: python3 scripts/lab/fetch_quote.py
"""
import csv
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "data" / "ml" / "quote"
SYMS = ("FDUSDUSDT", "USDCUSDT", "BTCFDUSD", "ETHFDUSD", "BTCUSDC", "ETHUSDC", "BTCUSDT", "ETHUSDT")


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "python-urllib", "Accept": "application/json"})
    try:
        return json.load(urllib.request.urlopen(req, timeout=30))
    except urllib.error.HTTPError as e:
        return None if e.code == 400 else (_ for _ in ()).throw(e)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    info = get("https://api.binance.com/api/v3/exchangeInfo?symbols=" + urllib.request.quote(json.dumps(list(SYMS), separators=(",", ":"))))
    status = {s["symbol"]: s["status"] for s in (info or {}).get("symbols", [])}
    for sym in SYMS:
        rows, start = [], int(datetime(2023, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
        while True:
            b = get(f"https://api.binance.com/api/v3/klines?symbol={sym}&interval=1d&startTime={start}&limit=1000")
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
        if not rows:
            print(f"{sym}: 자료 없음", flush=True)
            continue
        with (OUT / f"{sym}.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["date", "open", "high", "low", "close", "volume", "quote_volume"])
            w.writerows(rows)
        print(f"{sym}: {len(rows)}줄 {rows[0][0]} ~ {rows[-1][0]} · 상태 {status.get(sym)}", flush=True)
    bt = get("https://api.binance.com/api/v3/ticker/bookTicker?symbols=" + urllib.request.quote(json.dumps(["BTCUSDT", "BTCFDUSD", "BTCUSDC", "ETHUSDT", "ETHFDUSD", "ETHUSDC"], separators=(",", ":"))))
    for x in bt or []:
        bid, ask = float(x["bidPrice"]), float(x["askPrice"])
        print(f"호가 {x['symbol']}: {bid} / {ask} · 폭 {(ask / bid - 1) * 1e4:.2f}bp · 맨 위 수량 {x['bidQty']} / {x['askQty']}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
