"""LOOP.md 106회차: 손실 뒤 크기 줄이기 — 그림자 평가액이 고점에서 X 넘게 내려오면 절반만 들기.
사용법: python3 scripts/lab/loop106.py   → data/lab/loop106.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop76 as L76
import loopkit as K

FC, SC = K.COSTS["기본"]
SPLIT = "2024-01-01"


def overlay(r, X=0.20, klow=0.5, cost=0.0015, track="그림자"):
    """r: 바탕 봇의 하루 수익. → (덧씌운 하루 수익, 줄여 든 날의 몫, 바꾼 횟수)"""
    x = r.to_numpy()
    k, fee, shadow, actual, peak = 1.0, 0.0, 1.0, 1.0, 1.0
    out, low, sw = np.empty(len(x)), 0, 0
    for t in range(len(x)):
        out[t] = k * x[t] - fee
        fee = 0.0
        low += k < 1
        shadow *= 1 + x[t]
        actual *= 1 + out[t]
        ref = shadow if track == "그림자" else actual
        peak = max(peak, ref)
        dd = ref / peak - 1
        nk = klow if (k == 1.0 and dd <= -X) else (1.0 if (k < 1.0 and dd > -X / 2) else k)
        if nk != k:
            fee, k, sw = cost * abs(nk - k), nk, sw + 1
    return pd.Series(out, index=r.index), low / len(x), sw


def st(r):
    eq = (1 + r).cumprod()
    w = eq.resample("W-MON").last().dropna()
    y1 = (w.shift(-52) / w - 1).dropna()
    return dict(배=float(eq.iloc[-1]), 샤프=float(r.mean() / r.std() * np.sqrt(365)) if r.std() > 0 else 0.0, 낙폭=float((eq / eq.cummax() - 1).min()), 나쁜1년=float(y1.min()) if len(y1) else float("nan"))


def show(tag, name, r, base=None, low=None, sw=None, split=True):
    s = st(r)
    line = f"{tag} {name:26s} | {s['배']:8.2f}배 · 샤프 {s['샤프']:.2f} · 낙폭 {s['낙폭'] * 100:.0f}% · 가장 나쁜 1년 {s['나쁜1년'] * 100:.0f}%"
    if split:
        s["찾는"], s["확인"] = st(r[r.index < SPLIT])["샤프"], st(r[r.index >= SPLIT])["샤프"]
        line += f" · 찾는 {s['찾는']:.2f} · 확인 {s['확인']:.2f}"
    if base is not None:
        line += f" | 바탕의 {s['배'] / base['배'] * 100:.0f}% · 줄여 든 날 {low * 100:.0f}% · 바꾼 횟수 {sw}"
        s.update(대비=s["배"] / base["배"], 줄인날=low, 바꾼횟수=sw)
    print(line, flush=True)
    return s


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    bases = {"숏 없음": sum(K.sim(pk, FC, SC, short_t=np.zeros(len(pk[0])))[0] for pk in P.values()) / 2, "지금 봇": sum(K.sim(pk, FC, SC)[0] for pk in P.values()) / 2}
    reads = {}
    for bn, eq in bases.items():
        r = eq.pct_change().dropna()
        b = show("①", f"{bn} · 바탕", r)
        res = {"바탕": b}
        for name, kw in (("X 20% · 절반(등록)", {}), ("X 15% · 절반", dict(X=0.15)), ("X 25% · 절반", dict(X=0.25)), ("X 30% · 절반", dict(X=0.30)), ("X 20% · 다 내려놓음", dict(klow=0.0)), ("X 20% · 실제 평가액 기준", dict(track="실제"))):
            o, low, sw = overlay(r, **kw)
            res[name] = show("①", f"{bn} · {name}", o, b, low, sw)
        out["rows"][bn] = res
        m = res["X 20% · 절반(등록)"]
        shallow = m["낙폭"] - b["낙폭"] > 0.05
        reads[bn] = "값을 치르지 않는 낙폭 줄이기(후보)" if (shallow and m["샤프"] >= b["샤프"] and m["대비"] >= 0.90) else ("값을 치르는 손잡이" if shallow else "기각 — 하는 일이 없다")
    # 곁들임: 2020 이전
    pb = L76.mkpack(L76.series("BTC"), 0.0)
    r13 = K.sim(pb, FC, SC, start="2013-01-01", short_t=np.zeros(len(pb[0])))[0].pct_change().dropna()
    b = show("②", "BTC 2013 ~ 2019 · 바탕", r13, split=False)
    o, low, sw = overlay(r13)
    old = {"BTC 2013 ~ 2019": dict(바탕=b, 덧씌움=show("②", "BTC 2013 ~ 2019 · X 20% · 절반", o, b, low, sw, split=False))}
    pe = L76.mkpack(L76.series("ETH"), 0.0)
    eq18 = (K.sim(pb, FC, SC, start="2018-03-05", short_t=np.zeros(len(pb[0])))[0] + K.sim(pe, FC, SC, start="2018-03-05", short_t=np.zeros(len(pe[0])))[0]) / 2
    r18 = eq18.pct_change().dropna()
    b = show("②", "BTC · ETH 2018-03 ~ 19 · 바탕", r18, split=False)
    o, low, sw = overlay(r18)
    old["BTC · ETH 2018-03 ~ 2019"] = dict(바탕=b, 덧씌움=show("②", "BTC · ETH 2018-03 ~ 19 · X 20%", o, b, low, sw, split=False))
    out["이전"] = old
    print(f"읽기: {reads}")
    out["읽기"] = reads
    (C.OUT / "loop106.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
