"""LOOP.md 34회차: 선물만 — 변동성에 맞춘 배수(k_t = min(k 최대, σ* ÷ σ_t), 0.25 단위 · 0.25 넘게 벌어질 때만 고침) × F1 목표.
사용법: python3 scripts/lab/loop34.py   → data/lab/loop34.json
"""
import json
from datetime import datetime

import numpy as np

import common as C
import futkit as FK
import loopkit as K


def kpath(d, target, n, kmax):
    sig = (np.log(d.close).diff().rolling(n).std() * np.sqrt(365)).to_numpy()
    out, cur = np.ones(len(d)), 1.0
    for i in range(len(d)):
        if np.isfinite(sig[i]) and sig[i] > 0:
            raw = min(kmax, target / sig[i])
            if abs(raw - cur) >= 0.25:
                cur = max(0.25, round(raw * 4) / 4)
        out[i] = cur
    return out


def cell(P, ks, **kw):
    xs = {s: ks[s] * FK.target(p[0], 1.0, 1.0) for s, p in P.items()}
    ev, ex, liq_n = FK.runf(P, xs, **kw)
    hv = FK.runf(P, xs, "견고성", **kw)[0]
    gv, _, liq_g = FK.runf(P, xs, basis="가", sl_short=0.05)
    sv = FK.runf(P, xs, sl_short=0.05)[0]
    i0 = {s: int(np.searchsorted(p[0].index, K.START)) for s, p in P.items()}
    return dict(기본=ev, 견고성=hv, 가숏손절=gv, 숏손절=sv, 덧=ex, 청산나=liq_n, 청산가=liq_g, 평균k=float(np.mean([ks[s][i0[s]:].mean() for s in P])))


def calmar(st):
    return st["연복리"] / abs(st["MDD"]) if st["MDD"] else 0.0


def show(n, r):
    ev, hv, ex = r["기본"], r["견고성"], r["덧"]
    print(f"{n:22s} | 평균 k {r['평균k']:.2f} | 전체 {ev['전체']['배']:6.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% 칼마 {calmar(ev['전체']):.2f} | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} {ev['찾는 기간']['MDD'] * 100:.0f}%"
          f" | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}% 칼마 {calmar(ev['확인 기간']):.2f} | 견고성 확인 {hv['확인 기간']['샤프']:.2f}"
          f" | 숏손절 {r['숏손절']['전체']['배']:.1f}배 {r['숏손절']['전체']['샤프']:.2f} · (가) {r['가숏손절']['전체']['배']:.1f}배 청산 {r['청산가'] or '없음'} · (나) 청산 {r['청산나'] or '없음'} | 회전 {ex['회전연']:.0f} · 펀딩 {ex['펀딩연'] * 100:+.0f}% | 해 "
          + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()), flush=True)


def main():
    P = FK.load()
    R = {}
    for k in (1.0, 1.5, 2.0):
        R[f"고정 k {k:g}"] = cell(P, {s: np.full(len(p[0]), k) for s, p in P.items()})
    for tg in (0.4, 0.6, 0.8):
        for n in (20, 60):
            for km in (2.0, 3.0):
                R[f"σ* {tg * 100:g}% · N {n} · 최대 {km:g}"] = cell(P, {s: kpath(p[0], tg, n, km) for s, p in P.items()})
    for n, r in R.items():
        show(n, r)
    f1 = R["고정 k 1"]
    cand = {n: r for n, r in R.items() if n.startswith("σ*")}
    pick = max(cand, key=lambda n: cand[n]["기본"]["찾는 기간"]["샤프"])
    r = cand[pick]
    c, fc_ = r["기본"]["확인 기간"], f1["기본"]["확인 기간"]
    conds = dict(확인샤프=c["샤프"] > fc_["샤프"], 확인칼마=calmar(c) > calmar(fc_), 청산없음=not r["청산나"] and not r["청산가"], 낙폭=r["기본"]["전체"]["MDD"] > -0.60,
                 견고성=r["견고성"]["확인 기간"]["샤프"] > f1["견고성"]["확인 기간"]["샤프"])
    verdict = ("지금 봇보다 낫다" if c["샤프"] > 1.14 else "선물만 가운데 낫다") if all(conds.values()) else "기각"
    both = [n for n, x in cand.items() if x["기본"]["찾는 기간"]["샤프"] > f1["기본"]["찾는 기간"]["샤프"] and x["기본"]["확인 기간"]["샤프"] > fc_["샤프"]]
    print(f"고른 칸: {pick} (찾는 기간 샤프 {r['기본']['찾는 기간']['샤프']:.2f} · F1 {f1['기본']['찾는 기간']['샤프']:.2f}) → {conds} → {verdict}")
    print("두 기간 모두 F1 보다 샤프가 높은 칸:", both or "없음")
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": R, "고른칸": pick, "조건": conds, "판정": verdict, "두기간모두": both}
    (C.OUT / "loop34.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
