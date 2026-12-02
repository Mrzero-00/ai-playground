"""바이낸스 USDⓈ-M 의 코인 아닌 무기한(TRADIFI_PERPETUAL)을 받는다(LOOP.md 73회차).
  data/ml/tradfi/universe.json        종목 목록(상장일 · 갈래 · 주문 단위)
  data/ml/tradfi/perp_<심볼>.csv      일봉(전부)
  data/ml/tradfi/h1_<심볼>.csv        1시간봉(고정한 여섯)
  data/ml/tradfi/funding_<심볼>.csv   펀딩(고정한 여섯)
공개 시세 API 만 쓴다(키 없음). 이미 받은 것은 건너뛴다.
사용법: python3 scripts/lab/fetch_tradfi.py
"""
import json
import sys
import time
import urllib.parse
from datetime import datetime, timezone

import fetch_perps as F

OUT = F.OUT / "tradfi"
CORE = ("XAUUSDT", "XAGUSDT", "CLUSDT", "SPYUSDT", "QQQUSDT", "IWMUSDT")
COLS = ["time", "open", "high", "low", "close", "volume", "quote_volume", "taker_buy_quote"]


def klines(symbol, interval):
    rows, start = [], 0
    now = datetime.now(timezone.utc)
    cut = now.strftime("%Y-%m-%d") if interval == "1d" else now.strftime("%Y-%m-%dT%H")
    while True:
        batch = F.get(f"{F.BASE}/fapi/v1/klines?symbol={urllib.parse.quote(symbol)}&interval={interval}&startTime={start}&limit=1500")
        if not batch:
            break
        for k in batch:
            ts = datetime.fromtimestamp(k[0] / 1000, timezone.utc)
            key = ts.strftime("%Y-%m-%d") if interval == "1d" else ts.strftime("%Y-%m-%dT%H")
            if key < cut:
                rows.append([ts.strftime("%Y-%m-%d") if interval == "1d" else ts.isoformat(timespec="seconds"), k[1], k[2], k[3], k[4], k[5], k[7], k[10]])
        start = batch[-1][0] + 1
        if len(batch) < 1500:
            break
        time.sleep(0.4)
    return rows


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    info = F.get(f"{F.BASE}/fapi/v1/exchangeInfo")
    uni = {}
    for s in info["symbols"]:
        if s.get("contractType") != "TRADIFI_PERPETUAL":
            continue
        fl = {f["filterType"]: f for f in s.get("filters", [])}
        uni[s["symbol"]] = dict(상장=F.day(s["onboardDate"]), 상태=s.get("status"), 종류=s.get("underlyingType"), 갈래=s.get("underlyingSubType"), 기초=s.get("baseAsset"), 견적=s.get("quoteAsset"),
                                수량단위=fl.get("LOT_SIZE", {}).get("stepSize"), 최소수량=fl.get("LOT_SIZE", {}).get("minQty"), 최소주문=fl.get("MIN_NOTIONAL", {}).get("notional"), 호가단위=fl.get("PRICE_FILTER", {}).get("tickSize"))
    (OUT / "universe.json").write_text(json.dumps(uni, ensure_ascii=False, indent=1))
    print(f"코인 아닌 무기한 {len(uni)}개", flush=True)
    for i, sym in enumerate(sorted(uni)):
        f = OUT / f"perp_{sym}.csv"
        if not f.exists():
            k = klines(sym, "1d")
            if k:
                F.OUT, keep = OUT, F.OUT
                F.save(f.name, ["date"] + COLS[1:], k)
                F.OUT = keep
            time.sleep(0.3)
        if (i + 1) % 50 == 0:
            print(f"일봉 {i + 1}/{len(uni)}", flush=True)
    for sym in CORE:
        if sym not in uni:
            print(f"{sym}: 목록에 없음", flush=True)
            continue
        F.OUT, keep = OUT, F.OUT
        if not (OUT / f"h1_{sym}.csv").exists():
            h = klines(sym, "1h")
            F.save(f"h1_{sym}.csv", COLS, h)
        if not (OUT / f"funding_{sym}.csv").exists():
            fd = F.funding(sym)
            F.save(f"funding_{sym}.csv", ["time", "rate"], fd)
        F.OUT = keep
        print(f"{sym}: 상장 {uni[sym]['상장']} · 1시간봉 · 펀딩 받음", flush=True)
    print("끝", flush=True)


if __name__ == "__main__":
    sys.exit(main())
