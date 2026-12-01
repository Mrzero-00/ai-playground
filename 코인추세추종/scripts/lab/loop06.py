"""LOOP.md 6회차: 펀딩이 높을 때 현물 비중 줄이기. 사용법: python3 scripts/lab/loop06.py → data/lab/loop06.json"""
import json
from datetime import datetime

import numpy as np

import common as C
import loopkit as K

GRID = [(n, th, f) for n in (3, 7, 14) for th in (0.0002, 0.0003, 0.0005) for f in (0.5, 0.0)]


def targets(d, n, th, f):
    e = d.ens.fillna(0.0).to_numpy()
    hot = ((d.fund / 3).rolling(n).mean() > th).to_numpy()
    return np.where(hot, e * f, e), (1 - e) * (d.g.to_numpy() < 0), hot


def port(P, cost, cell=None):
    fc, sc = K.COSTS[cost]
    eqs, hots = [], []
    for p in P.values():
        kw = {}
        if cell:
            kw["spot_t"], kw["short_t"], hot = targets(p[0], *cell)
            hots.append(float(hot[p[0].index >= "2019-12-31"].mean()))
        eqs.append(K.sim(p, fc, sc, **kw)[0])
    return sum(eqs) / len(eqs), (float(np.mean(hots)) if hots else 0.0)


def main():
    P = K.load()
    v0, v0h = K.evaluate(port(P, "기본")[0]), K.evaluate(port(P, "견고성")[0])
    rows = {}
    for cell in GRID:
        eq, hot = port(P, "기본", cell)
        ev = K.evaluate(eq)
        name = f"N {cell[0]} · θ {cell[1] * 100:.2f}% · f {cell[2]:g}"
        rows[name] = dict(cell=cell, 기본=ev, 켜진날=hot)
        print(f"{name:26s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}% | 켜진 날 {hot * 100:.0f}% | 해 " + " ".join(f"{x * 100:+.0f}" for x in ev["해"].values()), flush=True)
    print(f"V0 | 전체 {v0['전체']['배']:.1f}배 {v0['전체']['샤프']:.2f} {v0['전체']['MDD'] * 100:.0f}% | 찾는 {v0['찾는 기간']['배']:.2f}배 {v0['찾는 기간']['샤프']:.2f} | 확인 {v0['확인 기간']['배']:.2f}배 {v0['확인 기간']['샤프']:.2f} {v0['확인 기간']['MDD'] * 100:.0f}%")
    ge = lambda x, s: x["기본"][s]["샤프"] >= v0[s]["샤프"] and x["기본"][s]["배"] >= v0[s]["배"]
    both = sum(ge(x, "찾는 기간") and ge(x, "확인 기간") for x in rows.values())
    disc, val = sum(ge(x, "찾는 기간") for x in rows.values()), sum(ge(x, "확인 기간") for x in rows.values())
    pick = max(rows, key=lambda n: rows[n]["기본"]["찾는 기간"]["샤프"])
    hv = K.evaluate(port(P, "견고성", rows[pick]["cell"])[0])
    a, b = rows[pick]["기본"]["확인 기간"], v0["확인 기간"]
    ok = bool(both > len(GRID) / 2 and a["샤프"] > b["샤프"] and a["배"] >= b["배"] and a["MDD"] >= b["MDD"] - 0.05 and hv["확인 기간"]["샤프"] > v0h["확인 기간"]["샤프"])
    out = {"made": datetime.now().isoformat(timespec="seconds"), "V0": v0, "rows": rows, "두 기간 모두 V0 이상": both, "찾는 기간 V0 이상": disc, "확인 기간 V0 이상": val, "고른 칸": pick, "통과": ok}
    (C.OUT / "loop06.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"18칸 중: 찾는 기간 V0 이상 {disc} · 확인 기간 V0 이상 {val} · 두 기간 모두 {both} | 고른 칸 {pick} → 확인 {a['배']:.2f}배 {a['샤프']:.2f} (V0 {b['배']:.2f}배 {b['샤프']:.2f}) · 견고성 {hv['확인 기간']['배']:.2f}배 {hv['확인 기간']['샤프']:.2f} → {'통과' if ok else '기각'}")


if __name__ == "__main__":
    main()
