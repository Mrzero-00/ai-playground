"""LOOP.md 123회차: 손실 한도(−50%)에 걸린 순간의 모습으로 '멀쩡한데 걸린 것' 과 '깨진 것' 을 가를 수 있는가.
사용법: python3 scripts/lab/loop123.py   → data/lab/loop123.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop116 as L16
import loopkit as K
from loop15 import GRID
from regime3 import hyst, ztrail

FC, SC = K.COSTS["기본"]
X = 0.5
FEATS = ("고점에서 걸린 날까지(일)", "걸리기 앞 1년 수익", "가장 가파른 30일", "시작에서 걸린 날까지(일)")


def halts(R):
    """R (길 × 날) → 걸린 길마다 [고점부터 날수, 앞 1년 수익, 가장 가파른 30일, 시작부터 날수], 걸린 날."""
    E = np.cumprod(1 + R, axis=1)
    pk = np.maximum.accumulate(E, axis=1)
    hit = E < pk * (1 - X)
    out, days = [], np.full(len(R), -1)
    for i in range(len(R)):
        if not hit[i].any():
            continue
        h = int(np.argmax(hit[i]))
        days[i] = h
        e = np.concatenate([[1.0], E[i, :h + 1]])                     # 시작 값 1 을 앞에 둔다
        top = int(np.argmax(e))
        seg = e[top:]
        r30 = min((seg[j] / seg[max(0, j - 30)] - 1) for j in range(1, len(seg)))
        out.append([len(e) - 1 - top, e[-1] / e[max(0, len(e) - 1 - 365)] - 1, r30, h + 1])
    return np.array(out), days


def auc(pos, neg):
    x = pd.Series(np.concatenate([pos, neg])).rank().to_numpy()
    return float((x[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def main():
    P = FK.load()
    e = {s: pk[0].ens.fillna(0.0).to_numpy() for s, pk in P.items()}

    def v0(cell):
        return sum(K.sim(pk, FC, SC, short_t=(1 - e[s]) * (hyst(ztrail(pk[0].close, cell[0]).to_numpy(), cell[1], cell[2]) < 0))[0] for s, pk in P.items()) / 2

    cells = [v0(c).pct_change().dropna().to_numpy() for c in GRID]
    rng = np.random.default_rng(116)
    worlds = {"A": lambda x: x, "B": lambda x: x - x.mean(), "C": lambda x: x - x.mean() - 0.30 / 365}
    F, D = {}, {}
    for wn, f in worlds.items():
        R = np.vstack([L16.paths(f(x), 56, rng) for x in cells])
        F[wn], D[wn] = halts(R)
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    # 1. 언제 걸리나
    yr = {w: [float(((D[w] >= 365 * k) & (D[w] < 365 * (k + 1))).mean()) for k in range(5)] for w in D}
    out["해마다"] = yr
    for w in yr:
        print(f"① 세상 {w}: 처음 걸리는 해 1 ~ 5년째 " + " · ".join(f"{v * 100:.0f}%" for v in yr[w]) + f" · 5년 안 {sum(yr[w]) * 100:.0f}%")
    print("   그 해에 걸렸을 때 깨진 쪽을 가리키는 비: C ÷ A " + " · ".join(f"{c / a:.1f}" for c, a in zip(yr["C"], yr["A"])) + " | B ÷ A " + " · ".join(f"{b / a:.1f}" for b, a in zip(yr["B"], yr["A"])))
    # 2. 걸린 순간의 모습
    out["모습"], aucs = {}, {}
    for j, name in enumerate(FEATS):
        q = {w: [float(np.quantile(F[w][:, j], p)) for p in (0.25, 0.5, 0.75)] for w in F}
        ac, ab = auc(F["C"][:, j], F["A"][:, j]), auc(F["B"][:, j], F["A"][:, j])
        aucs[name] = max(ac, 1 - ac)
        out["모습"][name] = dict(분포=q, AUC_C=ac, AUC_B=ab)
        pct = j in (1, 2)
        fmt = (lambda v: f"{v * 100:+.0f}%") if pct else (lambda v: f"{v:.0f}")
        print(f"② {name}: " + " | ".join(f"{w} 가운데 {fmt(q[w][1])}({fmt(q[w][0])} ~ {fmt(q[w][2])})" for w in q) + f" | 가르는 힘 A 대 C {max(ac, 1 - ac):.2f}({'C 가 큼' if ac > 0.5 else 'C 가 작음'}) · A 대 B {max(ab, 1 - ab):.2f}")
    # 3. 지나간 길
    H, _ = halts(np.vstack(cells))
    print(f"③ 지나간 길(걸린 {len(H)}칸): " + " · ".join(f"{name} 가운데 {(np.median(H[:, j]) * 100 if j in (1, 2) else np.median(H[:, j])):+.0f}{'%' if j in (1, 2) else ''}" for j, name in enumerate(FEATS)))
    pos = {name: dict(A=float((F["A"][:, j] < np.median(H[:, j])).mean()), C=float((F["C"][:, j] < np.median(H[:, j])).mean())) for j, name in enumerate(FEATS)}
    print("   그 가운데 값의 자리(그보다 작은 길의 몫): " + " · ".join(f"{k} A {v['A'] * 100:.0f}% · C {v['C'] * 100:.0f}%" for k, v in pos.items()))
    out["지나간길"] = dict(가운데=[float(np.median(H[:, j])) for j in range(4)], 자리=pos, 칸=int(len(H)))
    best = max(aucs, key=aucs.get)
    read = (f"걸린 모습으로 어느 정도 가를 수 있다 — 볼 것의 목록에 넣는다({best} {aucs[best]:.2f})" if aucs[best] >= 0.75 else f"수익 곡선만으로는 못 가른다(가장 나은 것 {best} {aucs[best]:.2f}) — 볼 것은 곡선 바깥")
    print("읽기: " + read)
    out.update(읽기=read, AUC=aucs)
    (C.OUT / "loop123.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
