"""LOOP.md 49회차: 선물만 — 숏 쪽만 키우기(x = e − S × (1 − e) × 하락장, S 1 · 1.5 · 2, 숏 손절 5% 유무) + 판별기 36칸 가운데.
사용법: python3 scripts/lab/loop49.py   → data/lab/loop49.json
"""
import json
from datetime import datetime

import numpy as np

import common as C
import futkit as FK
import loopkit as K
from loop15 import GRID
from regime3 import hyst, ztrail


def xs(P, bears, S):
    out = {}
    for s, p in P.items():
        e = p[0].ens.fillna(0.0).to_numpy()
        out[s] = e - S * np.where(bears[s], 1 - e, 0.0)
    return out


def cal(st):
    return st["연복리"] / abs(st["MDD"]) if st["MDD"] else 0.0


def main():
    P = FK.load()
    now = {s: p[0].g.to_numpy() < 0 for s, p in P.items()}
    grid = [{s: hyst(ztrail(p[0].close, w).to_numpy(), a, b) < 0 for s, p in P.items()} for (w, a, b) in GRID]
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    R = {}
    for S in (1.0, 1.5, 2.0):
        for sl in (None, 0.05):
            name = f"S {S:g} · 숏 손절 {'5%' if sl else '없음'}"
            x = xs(P, now, S)
            ev, ex, liq_n = FK.runf(P, x, sl_short=sl)
            hv = FK.runf(P, x, "견고성", sl_short=sl)[0]
            gv, _, liq_g = FK.runf(P, x, basis="가", sl_short=sl)
            gev = [FK.runf(P, xs(P, b, S), sl_short=sl)[0] for b in grid]
            med = lambda sp, f: float(np.median([e[sp][f] for e in gev]))
            R[name] = dict(기본=ev, 견고성=hv, 가=gv, 덧=ex, 청산나=liq_n, 청산가=liq_g,
                           가운데=dict(전체배=med("전체", "배"), 전체샤프=med("전체", "샤프"), 찾는샤프=med("찾는 기간", "샤프"), 확인샤프=med("확인 기간", "샤프"), 낙폭=med("전체", "MDD")))
            m = R[name]["가운데"]
            print(f"{name:20s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}% 칼마 {cal(ev['확인 기간']):.2f}"
                  f" | 견고성 확인 {hv['확인 기간']['샤프']:.2f} | (가) {gv['전체']['배']:.1f}배 청산 {liq_g or '없음'} · (나) 청산 {liq_n or '없음'} | 36칸 가운데 {m['전체배']:.1f}배 {m['전체샤프']:.2f} {m['낙폭'] * 100:.0f}% · 찾는 {m['찾는샤프']:.2f} · 확인 {m['확인샤프']:.2f}"
                  f" | 평균 |x| {ex['평균배수']:.2f} 펀딩 {ex['펀딩연'] * 100:+.0f}% | 해 " + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()), flush=True)
    out["rows"] = R
    f1 = R["S 1 · 숏 손절 없음"]
    cand = {n: r for n, r in R.items() if not n.startswith("S 1 ·")}
    pick = max(cand, key=lambda n: cand[n]["기본"]["찾는 기간"]["샤프"])
    r = cand[pick]
    c, fc_ = r["기본"]["확인 기간"], f1["기본"]["확인 기간"]
    conds = dict(확인샤프=c["샤프"] > fc_["샤프"], 확인칼마=cal(c) > cal(fc_), 청산없음=not r["청산나"] and not r["청산가"], 낙폭=r["기본"]["전체"]["MDD"] > -0.60,
                 견고성=r["견고성"]["확인 기간"]["샤프"] > f1["견고성"]["확인 기간"]["샤프"], 가운데=r["가운데"]["찾는샤프"] > f1["가운데"]["찾는샤프"] and r["가운데"]["확인샤프"] > f1["가운데"]["확인샤프"])
    verdict = "선물만 가운데 낫다" if all(conds.values()) else "기각"
    print(f"고른 칸: {pick} (찾는 기간 샤프 {r['기본']['찾는 기간']['샤프']:.2f} · F1 {f1['기본']['찾는 기간']['샤프']:.2f}) → {conds} → {verdict}")
    out.update(고른칸=pick, 조건=conds, 판정=verdict)
    (C.OUT / "loop49.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
