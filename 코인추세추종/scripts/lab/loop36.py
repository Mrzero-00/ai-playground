"""LOOP.md 36회차: 변동성 배수 굳기 2 — ① 짝 지은 샤프 차이(덩어리 부트스트랩) ② 판별기 36칸.
사용법: python3 scripts/lab/loop36.py   → data/lab/loop36.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K
from loop15 import GRID
from loop35 import kpath
from regime3 import hyst, ztrail

CELLS = {"σ* 60% · N 30": (0.6, 30), "σ* 60% · N 60": (0.6, 60), "σ* 40% · N 20": (0.4, 20)}


def port(P, xs, cost="기본"):
    fc = K.COSTS[cost][0]
    return sum(FK.simf(p, xs[s], fc)[0] for s, p in P.items()) / len(P)


def sharpe(r):
    return r.mean(axis=-1) / r.std(axis=-1) * np.sqrt(365)


def boot(a, b, block=20, reps=2000, seed=7):
    """같은 날끼리 짝 지은 하루 수익 a · b 의 샤프 차이: (차이, 2.5%, 97.5%, 0 아래 비율)."""
    n = len(a)
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(n / block))
    idx = (rng.integers(0, n, size=(reps, nb))[:, :, None] + np.arange(block)[None, None, :]).reshape(reps, -1)[:, :n] % n
    d = sharpe(a[idx]) - sharpe(b[idx])
    return float(sharpe(a) - sharpe(b)), float(np.quantile(d, 0.025)), float(np.quantile(d, 0.975)), float((d <= 0).mean())


def base_x(d, bear):
    e = d.ens.fillna(0.0).to_numpy()
    return e - np.where(bear, 1 - e, 0.0)


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "짝": {}, "판별기": {}}
    f1 = port(P, {s: FK.target(p[0], 1.0, 1.0) for s, p in P.items()})
    K1 = {n: {s: kpath(p[0], tg, w) for s, p in P.items()} for n, (tg, w) in CELLS.items()}
    print("== ① 짝 지은 샤프 차이(변동성 배수 − F1, 20일 덩어리 부트스트랩 2,000번)")
    reads = {}
    for n, ks in K1.items():
        v = port(P, {s: ks[s] * FK.target(p[0], 1.0, 1.0) for s, p in P.items()})
        row = {}
        for sp, (a, b) in K.SPANS.items():
            m = (f1.index >= pd.Timestamp(a) - pd.Timedelta(days=1)) & (f1.index <= b)
            ra, rb = v[m].pct_change().dropna().to_numpy(), f1[m].pct_change().dropna().to_numpy()
            row[sp] = boot(ra, rb)
        out["짝"][n] = row
        fa, ca = row["찾는 기간"][1] > 0, row["확인 기간"][1] > 0
        reads[n] = "차이가 우연이 아니다" if (fa and ca) else ("앞 기간에서만 뚜렷하다" if fa else "우연과 가를 수 없다")
        print(f"{n} | " + " | ".join(f"{sp} {d:+.2f} [{lo:+.2f}, {hi:+.2f}] 0 아래 {pz * 100:.0f}%" for sp, (d, lo, hi, pz) in row.items()) + f" → {reads[n]}", flush=True)
    out["짝 읽기"] = reads
    print("== ② 판별기 36칸: 칸마다 F1 꼴 대 변동성 배수(찾는 샤프 · 확인 샤프 · 전체 배)")
    rows = []
    for (w, a, b) in GRID:
        bear = {s: hyst(ztrail(p[0].close, w).to_numpy(), a, b) < 0 for s, p in P.items()}
        xb = {s: base_x(p[0], bear[s]) for s, p in P.items()}
        r = {"칸": (w, a, b), "F1꼴": K.evaluate(port(P, xb))}
        for n in ("σ* 60% · N 30", "σ* 60% · N 60"):
            r[n] = K.evaluate(port(P, {s: K1[n][s] * xb[s] for s in P}))
        rows.append(r)
    out["판별기"]["rows"] = [{k: (list(v) if k == "칸" else v) for k, v in r.items()} for r in rows]
    g = lambda r, n, sp, f: r[n][sp][f]
    for n in ("σ* 60% · N 30", "σ* 60% · N 60"):
        both = sum(g(r, n, "찾는 기간", "샤프") > g(r, "F1꼴", "찾는 기간", "샤프") and g(r, n, "확인 기간", "샤프") > g(r, "F1꼴", "확인 기간", "샤프") for r in rows)
        fnd = sum(g(r, n, "찾는 기간", "샤프") > g(r, "F1꼴", "찾는 기간", "샤프") for r in rows)
        cnf = sum(g(r, n, "확인 기간", "샤프") > g(r, "F1꼴", "확인 기간", "샤프") for r in rows)
        share = both / len(rows)
        read = "판별기 값과 무관하게 보탠다" if share > 0.8 else ("대체로 그렇다" if share >= 0.5 else "판별기 값에 기댄다")
        med = lambda nm, sp, f: float(np.median([g(r, nm, sp, f) for r in rows]))
        rng = lambda nm, sp, f: (min(g(r, nm, sp, f) for r in rows), max(g(r, nm, sp, f) for r in rows))
        out["판별기"][n] = dict(두기간=both, 찾는=fnd, 확인=cnf, 읽기=read)
        print(f"{n}: 두 기간 모두 위 {both}/36 ({share * 100:.0f}%) · 찾는 기간만 {fnd}/36 · 확인 기간만 {cnf}/36 → {read}")
        for nm in ("F1꼴", n):
            print(f"   {nm:14s} 가운데 | 전체 {med(nm, '전체', '배'):.1f}배 ({rng(nm, '전체', '배')[0]:.1f} ~ {rng(nm, '전체', '배')[1]:.1f}) 샤프 {med(nm, '전체', '샤프'):.2f} 낙폭 {med(nm, '전체', 'MDD') * 100:.0f}%"
                  f" | 찾는 샤프 {med(nm, '찾는 기간', '샤프'):.2f} ({rng(nm, '찾는 기간', '샤프')[0]:.2f} ~ {rng(nm, '찾는 기간', '샤프')[1]:.2f})"
                  f" | 확인 샤프 {med(nm, '확인 기간', '샤프'):.2f} ({rng(nm, '확인 기간', '샤프')[0]:.2f} ~ {rng(nm, '확인 기간', '샤프')[1]:.2f}) · 확인 {med(nm, '확인 기간', '배'):.2f}배")
    (C.OUT / "loop36.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
