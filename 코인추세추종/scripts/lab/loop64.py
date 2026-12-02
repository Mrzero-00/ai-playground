"""LOOP.md 64회차: 지금 봇 — 평균선이 오를 때만 켜기(기울기 거르기 S5 · S10 · S20)와 긴 추세가 내려갈 때는 사지 않기(M).
사용법: python3 scripts/lab/loop64.py   → data/lab/loop64.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K
from indicators import sma

NS = (20, 50, 100, 200)
DD = (("2021-05-11", "2021-07-22"), ("2020-02-14", "2020-04-21"), ("2024-03-11", "2024-08-12"), ("2022-08-13", "2023-01-03"), ("2025-08-13", "2025-11-11"))


def spot(sym):
    return pd.read_csv(C.ML / f"spot_{sym}.csv", parse_dates=["date"], index_col="date").close.astype(float)


def signals(sym):
    c = spot(sym)
    M = {n: sma(c, n) for n in NS}
    S = {"V0": sum((c > M[n]).astype(float) for n in NS) / 4}
    for L in (5, 10, 20):
        S[f"S{L} 기울기 {L}일"] = sum(((c > M[n]) & (M[n] > M[n].shift(L))).astype(float) for n in NS) / 4
    S["M 긴 추세가 내릴 땐 0"] = S["V0"] * (M[200] > M[200].shift(20)).astype(float)
    return S


def port(P, sig, name, cost="기본", noshort=False):
    fc, sc = K.COSTS[cost]
    eqs, chg = [], []
    for sym, p in P.items():
        d = p[0]
        e = sig[sym][name].reindex(d.index).fillna(0.0).to_numpy()
        sh = np.zeros(len(d)) if noshort else np.where(d.g.to_numpy() < 0, 1 - e, 0.0)
        eqs.append(K.sim(p, fc, sc, spot_t=e, short_t=sh)[0])
        i0 = int(np.searchsorted(d.index, pd.Timestamp(K.START)))
        chg.append((np.diff(e[i0 - 1:]) != 0).sum() / ((len(d) - i0) / 365.25))
    return sum(eqs) / len(eqs), float(np.mean(chg))


def main():
    P = K.load()
    sig = {s: signals(s) for s in P}
    for s, p in P.items():
        i0 = int(np.searchsorted(p[0].index, pd.Timestamp(K.START))) - 1
        assert np.allclose(sig[s]["V0"].reindex(p[0].index).fillna(0.0).to_numpy()[i0:], p[0].ens.fillna(0.0).to_numpy()[i0:])
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    R = {}
    for name in sig["BTC"]:
        pp, chg = port(P, sig, name)
        ev, hv, sp = K.evaluate(pp), K.evaluate(port(P, sig, name, "견고성")[0]), K.evaluate(port(P, sig, name, noshort=True)[0])
        dd = pp / pp.cummax() - 1
        win = [float(pp.loc[b] / pp.loc[a] - 1) for a, b in DD]
        R[name] = dict(기본=ev, 견고성=hv, 현물만=sp, 바뀐횟수=chg, 아래20=float((dd < -0.2).mean()), 낙폭구간=win)
        print(f"{name:18s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}%"
              f" | 견고성 확인 {hv['확인 기간']['샤프']:.2f} | 현물만 {sp['전체']['배']:.1f}배 · 확인 {sp['확인 기간']['배']:.2f}배 | 한 해 {chg:.0f}번 · 20% 아래인 날 {R[name]['아래20'] * 100:.0f}%"
              f" | 낙폭 다섯 구간 " + " ".join(f"{w * 100:+.0f}" for w in win) + " | 해 " + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()), flush=True)
    out["rows"] = R
    v0 = R["V0"]
    cand = {n: r for n, r in R.items() if n != "V0"}
    pick = max(cand, key=lambda n: cand[n]["기본"]["찾는 기간"]["샤프"])
    r = cand[pick]
    conds = dict(확인샤프=r["기본"]["확인 기간"]["샤프"] > v0["기본"]["확인 기간"]["샤프"], 확인평가액=r["기본"]["확인 기간"]["배"] >= v0["기본"]["확인 기간"]["배"], 낙폭=r["기본"]["전체"]["MDD"] >= v0["기본"]["전체"]["MDD"] - 0.05,
                 견고성=r["견고성"]["확인 기간"]["샤프"] > v0["견고성"]["확인 기간"]["샤프"])
    verdict = "모의 검증 후보" if all(conds.values()) else "기각"
    print(f"고른 칸: {pick} (찾는 기간 샤프 {r['기본']['찾는 기간']['샤프']:.2f} · V0 {v0['기본']['찾는 기간']['샤프']:.2f}) → {conds} → {verdict}")
    out.update(고른칸=pick, 조건=conds, 판정=verdict)
    (C.OUT / "loop64.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
