"""LOOP.md 65회차: 지금 봇 V0 의 BTC · ETH 몫 나눔 — 달마다 반반 · 변동성 반비례(60 · 90일) · 한 코인만. 몫 안의 매매는 V0 그대로.
사용법: python3 scripts/lab/loop65.py   → data/lab/loop65.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K


def blend(R, target, cost):
    """R 코인 몫의 하루 수익(날짜 × 코인). target(날짜) → 그날의 목표 비중 배열 또는 None(되돌리지 않음). 달마다 1일에 되돌린다."""
    w = np.array([0.5, 0.5])
    eq, out, avg = 1.0, [], []
    idx, X = R.index, R.to_numpy()
    for t in range(len(idx)):
        if t > 0 and idx[t].day == 1:
            tg = target(t)
            if tg is not None:
                eq *= 1 - cost * np.abs(tg - w).sum() / 2
                w = tg.copy()
        g = w * (1 + X[t])
        eq *= g.sum()
        w = g / g.sum()
        out.append(eq)
        avg.append(w[0])
    return pd.Series(out, index=idx), float(np.mean(avg))


def main():
    P = K.load()
    R = {}
    for cn in ("기본", "견고성"):
        fc, sc = K.COSTS[cn]
        R[cn] = pd.DataFrame({s: K.sim(p, fc, sc)[0].pct_change().fillna(0.0) for s, p in P.items()})[["BTC", "ETH"]]
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}

    def iv(n, r):
        sd = r.rolling(n).std().to_numpy()
        def f(t):
            s = sd[t - 1]
            if not np.all(np.isfinite(s)) or (s <= 0).any():
                return np.array([0.5, 0.5])
            x = 1 / s
            return x / x.sum()
        return f

    forms = {"V0(반반, 되돌리지 않음)": lambda r: (lambda t: None), "R50 달마다 반반": lambda r: (lambda t: np.array([0.5, 0.5])), "IV60 변동성 반비례": lambda r: iv(60, r), "IV90 변동성 반비례": lambda r: iv(90, r),
             "B100 BTC 만": lambda r: (lambda t: np.array([1.0, 0.0])), "E100 ETH 만": lambda r: (lambda t: np.array([0.0, 1.0]))}
    res = {}
    for name, mk in forms.items():
        row = {}
        for cn, cost in (("기본", 0.0015), ("견고성", 0.0030)):
            r = R[cn]
            if name.startswith(("B100", "E100")):
                eq = (1 + r["BTC" if name.startswith("B") else "ETH"]).cumprod()
                wb = 1.0 if name.startswith("B") else 0.0
            else:
                eq, wb = blend(r, mk(r), cost)
            eq = pd.concat([pd.Series([1.0], index=[eq.index[0] - pd.Timedelta(days=1)]), eq]) if False else eq
            row[cn] = K.evaluate(eq)
            row["BTC비중"] = wb
        res[name] = row
        ev, hv = row["기본"], row["견고성"]
        print(f"{name:22s} | 평균 BTC 비중 {row['BTC비중']:.2f} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}%"
              f" | 견고성 확인 {hv['확인 기간']['샤프']:.2f} | 해 " + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()), flush=True)
    out["rows"] = res
    v0 = res["V0(반반, 되돌리지 않음)"]
    cand = {n: r for n, r in res.items() if n.startswith("IV")}
    pick = max(cand, key=lambda n: cand[n]["기본"]["찾는 기간"]["샤프"])
    r = cand[pick]
    conds = dict(확인샤프=r["기본"]["확인 기간"]["샤프"] > v0["기본"]["확인 기간"]["샤프"], 확인평가액=r["기본"]["확인 기간"]["배"] >= v0["기본"]["확인 기간"]["배"], 낙폭=r["기본"]["전체"]["MDD"] >= v0["기본"]["전체"]["MDD"] - 0.05,
                 견고성=r["견고성"]["확인 기간"]["샤프"] > v0["견고성"]["확인 기간"]["샤프"])
    verdict = "모의 검증 후보" if all(conds.values()) else "기각"
    print(f"고른 칸: {pick} → {conds} → {verdict}")
    out.update(고른칸=pick, 조건=conds, 판정=verdict)
    (C.OUT / "loop65.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
