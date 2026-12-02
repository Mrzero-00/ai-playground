"""LOOP.md 50회차: 선물만 F1 을 실제 주문 단위 · 최소 주문 금액으로 — 예산에 따라 제한 없는 값의 몇 % 인가(2024-01-01 새로 시작).
사용법: python3 scripts/lab/loop50.py   → data/lab/loop50.json
"""
import json
from datetime import datetime

import common as C
import futkit as FK
import loopkit as K

START = "2024-01-01"
RULES = {"BTC": (0.001, 0.001, 50.0), "ETH": (0.001, 0.001, 20.0)}  # 수량 단위, 최소 수량, 최소 금액(USDT) — 2026-12-02 공개 규칙
BUDGETS = (150, 300, 500, 1000, 3000)


def main():
    P = FK.load()
    fc = K.COSTS["기본"][0]
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    for k in (1.0, 1.5):
        free = {s: FK.simf(p, k * FK.target(p[0], 1.0, 1.0), fc, start=START) for s, p in P.items()}
        fe = {s: float(r[0].iloc[-1]) for s, r in free.items()}
        fp = sum(fe.values()) / 2
        print(f"== 배수 k {k:g} · 제한 없음: 묶음 {fp:.2f}배 (BTC {fe['BTC']:.2f} · ETH {fe['ETH']:.2f})")
        for b in BUDGETS:
            row = {}
            for s, p in P.items():
                st, mn, mnot = RULES[s]
                eq, cnt, _ = FK.simf(p, k * FK.target(p[0], 1.0, 1.0), fc, start=START, lot=(b / 2, st, mn, mnot))
                n = max(1, cnt.get("목표날", 0))
                row[s] = dict(배=float(eq.iloc[-1]), 비율=float(eq.iloc[-1] / fe[s]), 크기비=float(cnt.get("크기비합", 0.0) / n), 빈날=float(cnt.get("빈날", 0) / n), 거래=int(cnt["거래"]))
            port = (row["BTC"]["배"] + row["ETH"]["배"]) / 2
            row["묶음"] = dict(배=port, 비율=port / fp)
            out["rows"][f"k{k:g}|{b}"] = row
            print(f"예산 {b:5d} | 묶음 {port:.2f}배(제한 없는 값의 {port / fp * 100:.0f}%) | " + " | ".join(f"{s} {row[s]['배']:.2f}배({row[s]['비율'] * 100:.0f}%) 잡힌 크기 {row[s]['크기비'] * 100:.0f}% 빈 날 {row[s]['빈날'] * 100:.0f}%" for s in ("BTC", "ETH")), flush=True)
    (C.OUT / "loop50.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
