"""LOOP.md 30회차: 헛거래 줄이기 — 현물 신호에 여유 폭(H) · 며칠 확인(C) · 두 칸(D) · 주 단위 판단(W).
현물 비중 e 만 바꾸고 숏은 그대로 (1 − e) × 하락장. 사용법: python3 scripts/lab/loop30.py   → data/lab/loop30.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K
from indicators import sma

NS = (20, 50, 100, 200)


def spot(sym):
    return pd.read_csv(C.ML / f"spot_{sym}.csv", parse_dates=["date"], index_col="date").close.astype(float)


def per_ma(c, fn):
    """이동평균마다 켜짐(1) · 꺼짐(0) 상태를 fn 으로 만들어 평균."""
    x = c.to_numpy()
    return pd.Series(np.mean([fn(x, sma(c, n).to_numpy()) for n in NS], axis=0), index=c.index)


def raw(x, m):
    return (x > m).astype(float)


def band(b):
    def fn(x, m):
        st, cur = np.zeros(len(x)), 0.0
        for i in range(len(x)):
            if np.isfinite(m[i]):
                if x[i] > m[i] * (1 + b):
                    cur = 1.0
                elif x[i] < m[i] * (1 - b):
                    cur = 0.0
            st[i] = cur
        return st
    return fn


def confirm(k):
    def fn(x, m):
        r, st, cur, run = x > m, np.zeros(len(x)), False, 0
        for i in range(len(x)):
            run = run + 1 if r[i] != cur else 0
            if run >= k:
                cur, run = r[i], 0
            st[i] = float(cur)
        return st
    return fn


def dead(e, step=0.5):
    x, out, cur = e.to_numpy(), np.zeros(len(e)), 0.0
    for i in range(len(x)):
        if abs(x[i] - cur) >= step - 1e-9:
            cur = x[i]
        out[i] = cur
    return pd.Series(out, index=e.index)


def weekly(e, wd):
    x, out, cur = e.to_numpy(), np.zeros(len(e)), 0.0
    for i, day in enumerate(e.index.weekday):
        if day == wd:
            cur = x[i]
        out[i] = cur
    return pd.Series(out, index=e.index)


def signals(sym):
    c = spot(sym)
    e = per_ma(c, raw)
    S = {"V0": e}
    for b in (0.005, 0.01, 0.02, 0.03):
        S[f"H 여유 {b * 100:g}%"] = per_ma(c, band(b))
    for k in (2, 3):
        S[f"C 확인 {k}일"] = per_ma(c, confirm(k))
    S["D 두 칸"] = dead(e)
    for wd, nm in enumerate("월화수목금토일"):
        S[f"W 주 단위({nm})"] = weekly(e, wd)
    return S


def port(P, sig, name, cost, noshort=False, zero=False):
    fc, sc = (0.0, 0.0) if zero else K.COSTS[cost]
    eqs, chg, turn = [], [], []
    for sym, p in P.items():
        d = p[0]
        e = sig[sym][name].reindex(d.index).fillna(0.0).to_numpy()
        sh = np.zeros(len(d)) if noshort else np.where(d.g.to_numpy() < 0, 1 - e, 0.0)
        eq, _, _ = K.sim(p, fc, sc, spot_t=e, short_t=sh)
        eqs.append(eq)
        i0 = int(np.searchsorted(d.index, pd.Timestamp(K.START)))
        de = np.abs(np.diff(e[i0 - 1:]))
        yrs = (len(d) - i0) / 365.25
        chg.append((de > 0).sum() / yrs)
        turn.append(de.sum() / yrs)
    return K.evaluate(sum(eqs) / len(eqs)), float(np.mean(chg)), float(np.mean(turn))


def line(n, ev, hv, sp, chg, turn):
    return (f"{n:14s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f}"
            f" | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}% | 견고성 확인 {hv['확인 기간']['배']:.2f}배 {hv['확인 기간']['샤프']:.2f}"
            f" | 현물만 {sp['전체']['배']:5.1f}배 · 확인 {sp['확인 기간']['배']:.2f}배 | 한 해 {chg:.0f}번 · Σ|Δe| {turn:.1f}")


def main():
    P = K.load()
    sig = {sym: signals(sym) for sym in P}
    for sym, p in P.items():  # 다시 만든 e 가 꾸러미의 e 와 같은지
        d = p[0]
        i0 = int(np.searchsorted(d.index, pd.Timestamp(K.START))) - 1
        a, b = sig[sym]["V0"].reindex(d.index).fillna(0.0).to_numpy()[i0:], d.ens.fillna(0.0).to_numpy()[i0:]
        assert np.allclose(a, b), (sym, int((a != b).sum()))
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    names = list(sig["BTC"])
    R = {}
    for n in names:
        ev, chg, turn = port(P, sig, n, "기본")
        R[n] = dict(기본=ev, 견고성=port(P, sig, n, "견고성")[0], 현물만=port(P, sig, n, "기본", noshort=True)[0], 바뀐횟수=chg, 회전=turn)
        print(line(n, R[n]["기본"], R[n]["견고성"], R[n]["현물만"], chg, turn), flush=True)
    z = port(P, sig, "V0", "기본", zero=True)[0]
    print(f"비용 0 의 V0   | 전체 {z['전체']['배']:.1f}배 {z['전체']['샤프']:.2f} | 찾는 {z['찾는 기간']['배']:.2f}배 | 확인 {z['확인 기간']['배']:.2f}배 {z['확인 기간']['샤프']:.2f}")
    out["비용 0 의 V0"] = z
    # W: 일곱 요일의 가운데와 폭
    W = [R[n] for n in names if n.startswith("W ")]
    med = lambda f: float(np.median([f(r) for r in W]))
    rng = lambda f: (float(min(f(r) for r in W)), float(max(f(r) for r in W)))
    wsum = {k: dict(가운데=med(f), 폭=rng(f)) for k, f in {
        "전체 배": lambda r: r["기본"]["전체"]["배"], "찾는 샤프": lambda r: r["기본"]["찾는 기간"]["샤프"], "찾는 배": lambda r: r["기본"]["찾는 기간"]["배"],
        "확인 샤프": lambda r: r["기본"]["확인 기간"]["샤프"], "확인 배": lambda r: r["기본"]["확인 기간"]["배"], "확인 MDD": lambda r: r["기본"]["확인 기간"]["MDD"],
        "견고성 확인 샤프": lambda r: r["견고성"]["확인 기간"]["샤프"]}.items()}
    print("W 일곱 요일: " + " · ".join(f"{k} {v['가운데']:.2f} ({v['폭'][0]:.2f} ~ {v['폭'][1]:.2f})" for k, v in wsum.items()))
    out["W 요약"] = wsum
    # 판정 단위 8개: 찾는 기간 샤프
    v0 = R["V0"]
    unit = {n: (r["기본"]["찾는 기간"]["샤프"], r["기본"]["확인 기간"]["샤프"], r["기본"]["확인 기간"]["배"], r["기본"]["확인 기간"]["MDD"], r["견고성"]["확인 기간"]["샤프"])
            for n, r in R.items() if n != "V0" and not n.startswith("W ")}
    unit["W 주 단위(가운데)"] = tuple(wsum[k]["가운데"] for k in ("찾는 샤프", "확인 샤프", "확인 배", "확인 MDD", "견고성 확인 샤프"))
    pick = max(unit, key=lambda n: unit[n][0])
    f, cs, cb, cm, hs = unit[pick]
    ok_find = f > v0["기본"]["찾는 기간"]["샤프"]
    ok = ok_find and cs > v0["기본"]["확인 기간"]["샤프"] and cb >= v0["기본"]["확인 기간"]["배"] and cm >= v0["기본"]["확인 기간"]["MDD"] - 0.05 and hs > v0["견고성"]["확인 기간"]["샤프"]
    both = [n for n, u in unit.items() if u[0] > v0["기본"]["찾는 기간"]["샤프"] and u[1] > v0["기본"]["확인 기간"]["샤프"]]
    verdict = "모의 검증 후보" if ok else "기각"
    print(f"고른 칸: {pick} (찾는 기간 샤프 {f:.2f} 대 V0 {v0['기본']['찾는 기간']['샤프']:.2f}) → 확인 기간 샤프 {cs:.2f} · {cb:.2f}배 · MDD {cm * 100:.0f}% · 견고성 샤프 {hs:.2f} → {verdict}")
    print("두 기간 모두 V0 보다 샤프가 높은 단위:", both or "없음")
    out.update(rows=R, 고른칸=pick, 판정=verdict, 두기간모두=both)
    (C.OUT / "loop30.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
