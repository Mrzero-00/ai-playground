"""스테이블코인 총 공급(달러 연동, DefiLlama 공개 API — 키 없음)을 받는다(LOOP.md 100회차).
  data/ml/stable/total.csv   (date, usd)
사용법: python3 scripts/lab/fetch_stable.py
"""
import csv
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "data" / "ml" / "stable"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request("https://stablecoins.llama.fi/stablecoincharts/all", headers={"User-Agent": "python-urllib", "Accept": "application/json"})
    j = json.load(urllib.request.urlopen(req, timeout=60))
    rows = []
    for r in j:
        v = (r.get("totalCirculatingUSD") or {}).get("peggedUSD")
        if v:
            rows.append([datetime.fromtimestamp(int(r["date"]), timezone.utc).strftime("%Y-%m-%d"), v])
    with (OUT / "total.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "usd"])
        w.writerows(rows)
    print(f"스테이블코인 총 공급 {len(rows)}줄 {rows[0][0]} ~ {rows[-1][0]} · 마지막 {rows[-1][1] / 1e9:.1f}십억 달러", flush=True)


if __name__ == "__main__":
    sys.exit(main())
