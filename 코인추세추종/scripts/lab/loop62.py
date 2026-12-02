"""LOOP.md 62회차: 지금 봇 V0 — 숏 구간의 나이(하락장이 이어진 날 수)에 따라 숏 크기 달리하기 + 판별기 36칸 가운데.
사용법: python3 scripts/lab/loop62.py   → data/lab/loop62.json
"""
import json
from datetime import datetime

import numpy as np

import common as C
import loopkit as K
from loop15 import GRID
from regime3 import hyst, ztrail

FORMS = {
    "V0": lambda a: 1.0,
    "D3 3일 뒤부터": lambda a: 1.0 if a > 3 else 0.0,
    "D7 7일 뒤부터": lambda a: 1.0 if a > 7 else 0.0,
    "H20 20일 넘으면 절반": lambda a: 0.5 if a > 20 else 1.0,
    "H30 30일 넘으면 절반": lambda a: 0.5 if a > 30 else 1.0,
    "X30 30일 넘으면 닫기": lambda a: 0.0 if a > 30 else 1.0,
    "X45 45일 넘으면 닫기": lambda a: 0.0 if a > 45 else 1.0,
    "R60 서서히 줄이기": lambda a: max(0.5, 1 - a / 60),
}


def age(bear):
    out, cur = np.zeros(len(bear)), 0
    for i, b in enumerate(bear):
        cur = cur + 1 if b else 0
        out[i] = cur
    return out


def run(P, bears, f, cost="기본"):
    fc, sc = K.COSTS[cost]
    eqs = []
    for s, p in P.items():
        e = p[0].ens.fillna(0.0).to_numpy()
        w = np.array([f(a) for a in age(bears[s])])
        eqs.append(K.sim(p, fc, sc, short_t=(1 - e) * bears[s] * w)[0])
    return K.evaluate(sum(eqs) / len(eqs))


def main():
    P = K.load()
    now = {s: p[0].g.to_numpy() < 0 for s, p in P.items()}
    grid = [{s: hyst(ztrail(p[0].close, w).to_numpy(), a, b) < 0 for s, p in P.items()} for (w, a, b) in GRID]
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    R = {}
    for name, f in FORMS.items():
        ev, hv = run(P, now, f), run(P, now, f, "견고성")
        gev = [run(P, b, f) for b in grid]
        med = lambda sp, k: float(np.median([e[sp][k] for e in gev]))
        R[name] = dict(기본=ev, 견고성=hv, 가운데=dict(전체배=med("전체", "배"), 전체샤프=med("전체", "샤프"), 찾는샤프=med("찾는 기간", "샤프"), 확인샤프=med("확인 기간", "샤프"), 낙폭=med("전체", "MDD")))
        m = R[name]["가운데"]
        print(f"{name:18s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}%"
              f" | 견고성 확인 {hv['확인 기간']['샤프']:.2f} | 36칸 가운데 {m['전체배']:.1f}배 {m['전체샤프']:.2f} {m['낙폭'] * 100:.0f}% · 찾는 {m['찾는샤프']:.2f} · 확인 {m['확인샤프']:.2f} | 해 " + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()), flush=True)
    out["rows"] = R
    v0 = R["V0"]
    cand = {n: r for n, r in R.items() if n != "V0"}
    pick = max(cand, key=lambda n: cand[n]["기본"]["찾는 기간"]["샤프"])
    r = cand[pick]
    conds = dict(확인샤프=r["기본"]["확인 기간"]["샤프"] > v0["기본"]["확인 기간"]["샤프"], 확인평가액=r["기본"]["확인 기간"]["배"] >= v0["기본"]["확인 기간"]["배"], 낙폭=r["기본"]["전체"]["MDD"] >= v0["기본"]["전체"]["MDD"] - 0.05,
                 견고성=r["견고성"]["확인 기간"]["샤프"] > v0["견고성"]["확인 기간"]["샤프"], 가운데=r["가운데"]["찾는샤프"] > v0["가운데"]["찾는샤프"] and r["가운데"]["확인샤프"] > v0["가운데"]["확인샤프"])
    verdict = "모의 검증 후보" if all(conds.values()) else "기각"
    print(f"고른 칸: {pick} (찾는 기간 샤프 {r['기본']['찾는 기간']['샤프']:.2f} · V0 {v0['기본']['찾는 기간']['샤프']:.2f}) → {conds} → {verdict}")
    out.update(고른칸=pick, 조건=conds, 판정=verdict)
    (C.OUT / "loop62.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
