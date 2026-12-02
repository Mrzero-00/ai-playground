"""LOOP.md 66회차: 지금 봇 V0 과 덧붙임(숏 손절 5% · 변동성 줄이기 · 달마다 반반 · 실제에 가까운 비용)을 얹은 꼴의 기대의 폭 — 16회차 방식.
사용법: python3 scripts/lab/loop66.py   → data/lab/loop66.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loop16 as L16
import loopkit as K
from loop35 import kpath
from loop65 import blend

BASE, REAL = (0.0010, 0.0015), (0.0005, 0.0010)


def sleeves(P, cost, sl=None, vol=False):
    out = {}
    for s, p in P.items():
        d = p[0]
        e = d.ens.fillna(0.0).to_numpy()
        k = kpath(d, 0.6, 30, kmax=1.0) if vol else 1.0
        out[s] = K.sim(p, cost[0], cost[1], sl=sl, spot_t=k * e, short_t=k * (1 - e) * (d.g.to_numpy() < 0))[0]
    return out


def monthly(sl, cost):
    R = pd.DataFrame({s: e.pct_change().fillna(0.0) for s, e in sl.items()})[["BTC", "ETH"]]
    eq, _ = blend(R, lambda t: np.array([0.5, 0.5]), cost)
    return {"a": eq, "b": eq}


def main():
    P = K.load()
    V = {"V0 지금 봇": sleeves(P, BASE), "둘 다(손절 + 변동성)": sleeves(P, BASE, 0.05, True), "모두(+ 달마다 반반)": monthly(sleeves(P, BASE, 0.05, True), 0.0015),
         "모두 + 실제에 가까운 비용": monthly(sleeves(P, REAL, 0.05, True), 0.0010)}
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    for name, sl in V.items():
        port = sum(sl.values()) / len(sl)
        ev = K.evaluate(port)
        mdd, uw = L16.under_water(port)
        row = dict(전체=ev["전체"], 낙폭=mdd, 회복까지=uw, 구간={}, 부트=L16.boot(sl, pd.Timestamp("2022-01-01")))
        line = f"{name:22s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} · 낙폭 {mdd * 100:.0f}%(회복까지 {uw}일)"
        for H, lab in ((365, "1년"), (730, "2년"), (1095, "3년")):
            s = L16.summ(L16.roll(sl, H))
            row["구간"][lab] = s
            line += f" | {lab}: 가운데 {(s['가운데'] - 1) * 100:+.0f}% · 손실 {s['손실 비율'] * 100:.0f}% · 가장 나쁨 {(s['가장 나쁨'] - 1) * 100:+.0f}% · 아래 10% {(s['아래 10%'] - 1) * 100:+.0f}%"
        b = row["부트"]
        line += f" | 2022 ~ 표본 3년: 가운데 {b['3년 뒤 평가액']['가운데']:.2f}배 · 아래 5% {b['3년 뒤 평가액']['아래 5%']:.2f}배 · 손실 {b['3년 뒤 평가액']['손실 비율'] * 100:.0f}% · 낙폭 가운데 {b['3년 최대 낙폭']['가운데'] * 100:.0f}% · 나쁜 쪽 10% {b['3년 최대 낙폭']['나쁜 쪽 10%'] * 100:.0f}%"
        out["rows"][name] = row
        print(line, flush=True)
    (C.OUT / "loop66.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
