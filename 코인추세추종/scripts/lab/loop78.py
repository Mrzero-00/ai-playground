"""LOOP.md 78회차: 숏 없는 꼴 · ETH 만 숏 · 둘 다(지금 봇) 세 바탕에 변동성 줄이기 · 달마다 반반을 얹은 선택지 표.
사용법: python3 scripts/lab/loop78.py   → data/lab/loop78.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop65 as L65
import loopkit as K
from loop15 import GRID, NOW
from loop35 import kpath
from regime3 import hyst, ztrail

FC, SC = K.COSTS["기본"]
BASES = {"A 숏 없음": (False, False), "B ETH 만 숏": (False, True), "C 둘 다(지금)": (True, True)}
ADDS = {"덧붙임 없음": (False, False), "변동성 줄이기": (True, False), "달마다 반반": (False, True), "둘 다": (True, True)}


def sleeve(pk, cell, vol):
    d = pk[0]
    e = d.ens.fillna(0.0).to_numpy()
    bear = (hyst(ztrail(d.close, cell[0]).to_numpy(), cell[1], cell[2]) < 0) if cell else np.zeros(len(d), bool)
    k = kpath(d, 0.60, 30, kmax=1.0) if vol else np.ones(len(d))
    return K.sim(pk, FC, SC, spot_t=k * e, short_t=k * (1 - e) * bear)[0]


def port(b, e, rebal):
    if not rebal:
        return (b + e) / 2
    R = pd.DataFrame({"BTC": b.pct_change().fillna(0.0), "ETH": e.pct_change().fillna(0.0)})
    return L65.blend(R, lambda t: np.array([0.5, 0.5]), 0.0015)[0]


def year1(eq):
    r = (eq.shift(-365) / eq - 1).dropna()
    return dict(가운데=float(r.median()), 손실=float((r < 0).mean()), 나쁨=float(r.min()))


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}, "가운데": {}}
    S = {}
    for sym, pk in P.items():
        for vol in (False, True):
            S[sym, None, vol] = sleeve(pk, None, vol)
            for c in GRID:
                S[sym, c, vol] = sleeve(pk, c, vol)
        print(f"{sym} 몫 계산 끝", flush=True)
    ref = None
    for bn, (sb, se) in BASES.items():
        for an, (vol, rebal) in ADDS.items():
            def eqf(c):
                return port(S["BTC", c if sb else None, vol], S["ETH", c if se else None, vol], rebal)
            eq = eqf(NOW)
            ev, y1 = K.evaluate(eq), year1(eq)
            row = dict(평가={sp: {k: ev[sp][k] for k in ("배", "샤프", "MDD")} for sp in ("전체", "찾는 기간", "확인 기간")}, 한해=y1, 해=ev["해"])
            line = (f"{bn:12s} + {an:8s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}%"
                    f" | 1년: 가운데 {y1['가운데'] * 100:+.0f}% · 손실 {y1['손실'] * 100:.0f}% · 가장 나쁨 {y1['나쁨'] * 100:.0f}%")
            if sb or se:
                evs = [K.evaluate(eqf(c)) for c in GRID]
                y1s = [year1(eqf(c)) for c in GRID]
                med = {sp: dict(배=float(np.median([x[sp]["배"] for x in evs])), 샤프=float(np.median([x[sp]["샤프"] for x in evs])), MDD=float(np.median([x[sp]["MDD"] for x in evs]))) for sp in ("전체", "찾는 기간", "확인 기간")}
                med["한해손실"] = float(np.median([y["손실"] for y in y1s]))
                row["가운데"] = med
                line += f" | 36칸 가운데: 전체 {med['전체']['배']:5.1f}배 {med['전체']['샤프']:.2f} {med['전체']['MDD'] * 100:.0f}% · 찾는 {med['찾는 기간']['샤프']:.2f} · 확인 {med['확인 기간']['배']:.2f}배 {med['확인 기간']['샤프']:.2f} · 1년 손실 {med['한해손실'] * 100:.0f}%"
            print(line, flush=True)
            out["rows"][f"{bn} + {an}"] = row
    a, c = out["rows"]["A 숏 없음 + 둘 다"]["평가"], out["rows"]["C 둘 다(지금) + 덧붙임 없음"]["가운데"]
    conds = dict(전체샤프=a["전체"]["샤프"] > c["전체"]["샤프"], 낙폭=a["전체"]["MDD"] > c["전체"]["MDD"], 확인샤프=a["확인 기간"]["샤프"] >= c["확인 기간"]["샤프"])
    reading = "값을 흔들어도 버티는 쪽은 숏 없는 꼴 + 덧붙임" if all(conds.values()) else "숏 없는 꼴은 2024 뒤를 놓친다"
    print(f"읽기: A + 덧붙임 둘(전체 샤프 {a['전체']['샤프']:.2f} · 낙폭 {a['전체']['MDD'] * 100:.0f}% · 확인 샤프 {a['확인 기간']['샤프']:.2f}) 대 C 의 36칸 가운데({c['전체']['샤프']:.2f} · {c['전체']['MDD'] * 100:.0f}% · {c['확인 기간']['샤프']:.2f}) → {conds} → {reading}")
    out.update(조건={k: bool(v) for k, v in conds.items()}, 읽기=reading)
    (C.OUT / "loop78.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
