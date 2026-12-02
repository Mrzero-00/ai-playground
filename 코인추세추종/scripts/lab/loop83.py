"""LOOP.md 83회차: 나눠 판단하기 — 조각 수(둘 · 셋 · 여섯)와 주문 단위(코인 몫 700 USDT).
사용법: python3 scripts/lab/loop83.py   → data/lab/loop83.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loop19 as L19
import loop82 as L82
import loopkit as K
from loop17 import RULE

T0, T1 = L19.T0, "2024-01-01"
SETS = {1: [(h,) for h in L19.HOURS], 2: [(0, 12), (4, 16), (8, 20)], 3: [(0, 8, 16), (4, 12, 20)], 6: [L19.HOURS]}
SLEEVE = 700.0


def worst1y(eq):
    w = eq.resample("W-MON").last().dropna()
    return float((w.shift(-52) / w - 1).dropna().min())


def main():
    fc, sc = K.COSTS["기본"]
    m1 = {s: K.spot1m(s) for s in ("BTC", "ETH")}
    gridA = pd.date_range(pd.Timestamp(T0), pd.Timestamp(K.END) + pd.Timedelta(days=1), freq="4h")
    gridB = pd.date_range(pd.Timestamp(T1), pd.Timestamp(K.END) + pd.Timedelta(days=1), freq="4h")
    out = {"made": datetime.now().isoformat(timespec="seconds"), "A": {}, "B": {}}
    A = {"현물 봇": {}, "V0": {}}
    B = {n: {} for n in (None, 1, 2, 3, 6)}          # 주문 단위: 조각 수 → 시각 → 곡선(코인 둘 평균)

    def on_grid(eq, h, grid):
        eq = eq.copy()
        eq.index = eq.index + pd.Timedelta(days=1, hours=h)
        return eq.reindex(grid, method="ffill").fillna(1.0)

    for h in L19.HOURS:
        packs = {s: L19.build(s, h, m1[s]) for s in ("BTC", "ETH")}
        for bn in A:
            eqs = [on_grid(K.sim(p, fc, sc, start=T0, **(dict(short_t=np.zeros(len(p[0]))) if bn == "현물 봇" else {}))[0], h, gridA) for p in packs.values()]
            A[bn][h] = sum(eqs) / 2
        for n in B:
            eqs = [on_grid(K.sim(p, fc, sc, start=T1, lot=None if n is None else (SLEEVE / n,) + RULE[s])[0], h, gridB) for s, p in packs.items()]
            B[n][h] = sum(eqs) / 2
        print(f"{h}시 끝", flush=True)

    for bn, cs in A.items():
        out["A"][bn] = {}
        for n, sets in SETS.items():
            rows = []
            for hs in sets:
                eq = sum(cs[h] for h in hs) / len(hs)
                s = L82.stat(eq)
                s["나쁜1년"] = worst1y(eq)
                rows.append((hs, s))
            avg = {k: float(np.mean([r[1][k] for r in rows])) for k in rows[0][1]}
            zero = next(r[1] for r in rows if 0 in r[0])
            rng = (min(r[1]["샤프"] for r in rows), max(r[1]["샤프"] for r in rows))
            out["A"][bn][str(n)] = dict(평균=avg, 영시묶음=zero, 묶음={"·".join(map(str, hs)): s for hs, s in rows})
            print(f"A [{bn}] 조각 {n} ({len(sets)}묶음) 평균 | {avg['배']:5.1f}배 · 주 샤프 {avg['샤프']:.3f}({rng[0]:.2f} ~ {rng[1]:.2f}) · 찾는 {avg['찾는']:.2f} · 확인 {avg['확인']:.2f} · 낙폭 {avg['낙폭'] * 100:.0f}% · 가장 나쁜 1년 {avg['나쁜1년'] * 100:.0f}%"
                  f" | 0시가 든 묶음: {zero['배']:5.1f}배 · {zero['샤프']:.3f} · 확인 {zero['확인']:.2f} · 낙폭 {zero['낙폭'] * 100:.0f}% · 나쁜 1년 {zero['나쁜1년'] * 100:.0f}%", flush=True)
    reads = {}
    for bn in A:
        a = out["A"][bn]
        six = a["6"]["평균"]
        reads[bn] = {f"{n}이면 된다": bool(a[str(n)]["평균"]["샤프"] >= six["샤프"] - 0.01 and a[str(n)]["평균"]["나쁜1년"] >= six["나쁜1년"] - 0.02) for n in (2, 3)}
    for n, hs in ((1, (0,)), (2, (0, 12)), (3, (0, 8, 16)), (6, L19.HOURS)):
        free = sum(B[None][h] for h in hs) / len(hs)
        lot = sum(B[n][h] for h in hs) / len(hs)
        sf, sl = L82.stat(free), L82.stat(lot)
        ratio = float(lot.iloc[-1] / free.iloc[-1])
        out["B"][str(n)] = dict(제한없음=sf, 주문단위=sl, 비=ratio, 조각USDT=SLEEVE / n)
        print(f"B [V0, 2024 ~] 조각 {n} (조각마다 {SLEEVE / n:.0f} USDT) | 제한 없음 {sf['배']:.2f}배 · 주 샤프 {sf['샤프']:.2f} · 낙폭 {sf['낙폭'] * 100:.0f}% | 주문 단위 {sl['배']:.2f}배 · {sl['샤프']:.2f} · {sl['낙폭'] * 100:.0f}% → 제한 없는 값의 {ratio * 100:.0f}%", flush=True)
    okn = [n for n in (1, 2, 3, 6) if out["B"][str(n)]["비"] >= 0.97]
    print(f"읽기: ① {reads} ② 지금 예산(코인 몫 {SLEEVE:.0f} USDT)에서 97% 넘는 조각 수 {okn}")
    out["읽기"] = dict(조각수=reads, 예산에서되는조각=okn)
    (C.OUT / "loop83.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
