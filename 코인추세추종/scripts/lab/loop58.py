"""LOOP.md 58회차: 실제 체결 비용 재기 — 실전 선물 체결(live_binance/trades.csv, 읽기만)을 그 시각의 공개 체결 내역(aggTrades)과 견준다.
공개 시세 API 만 쓴다(키 없음). 사용법: python3 scripts/lab/loop58.py   → data/lab/loop58.json
"""
import csv
import json
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

import common as C

TRADES = Path(__file__).resolve().parents[2] / "live_binance" / "trades.csv"


def get(url):
    try:
        return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "python-urllib"}), timeout=20))
    except Exception:
        return None  # 공개 체결 내역은 최근 2일만 준다 — 그 밖은 1분봉으로 본다


def main():
    rows = [r for r in csv.DictReader(TRADES.open()) if r["구분"] in ("숏 잡기", "숏 갚기") and r["상태"] == "FILLED"]
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": []}
    for r in rows:
        t = datetime.fromisoformat(r["시각"])
        px, qty, fee, usdt = float(r["가격"]), float(r["수량"]), float(r["수수료"]), float(r["USDT"])
        sell = r["구분"] == "숏 잡기"
        a, b = int((t - timedelta(seconds=8)).timestamp() * 1000), int((t + timedelta(seconds=2)).timestamp() * 1000)
        ag = get(f"https://fapi.binance.com/fapi/v1/aggTrades?symbol={r['코인']}USDT&startTime={a}&endTime={b}&limit=1000")
        k = get(f"https://fapi.binance.com/fapi/v1/klines?symbol={r['코인']}USDT&interval=1m&startTime={a - a % 60000}&limit=2")
        ag = [(x["T"], float(x["p"]), float(x["q"]), x["m"]) for x in (ag or [])]
        tick = lambda p: abs(p - px) / px < 2e-5
        hit = [i for i, x in enumerate(ag) if tick(x[1]) and x[3] == sell]  # 매도 시장가는 매수 쪽이 메이커(m = True)
        row = dict(시각=r["시각"], 코인=r["코인"], 구분=r["구분"], 체결가=px, 수량=qty, 금액=usdt, 수수료율=fee / usdt, 받은거래=len(ag))
        if hit and hit[-1] > 0:
            i = hit[-1]
            ref = ag[i - 1][1]
            before = [x[1] for x in ag[:i]][-20:]
            row.update(체결시각=datetime.fromtimestamp(ag[i][0] / 1000).isoformat(timespec="milliseconds"), 기준값=ref, 미끄러짐=(ref - px) / ref * (1 if sell else -1),
                       앞20거래폭=(max(before) - min(before)) / px if before else 0.0)
            print(f"{r['시각'][:19]} {r['코인']} {r['구분']} {qty} @ {px:,.2f} ({usdt:,.2f} USDT) | 수수료율 {fee / usdt * 100:.3f}% | 바로 앞 거래 {ref:,.2f} → 미끄러짐 {row['미끄러짐'] * 1e4:+.2f}bp | 앞 20거래의 폭 {row['앞20거래폭'] * 1e4:.2f}bp | 그 10초의 거래 {len(ag)}건")
        elif k:
            lo, hi = min(float(x[3]) for x in k), max(float(x[2]) for x in k)
            row.update(분봉저가=lo, 분봉고가=hi, 분봉안=lo <= px <= hi, 분봉폭=(hi - lo) / px)
            print(f"{r['시각'][:19]} {r['코인']} {r['구분']} {qty} @ {px:,.2f} ({usdt:,.2f} USDT) | 수수료율 {fee / usdt * 100:.3f}% | 체결 내역 없음(2일 지남) — 그 2분의 값 {lo:,.2f} ~ {hi:,.2f}(폭 {(hi - lo) / px * 1e4:.1f}bp) {'안' if lo <= px <= hi else '밖'}")
        out["rows"].append(row)
    done = [x for x in out["rows"] if "미끄러짐" in x]
    if done:
        w = sum(x["금액"] for x in done)
        out["요약"] = dict(건수=len(done), 가중미끄러짐=sum(x["미끄러짐"] * x["금액"] for x in done) / w, 가중수수료율=sum(x["수수료율"] * x["금액"] for x in done) / w)
        print(f"요약: {len(done)}건 · 금액 가중 미끄러짐 {out['요약']['가중미끄러짐'] * 1e4:+.2f}bp · 수수료율 {out['요약']['가중수수료율'] * 100:.3f}% · 합 {(out['요약']['가중미끄러짐'] + out['요약']['가중수수료율']) * 1e4:.2f}bp (백테스트 가정 10bp)")
    (C.OUT / "loop58.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
