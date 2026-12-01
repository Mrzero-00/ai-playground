"""LOOP.md 14회차: 코인 사이 모멘텀(시장 중립 롱숏, 주 단위). 사용법: python3 scripts/lab/loop14.py → data/lab/loop14.json"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K

COINS = ["BTC", "ETH", "BNB", "XRP", "ADA", "LTC", "TRX", "ETC", "LINK", "DOGE", "XLM", "SOL"]
T0, SPLIT = "2020-10-01", "2024-01-01"
GRID = [(L, k) for L in (7, 14, 28) for k in (2, 3, 4)]


def data():
    px, fd = {}, {}
    for s in COINS:
        c = pd.read_csv(C.ML / f"perp_{s}.csv", parse_dates=["date"], index_col="date").close.astype(float)
        f = pd.read_csv(C.ML / f"funding_{s}.csv", parse_dates=["time"])
        day = (f.time - pd.Timedelta(seconds=1)).dt.tz_localize(None).dt.normalize()
        px[s], fd[s] = c[c.index <= K.END], f.groupby(day).rate.sum()
    px = pd.DataFrame(px)
    return px, pd.DataFrame(fd).reindex(px.index).fillna(0.0)


def run(px, fd, L, k, cost):
    ret = px.pct_change()
    mom = px / px.shift(L) - 1
    W = pd.DataFrame(np.nan, index=px.index, columns=px.columns)
    for t in px.index[px.index.weekday == 0]:
        m = mom.loc[t].dropna()
        w = pd.Series(0.0, index=px.columns)
        if len(m) >= 2 * k:
            o = m.sort_values()
            w[o.index[-k:]], w[o.index[:k]] = 0.5 / k, -0.5 / k
        W.loc[t] = w
    W = W.ffill().fillna(0.0)
    Wp = W.shift().fillna(0.0)
    r = (Wp * (ret.fillna(0.0) - fd)).sum(axis=1) - cost * W.diff().abs().sum(axis=1).shift().fillna(0.0)
    r = r[r.index >= T0]
    return (1 + r).cumprod(), float(W.diff().abs().sum(axis=1)[W.index >= T0].sum())


def st(eq, a, b):
    e = eq[(eq.index >= pd.Timestamp(a) - pd.Timedelta(days=1)) & (eq.index <= b)]
    return K.stats(e)


def main():
    px, fd = data()
    rows = {}
    for L, k in GRID:
        eq, turn = run(px, fd, L, k, 0.001)
        h = run(px, fd, L, k, 0.0025)[0]
        g = run(px, fd, L, k, 0.0)[0]
        r = {"전체": st(eq, T0, K.END), "찾는 기간": st(eq, T0, "2023-12-31"), "확인 기간": st(eq, SPLIT, K.END), "견고성 확인": st(h, SPLIT, K.END), "비용 전 전체": st(g, T0, K.END), "회전": turn}
        ends = {y: float(eq[eq.index.year == y].iloc[-1]) for y in range(2020, 2027)}
        r["해"] = {str(y): ends[y] / (ends[y - 1] if y > 2020 else 1.0) - 1 for y in ends}
        rows[f"L {L} · k {k}"] = r
        print(f"L {L:2d} k {k} | 전체 {r['전체']['배']:.2f}배 연 {r['전체']['연복리'] * 100:+5.1f}% 샤프 {r['전체']['샤프']:+.2f} MDD {r['전체']['MDD'] * 100:.0f}% (비용 전 연 {r['비용 전 전체']['연복리'] * 100:+.1f}%)"
              f" | 찾는 연 {r['찾는 기간']['연복리'] * 100:+5.1f}% {r['찾는 기간']['샤프']:+.2f} | 확인 연 {r['확인 기간']['연복리'] * 100:+5.1f}% {r['확인 기간']['샤프']:+.2f} MDD {r['확인 기간']['MDD'] * 100:.0f}%"
              f" | 견고성 확인 연 {r['견고성 확인']['연복리'] * 100:+.1f}% | 해 " + " ".join(f"{x * 100:+.0f}" for x in r["해"].values()), flush=True)
    good = [n for n, r in rows.items() if all(r[s]["연복리"] > 0 and r[s]["샤프"] > 0.5 for s in ("찾는 기간", "확인 기간"))]
    pick = max(rows, key=lambda n: rows[n]["찾는 기간"]["샤프"])
    a = rows[pick]
    ok = bool(len(good) >= 5 and a["확인 기간"]["연복리"] > 0 and a["확인 기간"]["샤프"] > 0.5 and a["견고성 확인"]["연복리"] > 0)
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": rows, "두 기간 모두 + · 샤프 > 0.5": good, "고른 칸": pick, "통과": ok}
    (C.OUT / "loop14.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("두 기간 모두 연 + · 샤프 > 0.5:", good or "없음", "| 고른 칸:", pick, f"→ 확인 연 {a['확인 기간']['연복리'] * 100:+.1f}% 샤프 {a['확인 기간']['샤프']:+.2f} →", "통과" if ok else "기각")


if __name__ == "__main__":
    main()
