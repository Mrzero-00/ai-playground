"""LOOP.md 93회차: 숏 다리의 값 고르기 편향 — 과최적화 확률(PBO, CSCV) · 깎은 샤프(DSR), 판별기 36칸.
사용법: python3 scripts/lab/loop93.py   → data/lab/loop93.json
"""
import json
from datetime import datetime
from itertools import combinations
from statistics import NormalDist

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K
from loop15 import GRID, NOW
from regime3 import hyst, ztrail

FC, SC = K.COSTS["기본"]
ND = NormalDist()
EULER = 0.5772156649


def cscv(X, S=16):
    """X: 날 × 꼴 의 하루 성과. → PBO 와 덧붙임(안쪽 절반에서 고른 꼴의 바깥 절반 성적)."""
    T, N = X.shape
    m = T // S
    X = X[:m * S]
    blk = X.reshape(S, m, N)
    s1, s2 = blk.sum(axis=1), (blk ** 2).sum(axis=1)          # 덩어리 × 꼴
    n = m * S // 2
    logits, oos_best, is_best, picks = [], [], [], np.zeros(N, int)
    allb = np.arange(S)
    for tr in combinations(range(S), S // 2):
        tr = np.array(tr)
        te = np.setdiff1d(allb, tr)

        def sharpe(ix):
            mu = s1[ix].sum(axis=0) / n
            var = (s2[ix].sum(axis=0) - n * mu ** 2) / (n - 1)
            return mu / np.sqrt(var)
        a, b = sharpe(tr), sharpe(te)
        k = int(np.argmax(a))
        picks[k] += 1
        rank = (b < b[k]).sum() + 1                          # 1 = 꼴찌
        w = rank / (N + 1)
        logits.append(np.log(w / (1 - w)))
        oos_best.append(b[k])
        is_best.append(a[k])
    logits, oos_best, is_best = np.array(logits), np.array(oos_best), np.array(is_best)
    return dict(PBO=float((logits <= 0).mean()), 가운데순위=float(np.median(1 / (1 + np.exp(-logits)))), 바깥에서음수=float((oos_best < 0).mean()), 안쪽샤프=float(is_best.mean() * np.sqrt(365)), 바깥샤프=float(oos_best.mean() * np.sqrt(365)),
                바깥전체가운데=None, 뽑힌횟수=picks.tolist(), 가짓수=len(logits))


def dsr(r, sharpes_daily):
    """r: 고른 꼴의 하루 성과. sharpes_daily: 시도한 꼴들의 하루 샤프."""
    sr = r.mean() / r.std()
    T = len(r)
    z = (r - r.mean()) / r.std()
    g3, g4 = float((z ** 3).mean()), float((z ** 4).mean())
    N, V = len(sharpes_daily), float(np.var(sharpes_daily, ddof=1))
    sr0 = np.sqrt(V) * ((1 - EULER) * ND.inv_cdf(1 - 1 / N) + EULER * ND.inv_cdf(1 - 1 / (N * np.e)))
    den = np.sqrt(max(1e-12, 1 - g3 * sr + (g4 - 1) / 4 * sr ** 2))
    return dict(샤프=float(sr * np.sqrt(365)), 넘어야할샤프=float(sr0 * np.sqrt(365)), DSR=float(ND.cdf((sr - sr0) * np.sqrt(T - 1) / den)), PSR0=float(ND.cdf(sr * np.sqrt(T - 1) / den)), 치우침=g3, 꼬리=g4, 꼴들의샤프분산=V * 365)


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    E = {s: pk[0].ens.fillna(0.0).to_numpy() for s, pk in P.items()}
    names = [f"{w} · {a:g} · {b:g}" for (w, a, b) in GRID]
    inow = GRID.index(NOW)

    def family(kind):
        base = sum((K.sim(pk, FC, SC, short_t=np.zeros(len(pk[0])))[0] if kind == "V0" else FK.simf(pk, E[s], FC)[0]) for s, pk in P.items()) / 2
        cols = []
        for (w, a, b) in GRID:
            eq = 0
            for s, pk in P.items():
                bear = hyst(ztrail(pk[0].close, w).to_numpy(), a, b) < 0
                sh = np.where(bear, 1 - E[s], 0.0)
                eq = eq + (K.sim(pk, FC, SC, short_t=sh)[0] if kind == "V0" else FK.simf(pk, E[s] - sh, FC)[0])
            cols.append((eq / 2).pct_change().dropna().to_numpy())
        R = np.column_stack(cols)
        r0 = base.pct_change().dropna().to_numpy()
        return R, R - r0[:, None], r0

    for kind, label in (("V0", "지금 봇 꼴(현물 + 숏)"), ("F1", "선물만 F1 꼴")):
        R, X, r0 = family(kind)
        res = {}
        for nm, M in (("꼴 자체", R), ("숏 다리의 몫", X)):
            pb = cscv(M)
            sh_d = M.mean(axis=0) / M.std(axis=0)
            d = dsr(M[:, inow], sh_d)
            rank_now = int((sh_d > sh_d[inow]).sum() + 1)
            top = sorted(zip(pb["뽑힌횟수"], names), reverse=True)[:3]
            res[nm] = dict(PBO=pb, DSR=d, 지금값순위=rank_now, 지금값뽑힌비율=pb["뽑힌횟수"][inow] / pb["가짓수"], 많이뽑힌칸=[(n_, c / pb["가짓수"]) for c, n_ in top],
                           샤프범위=(float(sh_d.min() * np.sqrt(365)), float(np.median(sh_d) * np.sqrt(365)), float(sh_d.max() * np.sqrt(365))))
            print(f"[{label}] {nm}: 36칸 샤프 {res[nm]['샤프범위'][0]:+.2f} ~ {res[nm]['샤프범위'][2]:+.2f}(가운데 {res[nm]['샤프범위'][1]:+.2f}) · 지금 값 {d['샤프']:+.2f}({rank_now}위)")
            print(f"    PBO {pb['PBO'] * 100:.0f}% · 고른 칸의 바깥 절반 순위(가운데, 1 = 가장 좋음 쪽) {pb['가운데순위'] * 100:.0f}% · 안쪽 샤프 {pb['안쪽샤프']:+.2f} → 바깥 샤프 {pb['바깥샤프']:+.2f} · 바깥에서 − 일 확률 {pb['바깥에서음수'] * 100:.0f}% · 지금 값이 안쪽 1등인 비율 {res[nm]['지금값뽑힌비율'] * 100:.0f}% · 많이 뽑힌 칸 " + " / ".join(f"{n_} {c * 100:.0f}%" for n_, c in res[nm]["많이뽑힌칸"]))
            print(f"    DSR {d['DSR'] * 100:.0f}% (샤프 {d['샤프']:+.2f} · 넘어야 할 샤프 {d['넘어야할샤프']:+.2f} · 깎지 않은 확률 {d['PSR0'] * 100:.0f}% · 치우침 {d['치우침']:+.2f} · 꼬리 {d['꼬리']:.1f})", flush=True)
        out[kind] = res
    x = out["V0"]["숏 다리의 몫"]
    pbo, d = x["PBO"]["PBO"], x["DSR"]["DSR"]
    read = "값 고르기 편향이 작다 — 숏 다리를 믿을 만하다" if (pbo < 0.2 and d > 0.95) else ("고른 값의 성과를 표본 밖에서 기대하기 어렵다" if (pbo > 0.5 or d < 0.5) else "가를 수 없다")
    print(f"읽기(지금 봇 꼴 · 숏 다리의 몫): PBO {pbo * 100:.0f}% · DSR {d * 100:.0f}% → {read}")
    out["읽기"] = read
    (C.OUT / "loop93.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
