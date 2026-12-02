"""LOOP.md 124회차: 자를 재기 — 손실 한도에 닿을 확률이 묶음 길이에 기대는가 · 지나간 길의 잦기와 맞는가.
사용법: python3 scripts/lab/loop124.py   → data/lab/loop124.json
"""
import json
from datetime import datetime

import numpy as np

import common as C
import futkit as FK
import loop113 as L13
import loopkit as K
from loop15 import GRID, NOW
from regime3 import hyst, ztrail

FC, SC = K.COSTS["기본"]
BLOCKS = (1, 5, 20, 60, 120, 250)
YEARS = (1, 3)


def hist_freq(eq, X):
    e = eq.to_numpy()
    out = {}
    for y in YEARS:
        H = 365 * y
        hits = [float((e[s:s + H + 1] / np.maximum.accumulate(e[s:s + H + 1]) - 1).min() <= -X) for s in range(0, len(e) - H)]
        out[y] = float(np.mean(hits))
    return out


def main():
    P = FK.load()
    e = {s: pk[0].ens.fillna(0.0).to_numpy() for s, pk in P.items()}

    def v0(cell):
        return sum(K.sim(pk, FC, SC, short_t=(1 - e[s]) * (hyst(ztrail(pk[0].close, cell[0]).to_numpy(), cell[1], cell[2]) < 0))[0] for s, pk in P.items()) / 2

    now = v0(NOW)
    cells = [v0(c) for c in GRID]
    out = {"made": datetime.now().isoformat(timespec="seconds"), "묶음": {}, "지나간길": {}}
    for b in BLOCKS:
        a = L13.boot_hit(now.pct_change().dropna().to_numpy(), YEARS, n=2000, block=b, seed=113)
        per = [L13.boot_hit(c.pct_change().dropna().to_numpy(), YEARS, n=200, block=b, seed=113 + i) for i, c in enumerate(cells)]
        m = {k: float(np.mean([p[k] for p in per])) for k in per[0]}
        out["묶음"][str(b)] = {"가": a, "나": m}
        print(f"묶음 {b:3d}일 | (가) 지금 값 −50%: 1년 {a['1년 · −50%'] * 100:4.1f}% · 3년 {a['3년 · −50%'] * 100:4.1f}% · −40% 3년 {a['3년 · −40%'] * 100:.0f}% · −60% 3년 {a['3년 · −60%'] * 100:4.1f}% | (나) 36칸 −50%: 1년 {m['1년 · −50%'] * 100:4.1f}% · 3년 {m['3년 · −50%'] * 100:4.1f}% · −40% 3년 {m['3년 · −40%'] * 100:.0f}% · −60% 3년 {m['3년 · −60%'] * 100:4.1f}%", flush=True)
    for X in L13.LIMITS:
        hn = hist_freq(now, X)
        hc = [hist_freq(c, X) for c in cells]
        hm = {y: float(np.mean([h[y] for h in hc])) for y in YEARS}
        out["지나간길"][f"−{int(X * 100)}%"] = {"가": hn, "나": hm, "칸범위": {y: [float(min(h[y] for h in hc)), float(max(h[y] for h in hc))] for y in YEARS}}
        print(f"지나간 길 · 한도 −{int(X * 100)}% | (가) 지금 값: 1년 {hn[1] * 100:.1f}% · 3년 {hn[3] * 100:.1f}% | (나) 36칸 평균: 1년 {hm[1] * 100:.1f}% · 3년 {hm[3] * 100:.1f}%(칸마다 {min(h[3] for h in hc) * 100:.0f} ~ {max(h[3] for h in hc) * 100:.0f}%)", flush=True)
    key = "3년 · −50%"
    v = {b: out["묶음"][str(b)]["나"][key] for b in BLOCKS}
    ok = all(abs(v[b] - v[20]) <= 0.10 for b in (5, 60, 120, 250))
    h = out["지나간길"]["−50%"]["나"][3]
    lo, hi = min(v[b] for b in BLOCKS[1:]), max(v[b] for b in BLOCKS[1:])
    read = ("묶음 길이에 기대지 않는다" if ok else "묶음 길이에 기댄다(" + " · ".join(f"{b}일 {v[b] * 100:.0f}%" for b in BLOCKS) + ")") + " · " + ("다시 뽑기와 지나간 길이 맞는다" if lo <= h <= hi else f"지나간 길의 잦기({h * 100:.0f}%)가 다시 뽑기 범위({lo * 100:.0f} ~ {hi * 100:.0f}%)의 {'위' if h > hi else '아래'}")
    print("읽기((나) · 3년 안 −50%): " + read)
    out["읽기"] = read
    (C.OUT / "loop124.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
