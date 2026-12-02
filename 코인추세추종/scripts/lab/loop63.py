"""LOOP.md 63회차: 지금 봇 V0 의 가장 깊었던 낙폭 다섯 번 — 언제 · 어느 다리 · 덧붙임(숏 손절 5% · 변동성 줄이기)은 그때 무엇을 했나. 측정만.
사용법: python3 scripts/lab/loop63.py   → data/lab/loop63.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K
from loop35 import kpath


def paths(P, sl=None, vol=False, noshort=False):
    fc, sc = K.COSTS["기본"]
    out = {}
    for s, p in P.items():
        d = p[0]
        e = d.ens.fillna(0.0).to_numpy()
        bear = d.g.to_numpy() < 0
        k = kpath(d, 0.6, 30, kmax=1.0) if vol else 1.0
        out[s] = K.sim(p, fc, sc, sl=sl, spot_t=k * e, short_t=np.zeros(len(d)) if noshort else k * (1 - e) * bear)[0]
    out["묶음"] = (out["BTC"] + out["ETH"]) / 2
    return out


def drawdowns(eq, n=5):
    """겹치지 않는 가장 깊은 낙폭 n 번: (고점 날, 저점 날, 회복 날 또는 None, 깊이)."""
    x = eq.copy()
    res = []
    peak_i, i, N = 0, 0, len(x)
    v = x.to_numpy()
    eps = []
    while i < N:
        if v[i] >= v[peak_i]:
            peak_i = i
            i += 1
            continue
        j = i
        tr = i
        while j < N and v[j] < v[peak_i]:
            if v[j] < v[tr]:
                tr = j
            j += 1
        eps.append((peak_i, tr, j if j < N else None, v[tr] / v[peak_i] - 1))
        peak_i = j if j < N else N - 1
        i = j + 1 if j < N else N
    return sorted(eps, key=lambda e: e[3])[:n]


def main():
    P = K.load()
    V = {"V0": paths(P), "현물 봇(숏 없음)": paths(P, noshort=True), "+ 숏 손절 5%": paths(P, sl=0.05), "+ 변동성 줄이기": paths(P, vol=True), "+ 둘 다": paths(P, sl=0.05, vol=True)}
    eq = V["V0"]["묶음"]
    out = {"made": datetime.now().isoformat(timespec="seconds"), "낙폭": []}
    for (a, b, c, depth) in drawdowns(eq):
        da, db = eq.index[a], eq.index[b]
        row = dict(고점=str(da.date()), 저점=str(db.date()), 회복=str(eq.index[c].date()) if c is not None else None, 깊이=float(depth), 내린날=int(b - a), 되찾은날=int(c - b) if c is not None else None)
        r = lambda ser: float(ser.loc[db] / ser.loc[da] - 1)
        for s, p in P.items():
            d = p[0]
            row[f"{s} 값"] = float(d.s_close.loc[db] / d.s_close.loc[da] - 1)
            row[f"{s} 몫"] = r(V["V0"][s])
            row[f"{s} 현물 봇"] = r(V["현물 봇(숏 없음)"][s])
            m = (d.index > da) & (d.index <= db)
            row[f"{s} 하락장 날"] = float((d.g[m] < 0).mean())
            row[f"{s} 평균 비중"] = float(d.ens.fillna(0.0)[m].mean())
        for n in ("현물 봇(숏 없음)", "+ 숏 손절 5%", "+ 변동성 줄이기", "+ 둘 다"):
            row[n] = r(V[n]["묶음"])
        out["낙폭"].append(row)
        print(f"{row['고점']} → {row['저점']}({row['내린날']}일) → 회복 {row['회복'] or '아직'}({row['되찾은날'] if row['되찾은날'] is not None else '-'}일) | V0 {depth * 100:+.1f}%"
              f" | BTC 값 {row['BTC 값'] * 100:+.0f}% 몫 {row['BTC 몫'] * 100:+.0f}%(현물 봇 {row['BTC 현물 봇'] * 100:+.0f}%, 하락장 {row['BTC 하락장 날'] * 100:.0f}% · 비중 {row['BTC 평균 비중']:.2f})"
              f" · ETH 값 {row['ETH 값'] * 100:+.0f}% 몫 {row['ETH 몫'] * 100:+.0f}%(현물 봇 {row['ETH 현물 봇'] * 100:+.0f}%, 하락장 {row['ETH 하락장 날'] * 100:.0f}% · 비중 {row['ETH 평균 비중']:.2f})"
              f" | 같은 기간: 현물 봇 {row['현물 봇(숏 없음)'] * 100:+.1f}% · + 숏 손절 {row['+ 숏 손절 5%'] * 100:+.1f}% · + 변동성 줄이기 {row['+ 변동성 줄이기'] * 100:+.1f}% · + 둘 다 {row['+ 둘 다'] * 100:+.1f}%", flush=True)
    for n, v in V.items():
        e = v["묶음"]
        dd = (e / e.cummax() - 1)
        print(f"{n:16s} | 최대 낙폭 {dd.min() * 100:.1f}% ({dd.idxmin().date()}) · 낙폭 −20% 아래였던 날 {float((dd < -0.2).mean()) * 100:.0f}% · −30% 아래 {float((dd < -0.3).mean()) * 100:.0f}%")
        out.setdefault("요약", {})[n] = dict(최대낙폭=float(dd.min()), 날=str(dd.idxmin().date()), 아래20=float((dd < -0.2).mean()), 아래30=float((dd < -0.3).mean()))
    (C.OUT / "loop63.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
