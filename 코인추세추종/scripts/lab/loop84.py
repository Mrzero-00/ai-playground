"""LOOP.md 84회차: 굳은 덧붙임 넷(셋으로 나눠 판단 · 변동성 줄이기 · 달마다 반반 · 숏 손절 5%)을 함께 — 세 바탕에서 하나씩 빼 보기.
사용법: python3 scripts/lab/loop84.py   → data/lab/loop84.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loop19 as L19
import loop65 as L65
import loop82 as L82
import loop83 as L83
import loopkit as K
from loop35 import kpath

T0 = L19.T0
TR = (0, 8, 16)
BASES = {"A 숏 없음": (False, False), "B ETH 만 숏": (False, True), "C 둘 다(지금)": (True, True)}


def main():
    fc, sc = K.COSTS["기본"]
    m1 = {s: K.spot1m(s) for s in ("BTC", "ETH")}
    grid = pd.date_range(pd.Timestamp(T0), pd.Timestamp(K.END) + pd.Timedelta(days=1), freq="4h")
    S = {}        # (코인, 시각, 숏, 변동성, 손절) → 4시간 눈금 곡선
    for h in TR:
        for s in ("BTC", "ETH"):
            p = L19.build(s, h, m1[s])
            d = p[0]
            e = d.ens.fillna(0.0).to_numpy()
            bear = d.g.to_numpy() < 0
            for vol in (False, True):
                k = kpath(d, 0.60, 30, kmax=1.0) if vol else np.ones(len(d))
                for short, sl in ((False, False), (True, False), (True, True)):
                    eq = K.sim(p, fc, sc, start=T0, spot_t=k * e, short_t=k * (1 - e) * bear if short else np.zeros(len(d)), sl=0.05 if sl else None)[0]
                    eq.index = eq.index + pd.Timedelta(days=1, hours=h)
                    S[s, h, short, vol, sl] = eq.reindex(grid, method="ffill").fillna(1.0)
        print(f"{h}시 끝", flush=True)

    def port(base, tr, vol, rebal, sl):
        hs = TR if tr else (0,)
        coin = {}
        for s, short in zip(("BTC", "ETH"), BASES[base]):
            coin[s] = sum(S[s, h, short, vol, sl and short] for h in hs) / len(hs)
        if not rebal:
            return (coin["BTC"] + coin["ETH"]) / 2
        D = pd.DataFrame({s: c.resample("1D").last() for s, c in coin.items()}).dropna()
        R = D.pct_change().fillna(0.0)
        return L65.blend(R, lambda t: np.array([0.5, 0.5]), 0.0015)[0]

    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}, "읽기": {}}
    for base, (sb, se) in BASES.items():
        has_short = sb or se
        lines = [("덧붙임 없음(0시 하나)", dict(tr=False, vol=False, rebal=False, sl=False)), ("넷 모두" if has_short else "셋 모두", dict(tr=True, vol=True, rebal=True, sl=True)),
                 ("− 나눠 판단", dict(tr=False, vol=True, rebal=True, sl=True)), ("− 변동성 줄이기", dict(tr=True, vol=False, rebal=True, sl=True)), ("− 달마다 반반", dict(tr=True, vol=True, rebal=False, sl=True))]
        if has_short:
            lines.append(("− 숏 손절", dict(tr=True, vol=True, rebal=True, sl=False)))
        # 진단(읽기를 바꾸지 않는다): 하나만 얹은 줄
        solo = [("나눠 판단만", dict(tr=True, vol=False, rebal=False, sl=False)), ("변동성 줄이기만", dict(tr=False, vol=True, rebal=False, sl=False)), ("달마다 반반만", dict(tr=False, vol=False, rebal=True, sl=False))]
        if has_short:
            solo.append(("숏 손절만", dict(tr=False, vol=False, rebal=False, sl=True)))
        rows = {}
        for name, kw in lines:
            eq = port(base, **kw)
            st = L82.stat(eq)
            st["나쁜1년"] = L83.worst1y(eq)
            rows[name] = st
            print(f"{base:12s} {name:18s} | {st['배']:5.1f}배 · 주 샤프 {st['샤프']:.3f} (찾는 {st['찾는']:.2f} · 확인 {st['확인']:.2f}) · 낙폭 {st['낙폭'] * 100:.0f}% · 가장 나쁜 1년 {st['나쁜1년'] * 100:.0f}% · 확인 {st['확인배']:.2f}배", flush=True)
        for name, kw in solo:
            eq = port(base, **kw)
            st = L82.stat(eq)
            st["나쁜1년"] = L83.worst1y(eq)
            rows[name] = st
            print(f"{base:12s} ({name:10s})     | {st['배']:5.1f}배 · 주 샤프 {st['샤프']:.3f} (찾는 {st['찾는']:.2f} · 확인 {st['확인']:.2f}) · 낙폭 {st['낙폭'] * 100:.0f}% · 가장 나쁜 1년 {st['나쁜1년'] * 100:.0f}%", flush=True)
        full = rows[lines[1][0]]
        read = {n: ("보탠다" if full["샤프"] > rows[n]["샤프"] else "겹친다") + f"(샤프 {full['샤프'] - rows[n]['샤프']:+.3f} · 낙폭 {(full['낙폭'] - rows[n]['낙폭']) * 100:+.0f}%p)" for n, _ in lines[2:]}
        print(f"   읽기 {base}: " + " · ".join(f"{n[2:]} {v}" for n, v in read.items()))
        out["rows"][base] = rows
        out["읽기"][base] = read
    (C.OUT / "loop84.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
