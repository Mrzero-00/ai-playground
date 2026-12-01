"""LOOP.md 24회차: 판별기 앙상블 숏 — 창 하나를 고르지 않고 여러 판별기의 판정을 섞는다.
사용법: python3 scripts/lab/loop24.py   → data/lab/loop24.json
"""
import json
from datetime import datetime

import numpy as np

import common as C
import loopkit as K
from loop15 import GRID
from regime3 import hyst, ztrail

WIN = [c for c in GRID if c[1] == 1.0 and c[2] == 0.5]


def frac(d, cells):
    return np.mean([hyst(ztrail(d.close, n).to_numpy(), a, b) < 0 for n, a, b in cells], axis=0)


CELLS = {"A1 창 넷 평균": lambda d: frac(d, WIN), "A2 36칸 평균": lambda d: frac(d, GRID),
         "A3 창 넷 과반": lambda d: (frac(d, WIN) >= 0.5).astype(float), "A4 창 넷 모두": lambda d: (frac(d, WIN) >= 0.999).astype(float)}


def port(P, cost, fn=None, noshort=False, **kw):
    fc, sc = K.COSTS[cost]
    eqs, days = [], []
    for p in P.values():
        d = p[0]
        k2 = dict(kw)
        if noshort:
            k2["short_t"] = np.zeros(len(d))
        elif fn:
            k2["short_t"] = (1 - d.ens.fillna(0.0).to_numpy()) * fn(d)
        eq, cnt, _ = K.sim(p, fc, sc, **k2)
        eqs.append(eq)
        days.append(cnt["숏인날"] / (len(eq) - 1))
    return K.evaluate(sum(eqs) / len(eqs)), float(np.mean(days))


def show(n, ev, hv, days):
    print(f"{n:16s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} {ev['찾는 기간']['MDD'] * 100:.0f}%"
          f" | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}% | 견고성 확인 {hv['확인 기간']['배']:.2f}배 {hv['확인 기간']['샤프']:.2f} | 숏인 날 {days * 100:.0f}% | 해 "
          + " ".join(f"{x * 100:+.0f}" for x in ev["해"].values()), flush=True)


def main():
    P = K.load()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    sp, spd = port(P, "기본", noshort=True)
    sph = port(P, "견고성", noshort=True)[0]
    v0, v0d = port(P, "기본")
    v0h = port(P, "견고성")[0]
    show("현물 봇(숏 없음)", sp, sph, spd)
    show("V0 지금 값", v0, v0h, v0d)
    out["현물 봇"], out["V0"] = sp, v0
    for name, fn in CELLS.items():
        ev, days = port(P, "기본", fn)
        hv = port(P, "견고성", fn)[0]
        gt = lambda s: ev[s]["샤프"] > sp[s]["샤프"] and ev[s]["배"] > sp[s]["배"]
        a, b = gt("찾는 기간"), gt("확인 기간")
        read = "값을 고르지 않고도 숏이 보탬이 된다" if (a and b and ev["전체"]["배"] > 14.2) else ("기간에 따라 다르다" if (a or b) else "섞어도 보탬이 안 된다")
        out["rows"][name] = dict(기본=ev, 견고성=hv, 숏인날=days, 찾는기간현물봇위=bool(a), 확인기간현물봇위=bool(b), 읽기=read)
        show(name, ev, hv, days)
        print(f"   → 찾는 기간 현물 봇 위 {a} · 확인 기간 현물 봇 위 {b} · {read}")
    (C.OUT / "loop24.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
