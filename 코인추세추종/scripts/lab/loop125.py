"""LOOP.md 125회차: 지금 같은 자리(현물 0 · 두 코인 모두 숏)에서 시작한 앞날의 분포 — 구간 · 7/30/90일 뒤 · 숏 손절 5% · 36칸.
사용법: python3 scripts/lab/loop125.py   → data/lab/loop125.json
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
SPLIT = "2024-01-01"
HS = (7, 30, 90)


def q(x):
    x = np.asarray(x, float)
    return dict(가운데=float(np.median(x)), p5=float(np.quantile(x, 0.05)), p95=float(np.quantile(x, 0.95)), 최저=float(x.min()), 손실몫=float((x < 0).mean()), n=int(len(x)))


def main():
    P = FK.load()
    e = {s: pk[0].ens.fillna(0.0) for s, pk in P.items()}

    def frame(cell, sl=None):
        eqs, S = {}, None
        for s, pk in P.items():
            bear = pd.Series(hyst(ztrail(pk[0].close, cell[0]).to_numpy(), cell[1], cell[2]) < 0, index=pk[0].index)
            eqs[s] = K.sim(pk, FC, SC, short_t=((1 - e[s]) * bear).to_numpy(), **({"sl": sl} if sl else {}))[0]
            st = (e[s] == 0) & bear
            S = st if S is None else (S.reindex(st.index, fill_value=False) & st)
        eq = (eqs["BTC"] + eqs["ETH"]) / 2
        return eq, S.reindex(eq.index, fill_value=False), {s: (e[s].reindex(eq.index), pd.Series(hyst(ztrail(P[s][0].close, cell[0]).to_numpy(), cell[1], cell[2]) < 0, index=P[s][0].index).reindex(eq.index)) for s in P}

    def fwd(eq, S, h):
        r = (eq.shift(-h) / eq - 1)[S].dropna()
        return r

    eq, S, sig = frame(NOW)
    eq_sl = frame(NOW, sl=0.05)[0]
    out = {"made": datetime.now().isoformat(timespec="seconds"), "S날": int(S.sum()), "전체날": int(len(S))}
    print(f"자리 S(현물 0 · 두 코인 숏)인 날 {int(S.sum())}/{len(S)}일({S.mean() * 100:.0f}%) — 찾는 기간 {int(S[S.index < SPLIT].sum())}일 · 확인 기간 {int(S[S.index >= SPLIT].sum())}일")
    # 1. 구간
    idx, v = S.index, S.to_numpy()
    eps, i = [], 0
    while i < len(v):
        if v[i]:
            j = i
            while j + 1 < len(v) and v[j + 1]:
                j += 1
            k = min(j + 1, len(v) - 1)
            why = []
            for s in sig:
                if sig[s][0].iloc[k] > 0:
                    why.append(f"{s} 현물 비중이 올라옴")
                if not sig[s][1].iloc[k]:
                    why.append(f"{s} 하락장이 끝남")
            eps.append(dict(처음=str(idx[i].date()), 끝=str(idx[k].date()), 날=j - i + 1, 수익=float(eq.iloc[k] / eq.iloc[i] - 1), 손절둔꼴=float(eq_sl.iloc[k] / eq_sl.iloc[i] - 1), 끝난까닭=" · ".join(why) if why else "자료 끝"))
            i = j + 1
        else:
            i += 1
    R = np.array([x["수익"] for x in eps])
    L = np.array([x["날"] for x in eps])
    out["구간"] = eps
    print(f"① 구간 {len(eps)}개 · 길이 가운데 {np.median(L):.0f}일(가장 긴 {L.max()}일) · 이익으로 끝난 구간 {(R > 0).mean() * 100:.0f}% · 구간 수익 가운데 {np.median(R) * 100:+.1f}% · 평균 {R.mean() * 100:+.1f}% · 가장 좋은 {R.max() * 100:+.1f}% · 가장 나쁜 {R.min() * 100:+.1f}%")
    for x in sorted(eps, key=lambda z: z["수익"])[:4] + sorted(eps, key=lambda z: -z["수익"])[:3]:
        print(f"   {x['처음']} ~ {x['끝']}({x['날']}일): {x['수익'] * 100:+.1f}%(손절 5% 둔 꼴 {x['손절둔꼴'] * 100:+.1f}%) — {x['끝난까닭']}")
    ends = pd.Series([w.split(" · ")[0].split(" ", 1)[1] if x["끝난까닭"] != "자료 끝" else "자료 끝" for x in eps for w in [x["끝난까닭"]]]).value_counts().to_dict()
    print("   끝난 까닭(첫 번째로 적힌 것): " + " · ".join(f"{k} {v}" for k, v in ends.items()))
    # 2. 앞날
    out["앞날"] = {}
    for h in HS:
        a, b = fwd(eq, S, h), fwd(eq_sl, S, h)
        row = dict(전체=q(a), 찾는=q(a[a.index < SPLIT]), 확인=q(a[a.index >= SPLIT]), 손절=q(b))
        out["앞날"][str(h)] = row
        print(f"② {h}일 뒤 | 전체 가운데 {row['전체']['가운데'] * 100:+.1f}% · 5 ~ 95% {row['전체']['p5'] * 100:+.1f} ~ {row['전체']['p95'] * 100:+.1f}% · 가장 나쁜 {row['전체']['최저'] * 100:+.1f}% · 손실인 날 {row['전체']['손실몫'] * 100:.0f}% | 찾는 기간 {row['찾는']['가운데'] * 100:+.1f}%({row['찾는']['p5'] * 100:+.1f} ~ {row['찾는']['p95'] * 100:+.1f}%) · 확인 기간 {row['확인']['가운데'] * 100:+.1f}%({row['확인']['p5'] * 100:+.1f} ~ {row['확인']['p95'] * 100:+.1f}%) | 손절 5% 둔 꼴 가운데 {row['손절']['가운데'] * 100:+.1f}% · 아래 5% {row['손절']['p5'] * 100:+.1f}% · 가장 나쁜 {row['손절']['최저'] * 100:+.1f}%", flush=True)
    # 3. 36칸
    pool, per = [], []
    for c in GRID:
        qe, qs, _ = frame(c)
        r = fwd(qe, qs, 30)
        if len(r):
            pool.append(r.to_numpy())
            per.append(float(np.quantile(r, 0.05)))
    allr = np.concatenate(pool)
    out["36칸"] = dict(q(allr), 칸마다_p5=[float(min(per)), float(np.median(per)), float(max(per))])
    print(f"③ 36칸 모음 · 30일 뒤: 가운데 {np.median(allr) * 100:+.1f}% · 아래 5% {np.quantile(allr, 0.05) * 100:+.1f}% · 가장 나쁜 {allr.min() * 100:+.1f}% · 손실인 날 {(allr < 0).mean() * 100:.0f}% | 칸마다 아래 5%: {min(per) * 100:+.1f} ~ {max(per) * 100:+.1f}%(가운데 {np.median(per) * 100:+.1f}%)")
    p5 = out["앞날"]["30"]["전체"]["p5"]
    read = (f"이 자리의 꼬리는 깊다(30일 뒤 아래 5% {p5 * 100:+.1f}%) — 숏 손절 5% 를 두면 {out['앞날']['30']['손절']['p5'] * 100:+.1f}%" if p5 < -0.15 else f"이 자리의 꼬리는 얕다(30일 뒤 아래 5% {p5 * 100:+.1f}%)")
    print("읽기: " + read)
    out["읽기"] = read
    (C.OUT / "loop125.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
