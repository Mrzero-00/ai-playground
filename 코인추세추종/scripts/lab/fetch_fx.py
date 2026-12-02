"""달러/원 일별 환율을 FRED 공개 CSV 로 받는다(LOOP.md 117회차). 키 없음.
  data/ml/fx/DEXKOUS.csv   (observation_date, 값)
사용법: python3 scripts/lab/fetch_fx.py
"""
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "data" / "ml" / "fx"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXKOUS", headers={"User-Agent": "python-urllib"})
    b = urllib.request.urlopen(req, timeout=60).read()
    lines = b.decode("utf-8").strip().splitlines()
    assert lines and lines[0].startswith("observation_date"), lines[:1]
    (OUT / "DEXKOUS.csv").write_bytes(b)
    print(f"DEXKOUS 달러/원: {len(lines) - 1}줄 {lines[1].split(',')[0]} ~ {lines[-1].split(',')[0]} · 끝값 {lines[-1].split(',')[1]}")


if __name__ == "__main__":
    main()
