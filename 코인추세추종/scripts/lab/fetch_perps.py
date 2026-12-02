"""바이낸스 USDⓈ-M 무기한을 넓게 받는다(LOOP.md 40회차 — 코인 넓히기, 48회차 — 새로 상장된 코인).
  data/ml/perp_<코인>.csv      일봉(fetch_ml.py 와 같은 열)
  data/ml/funding_<코인>.csv   펀딩비(8시간)
  data/ml/perps_universe.json            상장일 2021-06-30 까지(40회차)
  data/ml/perps_universe_<이름>.json     다른 상장일 구간(아래 인자)
고르는 규칙(결과를 보기 전에 고정): 거래소 종목 목록에서 USDT 무기한이고 상장일이 정한 구간 안인 것 전부(지수 상품 BTCDOM · DEFI 는 뺀다). 이미 받은 것은 건너뛴다.
공개 시세 API 만 쓴다(키 없음).
사용법: python3 scripts/lab/fetch_perps.py                         (상장일 ~ 2021-06-30)
        python3 scripts/lab/fetch_perps.py 2021-07-01 2026-08-31 new   (상장일 구간과 이름)
"""
import csv
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "data" / "ml"
BASE = "https://fapi.binance.com"
SKIP = ("BTCDOM", "DEFI")
COLS = ["date", "open", "high", "low", "close", "volume", "quote_volume", "taker_buy_quote"]


def get(url):
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "python-urllib"})
    for i in range(6):
        try:
            return json.load(urllib.request.urlopen(req, timeout=30))
        except urllib.error.HTTPError as e:
            if e.code in (418, 429):
                time.sleep(60 * (i + 1))
            elif e.code == 400:
                return None
            else:
                time.sleep(3 + 2 * i)
        except Exception:
            time.sleep(3 + 2 * i)
    raise RuntimeError(f"받기 실패: {url}")


def day(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%d")


def klines(symbol):
    rows, start = [], 0
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    while True:
        batch = get(f"{BASE}/fapi/v1/klines?symbol={urllib.parse.quote(symbol)}&interval=1d&startTime={start}&limit=1500")
        if not batch:
            break
        rows += [[day(k[0]), k[1], k[2], k[3], k[4], k[5], k[7], k[10]] for k in batch if day(k[0]) < today]
        start = batch[-1][0] + 1
        if len(batch) < 1500:
            break
        time.sleep(0.4)
    return rows


def funding(symbol):
    rows, start = [], 1567296000000  # 2019-09-01
    while True:
        batch = get(f"{BASE}/fapi/v1/fundingRate?symbol={urllib.parse.quote(symbol)}&startTime={start}&limit=1000")
        if not batch:
            break
        rows += [[datetime.fromtimestamp(b["fundingTime"] / 1000, timezone.utc).isoformat(timespec="seconds"), b["fundingRate"]] for b in batch]
        start = batch[-1]["fundingTime"] + 1
        if len(batch) < 1000:
            break
        time.sleep(0.8)  # 펀딩 내역은 5분에 500번 한도
    return rows


def save(name, header, rows):
    with (OUT / name).open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def main():
    lo, hi, tag = (sys.argv[1], sys.argv[2], sys.argv[3]) if len(sys.argv) >= 4 else ("2019-01-01", "2021-06-30", "")
    info = get(f"{BASE}/fapi/v1/exchangeInfo")
    uni = {}
    for s in info["symbols"]:
        if s.get("contractType") != "PERPETUAL" or s.get("quoteAsset") != "USDT" or not s["symbol"].endswith("USDT"):
            continue
        coin = s["symbol"][:-4]
        if coin in SKIP or not (lo <= day(s["onboardDate"]) <= hi):
            continue
        uni[coin] = dict(symbol=s["symbol"], 상장=day(s["onboardDate"]), 상태=s.get("status"), 종류=s.get("underlyingType"), 갈래=s.get("underlyingSubType"))
    (OUT / (f"perps_universe_{tag}.json" if tag else "perps_universe.json")).write_text(json.dumps(uni, ensure_ascii=False, indent=1))
    print(f"고른 종목 {len(uni)}개", flush=True)
    for i, (coin, u) in enumerate(sorted(uni.items())):
        if (OUT / f"perp_{coin}.csv").exists() and (OUT / f"funding_{coin}.csv").exists():
            continue
        k = klines(u["symbol"])
        f = funding(u["symbol"])
        if not k or not f:
            print(f"{coin}: 자료 없음(건너뜀)", flush=True)
            continue
        save(f"perp_{coin}.csv", COLS, k)
        save(f"funding_{coin}.csv", ["time", "rate"], f)
        print(f"[{i + 1}/{len(uni)}] {coin}: 일봉 {len(k)}줄 {k[0][0]} ~ {k[-1][0]} · 펀딩 {len(f)}줄 · {u['상태']}", flush=True)
        time.sleep(0.5)
    print("끝", flush=True)


if __name__ == "__main__":
    sys.exit(main())
