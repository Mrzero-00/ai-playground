"""LOOP.md 53회차: 지금 봇(현물 + 숏)에 변동성 배수(줄이기만, k ≤ 1)를 얹으면 — 둘 다 · 숏만 · 현물만.
사용법: python3 scripts/lab/loop53.py   → data/lab/loop53.json
"""
import json
from datetime import datetime

import numpy as np

import common as C
import loopkit as K
from loop35 import kpath

CELLS = {"σ* 60% · N 30": (0.6, 30), "σ* 60% · N 60": (0.6, 60), "σ* 40% · N 20": (0.4, 20)}
FORMS = ("Va 둘 다", "Vb 숏만", "Vc 현물만")


def run(P, cost, cell=None, form=None):
    fc, sc = K.COSTS[cost]
    eqs, ks = [], []
    for p in P.values():
        d = p[0]
        e = d.ens.fillna(0.0).to_numpy()
        bear = d.g.to_numpy() < 0
        kw = {}
        if cell:
            k = kpath(d, cell[0], cell[1], kmax=1.0)
            i0 = int(np.searchsorted(d.index, K.START))
            ks.append(float(k[i0:].mean()))
            sp = k * e if form in ("Va 둘 다", "Vc 현물만") else e
            sh = (k if form in ("Va 둘 다", "Vb 숏만") else 1.0) * (1 - e) * bear
            kw = dict(spot_t=sp, short_t=sh)
        eqs.append(K.sim(p, fc, sc, **kw)[0])
    return K.evaluate(sum(eqs) / len(eqs)), (float(np.mean(ks)) if ks else 1.0)


def cal(s):
    return s["연복리"] / abs(s["MDD"]) if s["MDD"] else 0.0


def show(n, ev, hv, k):
    print(f"{n:26s} | 평균 k {k:.2f} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% 칼마 {cal(ev['전체']):.2f} | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} {ev['찾는 기간']['MDD'] * 100:.0f}%"
          f" | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}% | 견고성 확인 {hv['확인 기간']['샤프']:.2f} | 해 " + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()), flush=True)


def main():
    P = K.load()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    v0, _ = run(P, "기본")
    v0h, _ = run(P, "견고성")
    show("V0 지금 봇", v0, v0h, 1.0)
    R = {}
    for cn, cell in CELLS.items():
        for form in FORMS:
            ev, k = run(P, "기본", cell, form)
            hv, _ = run(P, "견고성", cell, form)
            R[f"{form} · {cn}"] = dict(기본=ev, 견고성=hv, 평균k=k)
            show(f"{form} · {cn}", ev, hv, k)
    out["V0"], out["rows"] = dict(기본=v0, 견고성=v0h), R
    pick = max(R, key=lambda n: R[n]["기본"]["찾는 기간"]["샤프"])
    r = R[pick]
    conds = dict(확인샤프=r["기본"]["확인 기간"]["샤프"] >= v0["확인 기간"]["샤프"] - 0.02, 낙폭=r["기본"]["전체"]["MDD"] > v0["전체"]["MDD"] + 0.03, 칼마=cal(r["기본"]["전체"]) > cal(v0["전체"]),
                 견고성=r["견고성"]["확인 기간"]["샤프"] >= v0h["확인 기간"]["샤프"] - 0.02)
    read = "지금 봇에서도 낙폭을 줄이는 장치로 쓸 만하다" if all(conds.values()) else "지금 봇에는 보태지 않는다"
    print(f"고른 칸: {pick} (찾는 기간 샤프 {r['기본']['찾는 기간']['샤프']:.2f} · V0 {v0['찾는 기간']['샤프']:.2f}) → {conds} → {read}")
    out.update(고른칸=pick, 조건=conds, 읽기=read)
    (C.OUT / "loop53.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
