"""LOOP.md 60회차: 지금 봇 V0 에 숏 손절 5% · 변동성 줄이기(σ* 60% · N 30) · 실제에 가까운 비용을 하나씩 · 함께 — 표만.
사용법: python3 scripts/lab/loop60.py   → data/lab/loop60.json
"""
import json
from datetime import datetime

import numpy as np

import common as C
import loopkit as K
from loop15 import GRID
from loop35 import kpath
from regime3 import hyst, ztrail

COSTS = {"기본 비용(0.10 · 0.15%)": (0.0010, 0.0015), "실제에 가까운 비용(0.05 · 0.10%)": (0.0005, 0.0010)}
FORMS = {"V0 지금 봇": dict(sl=None, vol=False), "+ 숏 손절 5%": dict(sl=0.05, vol=False), "+ 변동성 줄이기": dict(sl=None, vol=True), "+ 숏 손절 5% + 변동성 줄이기": dict(sl=0.05, vol=True)}


def port(P, bears, cost, sl, vol, basis="나"):
    fc, sc = cost
    eqs, liqs = [], {}
    for s, p in P.items():
        d = p[0]
        e = d.ens.fillna(0.0).to_numpy()
        k = kpath(d, 0.6, 30, kmax=1.0) if vol else 1.0
        eq, cnt, lq = K.sim(p, fc, sc, basis, sl=sl, spot_t=k * e, short_t=k * (1 - e) * bears[s])
        eqs.append(eq)
        if lq:
            liqs[s] = lq
    return sum(eqs) / len(eqs), liqs


def main():
    P = K.load()
    now = {s: p[0].g.to_numpy() < 0 for s, p in P.items()}
    grid = [{s: hyst(ztrail(p[0].close, w).to_numpy(), a, b) < 0 for s, p in P.items()} for (w, a, b) in GRID]
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    for cn, cost in COSTS.items():
        print(f"== {cn}")
        for fn, f in FORMS.items():
            pp, _ = port(P, now, cost, **f)
            ev = K.evaluate(pp)
            gp, gl = port(P, now, cost, basis="가", **f)
            gv = K.evaluate(gp)
            y1 = pp.pct_change(365).dropna()
            gev = [K.evaluate(port(P, b, cost, **f)[0]) for b in grid]
            med = lambda sp, k: float(np.median([e[sp][k] for e in gev]))
            row = dict(기본=ev, 가=gv, 가청산=gl, 한해손실=float((y1 < 0).mean()), 한해최저=float(y1.min()), 한해가운데=float(y1.median()),
                       가운데=dict(전체배=med("전체", "배"), 전체샤프=med("전체", "샤프"), 낙폭=med("전체", "MDD"), 확인샤프=med("확인 기간", "샤프"), 확인배=med("확인 기간", "배")))
            out["rows"][f"{cn} | {fn}"] = row
            m = row["가운데"]
            print(f"{fn:26s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}%"
                  f" | (가) {gv['전체']['배']:.1f}배 청산 {gl or '없음'} | 1년 손실 {row['한해손실'] * 100:.0f}% · 가장 나쁜 1년 {row['한해최저'] * 100:+.0f}% · 가운데 {row['한해가운데'] * 100:+.0f}%"
                  f" | 36칸 가운데 {m['전체배']:.1f}배 {m['전체샤프']:.2f} {m['낙폭'] * 100:.0f}% · 확인 {m['확인배']:.2f}배 {m['확인샤프']:.2f} | 해 " + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()), flush=True)
    (C.OUT / "loop60.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
