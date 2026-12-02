"""LOOP.md 133회차: '신호는 해외 값 · 거래는 원화 값' 을 넓은 코인에 — 업비트 원화 일봉 × 바이낸스 무기한 일봉.
사용법: python3 scripts/lab/loop133.py   → data/lab/loop133.json
"""
import json
import os
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
from loop72 import boot_diff

DATA = C.ML.parent
A, B, SPLIT, COST = "2021-01-01", "2026-11-15", "2024-01-01", 0.0010


def sh(r):
    return float(r.mean() / r.std() * np.sqrt(365)) if len(r) > 30 and r.std() > 0 else 0.0


def main():
    krw = {f[4:-4] for f in os.listdir(DATA) if f.startswith("KRW-") and f.endswith(".csv")}
    perp = {f[5:-4] for f in os.listdir(C.ML) if f.startswith("perp_") and f.endswith(".csv")}
    coins, RU, RX = [], {}, {}
    for s in sorted((krw & perp) - {"BTC", "ETH"}):
        u = pd.read_csv(DATA / f"KRW-{s}.csv", parse_dates=["date"], index_col="date").close.astype(float)
        b = pd.read_csv(C.ML / f"perp_{s}.csv", parse_dates=["date"], index_col="date").close.astype(float)
        if not (u.index[0] <= pd.Timestamp("2020-07-01") and b.index[0] <= pd.Timestamp("2021-01-01") and u.index[-1] >= pd.Timestamp(B) and b.index[-1] >= pd.Timestamp(B)):
            continue
        u = u[~u.index.duplicated()]
        b = b[~b.index.duplicated()].reindex(u.index).ffill()
        wu, wx = C.ensemble(u).fillna(0.0), C.ensemble(b).fillna(0.0)
        r = u.pct_change().fillna(0.0)
        RU[s] = (wu.shift(1).fillna(0.0) * r - COST * wu.diff().abs().fillna(0.0))[A:B]
        RX[s] = (wx.shift(1).fillna(0.0) * r - COST * wx.diff().abs().fillna(0.0))[A:B]
        coins.append(s)
    out = {"made": datetime.now().isoformat(timespec="seconds"), "코인": {}, "수": len(coins)}
    print(f"코인 {len(coins)}개: " + " ".join(coins))
    d = {"전체": [], "찾는": [], "확인": []}
    for s in coins:
        a, x = RU[s], RX[s]
        row = dict(전체=sh(x) - sh(a), 찾는=sh(x[:SPLIT]) - sh(a[:SPLIT]), 확인=sh(x[SPLIT:]) - sh(a[SPLIT:]), U=sh(a), X=sh(x), 배U=float((1 + a).prod()), 배X=float((1 + x).prod()))
        out["코인"][s] = row
        for k in d:
            d[k].append(row[k])
    for k, v in d.items():
        v = np.array(v)
        print(f"샤프 차이(X − U) · {k}: X 가 높은 코인 {(v > 0).mean() * 100:.0f}%({int((v > 0).sum())}/{len(v)}) · 가운데 {np.median(v):+.3f} · 평균 {v.mean():+.3f} · 25 ~ 75% {np.quantile(v, 0.25):+.3f} ~ {np.quantile(v, 0.75):+.3f}")
    both = float(np.mean([(out["코인"][s]["찾는"] > 0) and (out["코인"][s]["확인"] > 0) for s in coins]))
    print(f"두 기간 모두 X 가 높은 코인 {both * 100:.0f}%")
    bu, bx = pd.DataFrame(RU).mean(axis=1), pd.DataFrame(RX).mean(axis=1)
    rows = {}
    for name, (a, b_) in {"전체": (A, B), "찾는 기간": (A, "2023-12-31"), "확인 기간": (SPLIT, B)}.items():
        bd = boot_diff(bx[a:b_], bu[a:b_])
        rows[name] = dict(U=sh(bu[a:b_]), X=sh(bx[a:b_]), 차이=bd, 배U=float((1 + bu[a:b_]).prod()), 배X=float((1 + bx[a:b_]).prod()))
        print(f"같은 비중 묶음 · {name}: U {sh(bu[a:b_]):.3f}({rows[name]['배U']:.2f}배) · X {sh(bx[a:b_]):.3f}({rows[name]['배X']:.2f}배) · 차이 {bd['차이']:+.3f} [{bd['아래']:+.3f}, {bd['위']:+.3f}] (+ {bd['양수비율'] * 100:.0f}%)")
    out["묶음"] = rows
    fr = {k: float((np.array(v) > 0).mean()) for k, v in d.items()}
    ok = fr["찾는"] > 0.6 and fr["확인"] > 0.6 and rows["전체"]["차이"]["아래"] > 0
    read = "넓은 코인에서도 같은 쪽 — 여섯째 굳기를 넘는다" if ok else "BTC · ETH 밖에서는 굳지 않다"
    best = sorted(coins, key=lambda s: -out["코인"][s]["전체"])
    print("X 가 가장 나은 코인: " + " · ".join(f"{s} {out['코인'][s]['전체']:+.2f}" for s in best[:6]) + " | 가장 못한 코인: " + " · ".join(f"{s} {out['코인'][s]['전체']:+.2f}" for s in best[-6:]))
    print("읽기: " + read)
    out.update(읽기=read, 높은몫=fr, 둘다=both)
    (C.OUT / "loop133.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
