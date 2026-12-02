"""LOOP.md 89회차: 다중 자산 꼴 — 계좌의 USDT 잔고 합이 −2,500 아래면 코인으로 비우기(두 코인 몫을 한 계좌로).
사용법: python3 scripts/lab/loop89.py   → data/lab/loop89.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K

FC, SC = K.COSTS["기본"]
TRIG, LIMIT = -2500.0, -5000.0


def account(P, xs, budget, monthly, trigger, start=K.START):
    """두 코인 몫을 한 계좌로(USDT 단위). → (평가액 곡선(시작 1), USDT 잔고 합 경로, 비운 횟수)"""
    syms = list(P)
    D = {s: P[s][0] for s in syms}
    idx = D[syms[0]].index
    for s in syms[1:]:
        idx = idx.intersection(D[s].index)        # 코인마다 무기한 시작 날이 다르다 — 같이 있는 날만
    A = {s: {k: D[s][k].reindex(idx).to_numpy() for k in ("close", "s_close", "fund")} for s in syms}
    xs = {s: pd.Series(xs[s], index=D[s].index).reindex(idx).to_numpy() for s in syms}
    i0 = int(np.searchsorted(idx, pd.Timestamp(start))) - 1
    st = {s: dict(B=budget / 2 / A[s]["s_close"][i0], q=0.0, U=0.0, x=None) for s in syms}
    eq, us, sweeps = [budget], [0.0], 0
    for i in range(i0, len(idx) - 1):
        tot = sum(v["U"] for v in st.values())
        do = (monthly and idx[i].day == 1 and tot != 0) or (trigger is not None and tot <= trigger)
        if do:
            sweeps += 1
        for s in syms:
            v, a = st[s], A[s]
            F, S = a["close"][i], a["s_close"][i]
            swept = False
            if do and v["U"] != 0:
                v["B"] += (v["U"] - SC * abs(v["U"])) / S
                v["U"], swept = 0.0, True
            E = v["B"] * S + v["U"]
            if E > 0 and (v["x"] is None or xs[s][i] != v["x"] or swept):
                qn = v["B"] - xs[s][i] * E / F
                v["U"] -= FC * abs(qn - v["q"]) * F
                v["q"], v["x"] = qn, xs[s][i]
            j = i + 1
            if v["q"] != 0:
                v["U"] -= v["q"] * (a["close"][j] - F)
                v["U"] += v["q"] * a["close"][j] * a["fund"][j]
        j = i + 1
        eq.append(sum(v["B"] * A[s]["s_close"][j] + v["U"] for s, v in st.items()))
        us.append(sum(v["U"] for v in st.values()))
    ix = idx[i0:]
    return pd.Series(eq, index=ix) / budget, pd.Series(us, index=ix), sweeps


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    X = {"숏 없이": {s: pk[0].ens.fillna(0.0).to_numpy() for s, pk in P.items()}, "숏과 함께": {s: FK.target(pk[0]) for s, pk in P.items()}}
    ok = {}
    for form, xs in X.items():
        for budget in (1416.0, 5000.0, 20000.0):
            ref = account(P, xs, budget, True, None)
            for name, (m, tr) in {"달마다만(88회차)": (True, None), "R1 크기로만": (False, TRIG), "R2 달마다 + 크기로": (True, TRIG)}.items():
                eq, us, n = account(P, xs, budget, m, tr)
                ev = K.evaluate(eq)
                below = int((us < LIMIT).sum())
                row = dict(전체=ev["전체"]["배"], 샤프=ev["전체"]["샤프"], MDD=ev["전체"]["MDD"], 확인샤프=ev["확인 기간"]["샤프"], 문턱아래날=below, 가장깊음=float(us.min()), 가장큼=float(us.max()), 비운횟수=n, 대비=float(eq.iloc[-1] / ref[0].iloc[-1]),
                           처음=str(us[us < LIMIT].index[0].date()) if below else None, 마지막평가액=float(eq.iloc[-1] * budget))
                out["rows"][f"{form} · {budget:.0f} · {name}"] = row
                print(f"{form} · 예산 {budget:>6,.0f} · {name:14s} | {row['전체']:5.1f}배 {row['샤프']:.2f} {row['MDD'] * 100:.0f}% · 확인 {row['확인샤프']:.2f} | 문턱 아래 {below:4d}일" + (f"(처음 {row['처음']})" if below else "") + f" · 가장 깊은 잔고 {row['가장깊음']:>10,.0f} · 가장 큰 잔고 {row['가장큼']:>10,.0f} · 비운 횟수 {n:4d} · 달마다만 대비 {row['대비'] * 100:.0f}% · 마지막 평가액 {row['마지막평가액']:>10,.0f} USDT", flush=True)
                if name.startswith("R2"):
                    ok[form, budget] = below == 0 and row["대비"] >= 0.97
    read = "지금 예산에서는 크기로 비우면 된다" if ok["숏 없이", 1416.0] and ok["숏과 함께", 1416.0] else "지금 예산에서도 모자란다"
    print(f"읽기: {read} | R2 가 문턱 아래 0일 · 평가액 97% 이상인 칸: " + " · ".join(f"{f} {b:.0f} {'○' if v else '×'}" for (f, b), v in ok.items()))
    out["읽기"] = dict(읽기=read, 칸={f"{f} · {b:.0f}": bool(v) for (f, b), v in ok.items()})
    (C.OUT / "loop89.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
