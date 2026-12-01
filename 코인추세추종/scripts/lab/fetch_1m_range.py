"""바이낸스 현물 1분봉을 정한 구간만 받는다(이어 받기). → data/ml/spot1m_<코인>_<시작 해>.csv (time UTC, open, high, low, close, volume)
사용법: python3 scripts/lab/fetch_1m_range.py BTC 2020-01-01 2022-01-01   (끝 날짜는 포함하지 않는다)
"""
import csv, json, sys, time, urllib.request
from datetime import datetime, timezone

from common import ML


def ms(s):
    return int(datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000)


def get(url):
    for i in range(5):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"Accept": "application/json"}), timeout=30))
        except Exception as e:
            if i == 4:
                raise
            print("다시 시도", e, flush=True)
            time.sleep(5 * (i + 1))


def fetch(sym, start, end):
    path = ML / f"spot1m_{sym}_{start[:4]}.csv"
    since, stop, n = ms(start), ms(end), 0
    if path.exists():
        lines = path.read_text().splitlines(keepends=True)
        if lines and (not lines[-1].endswith("\n") or len(lines[-1].split(",")) != 6):
            lines = lines[:-1]
            path.write_text("".join(lines))
        if len(lines) > 1:
            since = int(datetime.strptime(lines[-1].split(",")[0], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc).timestamp() * 1000) + 60_000
    new = not path.exists()
    with path.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", "open", "high", "low", "close", "volume"])
        while since < stop:
            ks = [k for k in get(f"https://api.binance.com/api/v3/klines?symbol={sym}USDT&interval=1m&startTime={since}&endTime={stop - 1}&limit=1000") if k[0] < stop]
            if not ks:
                break
            for k in ks:
                w.writerow([datetime.fromtimestamp(k[0] / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M"), k[1], k[2], k[3], k[4], k[5]])
            n += len(ks)
            since = ks[-1][0] + 60_000
            time.sleep(0.1)
    print(sym, "끝", n, "봉 더함", flush=True)


if __name__ == "__main__":
    fetch(sys.argv[1], sys.argv[2], sys.argv[3])
