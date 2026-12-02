"""LOOP.md 116회차: 손실 한도(고점 대비 −X 면 정리하고 멈춤)에 걸린 뒤 다시 켜는 기준 — 다시 뽑은 5년 길 · 세상 셋.
사용법: python3 scripts/lab/loop116.py   → data/lab/loop116.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K
from loop15 import GRID, NOW
from regime3 import hyst, ztrail

FC, SC = K.COSTS["기본"]
T, BLOCK, COST = 365 * 5, 20, 0.0015
RULES = [("한도 없음", ("없음", 0)), ("다시 안 켬", ("안켬", 0)), ("30일 뒤", ("날", 30)), ("90일 뒤", ("날", 90)), ("180일 뒤", ("날", 180)), ("365일 뒤", ("날", 365)),
         ("그림자 바닥 +20%", ("바닥", 0.2)), ("그림자 바닥 +30%", ("바닥", 0.3)), ("그림자 바닥 +50%", ("바닥", 0.5)), ("그림자 100일 새 고점", ("고점", 100)), ("그림자 200일 새 고점", ("고점", 200))]


def paths(x, n, rng):
    nb = int(np.ceil(T / BLOCK))
    st = rng.integers(0, len(x) - BLOCK + 1, (n, nb))
    idx = (st[:, :, None] + np.arange(BLOCK)[None, None, :]).reshape(n, -1)[:, :T]
    return x[idx]


def simulate(R, X, rule, cost=COST):
    """R (길 × 날) 하루 수익. → 끝 평가액, 최대 낙폭, 걸린 적 있는지, 걸린 횟수."""
    n, days = R.shape
    kind, val = rule
    Sh = np.cumprod(1 + R, axis=1)
    roll = pd.DataFrame(Sh.T).rolling(val, min_periods=1).max().shift(1).to_numpy().T if kind == "고점" else None
    E, peak, low = np.ones(n), np.ones(n), np.ones(n)
    halted, ever = np.zeros(n, bool), np.zeros(n, bool)
    hd, nh = np.zeros(n, int), np.zeros(n, int)
    runpk, mdd = np.ones(n), np.zeros(n)
    for t in range(days):
        act = ~halted
        E = np.where(act, E * (1 + R[:, t]), E)
        peak = np.where(act, np.maximum(peak, E), peak)
        trip = act & (E < peak * (1 - X)) if kind != "없음" else np.zeros(n, bool)
        E = np.where(trip, E * (1 - cost), E)
        h = halted.copy()
        halted |= trip
        low = np.where(trip, Sh[:, t], np.where(h, np.minimum(low, Sh[:, t]), low))
        hd = np.where(trip, 0, np.where(h, hd + 1, hd))
        ever |= trip
        nh += trip
        if kind == "날":
            cond = hd >= val
        elif kind == "바닥":
            cond = Sh[:, t] >= low * (1 + val)
        elif kind == "고점":
            cond = Sh[:, t] > roll[:, t]
        else:
            cond = np.zeros(n, bool)
        re = h & cond
        E = np.where(re, E * (1 - cost), E)
        peak = np.where(re, E, peak)
        halted &= ~re
        runpk = np.maximum(runpk, E)
        mdd = np.minimum(mdd, E / runpk - 1)
    return E, mdd, ever, nh


def table(R, X):
    base = simulate(R, X, ("없음", 0))[0]
    rows = {}
    for name, rule in RULES:
        E, mdd, ever, nh = simulate(R, X, rule)
        hit = ever if ever.any() else np.ones(len(E), bool)
        rows[name] = dict(가운데=float(np.median(E)), 아래5=float(np.quantile(E, 0.05)), 평균=float(E.mean()), 낙폭가운데=float(np.median(mdd)), 낙폭나쁜5=float(np.quantile(mdd, 0.05)), 걸린몫=float(ever.mean()),
                          걸린길_비=float(np.median(E[hit] / base[hit])), 걸린길_나음=float((E[hit] > base[hit]).mean()), 걸린횟수=float(nh[hit].mean()))
    return rows


def main():
    P = FK.load()
    e = {s: pk[0].ens.fillna(0.0).to_numpy() for s, pk in P.items()}

    def v0(cell):
        return sum(K.sim(pk, FC, SC, short_t=(1 - e[s]) * (hyst(ztrail(pk[0].close, cell[0]).to_numpy(), cell[1], cell[2]) < 0))[0] for s, pk in P.items()) / 2

    cells = [v0(c).pct_change().dropna().to_numpy() for c in GRID]
    now = v0(NOW).pct_change().dropna().to_numpy()
    rng = np.random.default_rng(116)
    pools = {"(가) 지금 값": [now], "(나) 36칸 모음": cells}
    worlds = {"(A) 그대로": lambda x: x, "(B) 평균 0": lambda x: x - x.mean(), "(C) 깨짐(평균 0 에서 연 −30%)": lambda x: x - x.mean() - 0.30 / 365}
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    for pn, src in pools.items():
        per = 2000 // len(src) + (1 if len(src) > 1 else 0)
        for wn, f in worlds.items():
            R = np.vstack([paths(f(x), per, rng) for x in src])
            for X in (0.5, 0.6):
                rows = table(R, X)
                out["rows"][f"{pn} · {wn} · X {int(X * 100)}%"] = rows
                if X == 0.5 or pn.startswith("(나)"):
                    print(f"[{pn} · {wn} · 한도 {int(X * 100)}% · {len(R)}길]")
                    for name, v in rows.items():
                        print(f"   {name:16s} 끝 평가액 가운데 {v['가운데']:6.2f}배 · 아래 5% {v['아래5']:5.2f}배 | 낙폭 가운데 {v['낙폭가운데'] * 100:4.0f}% · 나쁜 5% {v['낙폭나쁜5'] * 100:4.0f}% | 걸린 길 {v['걸린몫'] * 100:3.0f}% — 그 길에서 한도 없음 대비 {v['걸린길_비'] * 100:4.0f}% · 나은 길 {v['걸린길_나음'] * 100:3.0f}% · 걸린 횟수 {v['걸린횟수']:.1f}", flush=True)
    # 지나간 길: 36칸의 실제 곡선
    H = np.vstack(cells)
    hist = table(H, 0.5)
    out["지나간길"] = hist
    print("[지나간 길 — 36칸의 실제 곡선 · 한도 50%]")
    for name, v in hist.items():
        print(f"   {name:16s} 끝 평가액 가운데 {v['가운데']:6.2f}배 · 낙폭 가운데 {v['낙폭가운데'] * 100:4.0f}% | 걸린 칸 {v['걸린몫'] * 36:.0f}/36 — 그 칸에서 한도 없음 대비 {v['걸린길_비'] * 100:4.0f}% · 나은 칸 {v['걸린길_나음'] * 100:3.0f}%")
    A, Cw = out["rows"]["(나) 36칸 모음 · (A) 그대로 · X 50%"], out["rows"]["(나) 36칸 모음 · (C) 깨짐(평균 0 에서 연 −30%) · X 50%"]
    good = []
    for name, _ in RULES[2:]:
        keep = A[name]["가운데"] >= 0.95 * A["한도 없음"]["가운데"]
        lift, full = Cw[name]["아래5"] - Cw["한도 없음"]["아래5"], Cw["다시 안 켬"]["아래5"] - Cw["한도 없음"]["아래5"]
        if keep and lift > 0 and lift >= 0.5 * full:
            good.append(name)
        print(f"읽기 {name}: (A) 가운데 {A[name]['가운데'] / A['한도 없음']['가운데'] * 100:.0f}% · (C) 아래 5% 올림 {lift:+.3f}(다시 안 켬 {full:+.3f}) → {'쓸 만함' if name in good else '아님'}")
    read = ("쓸 만한 기준: " + " · ".join(good)) if good else "맞바꿈 — 손잡이"
    print("읽기: " + read)
    out.update(읽기=read, 쓸만한=good)
    (C.OUT / "loop116.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
