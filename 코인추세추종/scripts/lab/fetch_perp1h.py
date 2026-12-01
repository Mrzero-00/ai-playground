"""바이낸스 USDT 무기한 1시간봉 이어 받기 → data/ml/perp1h_<코인>.csv (time UTC 봉 시작, open, high, low, close, volume). 마감된 봉만.
사용법: python3 scripts/lab/fetch_perp1h.py BTC ETH
"""
import csv, json, sys, time, urllib.request
from datetime import datetime, timezone

from common import ML

HOUR = 3_600_000


def get(url):
    for i in range(5):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"Accept": "application/json"}), timeout=30))
        except Exception as e:
            if i == 4:
                raise
            print("다시 시도", e, flush=True)
            time.sleep(5 * (i + 1))


def fetch(sym):
    path = ML / f"perp1h_{sym}.csv"
    last = path.read_text().splitlines()[-1].split(",")[0]
    since = int(datetime.strptime(last, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc).timestamp() * 1000) + HOUR
    now, n = int(time.time() * 1000), 0
    with path.open("a", newline="") as f:
        w = csv.writer(f)
        while since < now - HOUR:
            ks = [k for k in get(f"https://fapi.binance.com/fapi/v1/klines?symbol={sym}USDT&interval=1h&startTime={since}&limit=1000") if k[6] < now]
            if not ks:
                break
            for k in ks:
                w.writerow([datetime.fromtimestamp(k[0] / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M"), k[1], k[2], k[3], k[4], k[5]])
            n += len(ks)
            since = ks[-1][0] + HOUR
            time.sleep(0.2)
    print(sym, "끝", n, "봉 더함", flush=True)


if __name__ == "__main__":
    for s in sys.argv[1:] or ["BTC", "ETH"]:
        fetch(s)
