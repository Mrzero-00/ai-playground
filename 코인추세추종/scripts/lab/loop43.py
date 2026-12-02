"""LOOP.md 43회차: 판별기 36칸마다 F1 꼴(선물만) · 지금 봇 꼴(현물 + 숏)의 해마다 수익 — 가운데 값 · 폭. 판정 없음(한 장 정리에 넣을 숫자).
사용법: python3 scripts/lab/loop43.py   → data/lab/loop43.json
"""
import json
from datetime import datetime

import numpy as np

import common as C
import futkit as FK
import loopkit as K
from loop15 import GRID
from regime3 import hyst, ztrail

YEARS = [str(y) for y in range(2020, 2027)]


def f1(P, bears):
    fc = K.COSTS["기본"][0]
    eqs = []
    for s, p in P.items():
        e = p[0].ens.fillna(0.0).to_numpy()
        eqs.append(FK.simf(p, e - np.where(bears[s], 1 - e, 0.0), fc)[0])
    return K.evaluate(sum(eqs) / len(eqs))


def v0(P, bears):
    fc, sc = K.COSTS["기본"]
    eqs = []
    for s, p in P.items():
        e = p[0].ens.fillna(0.0).to_numpy()
        eqs.append(K.sim(p, fc, sc, short_t=np.where(bears[s], 1 - e, 0.0))[0])
    return K.evaluate(sum(eqs) / len(eqs))


def line(name, ev):
    print(f"{name:22s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} | 해 " + " ".join(f"{ev['해'][y] * 100:+5.0f}" for y in YEARS), flush=True)


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    now = {s: p[0].g.to_numpy() < 0 for s, p in P.items()}
    none = {s: np.zeros(len(p[0]), bool) for s, p in P.items()}
    base = {"F1 지금 값": f1(P, now), "롱만 선물(숏 없음)": f1(P, none), "지금 봇 지금 값": v0(P, now), "현물 봇(숏 없음)": v0(P, none)}
    for n, ev in base.items():
        line(n, ev)
    out["기준"] = base
    rows = {"F1 꼴": [], "지금 봇 꼴": []}
    for (w, a, b) in GRID:
        bears = {s: hyst(ztrail(p[0].close, w).to_numpy(), a, b) < 0 for s, p in P.items()}
        rows["F1 꼴"].append(f1(P, bears))
        rows["지금 봇 꼴"].append(v0(P, bears))
    out["36칸"] = {}
    for n, evs in rows.items():
        med = {y: float(np.median([e["해"][y] for e in evs])) for y in YEARS}
        lo = {y: float(min(e["해"][y] for e in evs)) for y in YEARS}
        hi = {y: float(max(e["해"][y] for e in evs)) for y in YEARS}
        full = sorted(e["전체"]["배"] for e in evs)
        out["36칸"][n] = dict(가운데=med, 최저=lo, 최고=hi, 전체배가운데=float(np.median(full)), 전체샤프가운데=float(np.median([e["전체"]["샤프"] for e in evs])))
        print(f"{n} 36칸 가운데        | 전체 {np.median(full):5.1f}배 {out['36칸'][n]['전체샤프가운데']:.2f} | 해 " + " ".join(f"{med[y] * 100:+5.0f}" for y in YEARS))
        print(f"{n} 36칸 최저 ~ 최고   |                 | 해 " + " ".join(f"{lo[y] * 100:+.0f}~{hi[y] * 100:+.0f}" for y in YEARS))
    (C.OUT / "loop43.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
