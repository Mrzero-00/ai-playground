"""LOOP.md 54회차: 지금 봇 + 변동성 줄이기(Va) 굳기 1 — 이웃 값 42칸 · 짝 지은 샤프 차이(부트스트랩).
사용법: python3 scripts/lab/loop54.py   → data/lab/loop54.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K
from loop35 import kpath
from loop36 import boot

TG = (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0)
NS = (10, 20, 30, 60, 90, 120)
REP = {"σ* 60% · N 30": (0.6, 30), "σ* 60% · N 60": (0.6, 60), "σ* 40% · N 20": (0.4, 20)}


def port(P, cell=None, cost="기본"):
    fc, sc = K.COSTS[cost]
    eqs, ks = [], []
    for p in P.values():
        d = p[0]
        kw = {}
        if cell:
            e, bear = d.ens.fillna(0.0).to_numpy(), d.g.to_numpy() < 0
            k = kpath(d, cell[0], cell[1], kmax=1.0)
            ks.append(float(k[int(np.searchsorted(d.index, K.START)):].mean()))
            kw = dict(spot_t=k * e, short_t=k * (1 - e) * bear)
        eqs.append(K.sim(p, fc, sc, **kw)[0])
    return sum(eqs) / len(eqs), (float(np.mean(ks)) if ks else 1.0)


def main():
    P = K.load()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "격자": {}, "짝": {}}
    v0p, _ = port(P)
    v0, v0h = K.evaluate(v0p), K.evaluate(port(P, None, "견고성")[0])
    print(f"V0: 전체 {v0['전체']['배']:.1f}배 {v0['전체']['샤프']:.2f} {v0['전체']['MDD'] * 100:.0f}% · 찾는 {v0['찾는 기간']['샤프']:.2f} · 확인 {v0['확인 기간']['샤프']:.2f} · 견고성 확인 {v0h['확인 기간']['샤프']:.2f}")
    print("== (가) 칸마다 찾는 기간 샤프 / 확인 기간 샤프 / 전체 배 · 낙폭 · 평균 k (행 σ*, 열 N)")
    G = {}
    for tg in TG:
        row = []
        for n in NS:
            pp, k = port(P, (tg, n))
            ev, hv = K.evaluate(pp), K.evaluate(port(P, (tg, n), "견고성")[0])
            G[(tg, n)] = dict(기본=ev, 견고성=hv, k=k)
            out["격자"][f"{tg:g}|{n}"] = G[(tg, n)]
            row.append(f"{ev['찾는 기간']['샤프']:.2f}/{ev['확인 기간']['샤프']:.2f}/{ev['전체']['배']:.0f}배·{ev['전체']['MDD'] * 100:.0f}%·k{k:.2f}")
        print(f"σ* {tg * 100:3.0f}% | " + " | ".join(row), flush=True)
    both = [c for c, r in G.items() if r["기본"]["찾는 기간"]["샤프"] > v0["찾는 기간"]["샤프"] and r["기본"]["확인 기간"]["샤프"] > v0["확인 기간"]["샤프"]]
    shallow = [c for c, r in G.items() if r["기본"]["전체"]["MDD"] > v0["전체"]["MDD"] + 0.005]
    hb = [c for c, r in G.items() if r["견고성"]["확인 기간"]["샤프"] > v0h["확인 기간"]["샤프"]]
    full = [c for c, r in G.items() if r["기본"]["전체"]["샤프"] > v0["전체"]["샤프"]]
    cs, fs = sorted(r["기본"]["확인 기간"]["샤프"] for r in G.values()), sorted(r["기본"]["찾는 기간"]["샤프"] for r in G.values())
    share = len(both) / len(G)
    read = "값에 굳다" if share > 0.8 else ("대체로 그렇다" if share >= 0.5 else "값에 기댄다")
    print(f"두 기간 모두 V0 위 {len(both)}/42 ({share * 100:.0f}%) → {read} · 전체 샤프 V0 위 {len(full)}/42 · 낙폭이 얕은 칸 {len(shallow)}/42 · 견고성 확인 V0 위 {len(hb)}/42"
          f" · 확인 샤프 가운데 {np.median(cs):.2f} ({cs[0]:.2f} ~ {cs[-1]:.2f}) · 찾는 샤프 가운데 {np.median(fs):.2f} ({fs[0]:.2f} ~ {fs[-1]:.2f})")
    print("V0 아래(또는 같음)인 칸:", [f"{a:g}|{b}" for a, b in G if (a, b) not in both])
    out["요약"] = dict(두기간=len(both), 읽기=read, 전체샤프위=len(full), 낙폭얕음=len(shallow), 견고성=len(hb), 확인가운데=float(np.median(cs)), 찾는가운데=float(np.median(fs)))
    print("== (나) 짝 지은 샤프 차이(Va − V0)")
    reads = {}
    for n, cell in REP.items():
        v = port(P, cell)[0]
        row = {}
        for sp, (a, b) in K.SPANS.items():
            m = (v0p.index >= pd.Timestamp(a) - pd.Timedelta(days=1)) & (v0p.index <= b)
            row[sp] = boot(v[m].pct_change().dropna().to_numpy(), v0p[m].pct_change().dropna().to_numpy())
        out["짝"][n] = row
        fa, ca, al = row["찾는 기간"][1] > 0, row["확인 기간"][1] > 0, row["전체"][1] > 0
        reads[n] = "차이가 우연이 아니다" if (fa and ca) else ("전체로는 뚜렷하다" if al else "우연과 가를 수 없다")
        print(f"{n} | " + " | ".join(f"{sp} {d:+.2f} [{lo:+.2f}, {hi:+.2f}] 0 아래 {pz * 100:.0f}%" for sp, (d, lo, hi, pz) in row.items()) + f" → {reads[n]}", flush=True)
    out["짝 읽기"] = reads
    (C.OUT / "loop54.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
