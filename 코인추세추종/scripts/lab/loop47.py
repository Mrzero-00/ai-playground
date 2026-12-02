"""LOOP.md 47회차: 선물만 — 판단 주기(4시간 · 12시간 · 하루 · 주). 무기한 1시간봉을 묶어 판단 봉을 만들고 신호는 무기한 종가로 잰다.
사용법: python3 scripts/lab/loop47.py   → data/lab/loop47.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K
from regime3 import hyst, ztrail

START = "2021-01-01"
SP = {"전체": (START, K.END), "찾는 기간": (START, "2023-12-31"), "확인 기간": ("2024-01-01", K.END)}
NS = (20, 50, 100, 200)


def pack(sym, rule, mult):
    """rule 로 묶은 판단 봉 꾸러미. mult = 신호 길이에 곱할 봉 수(하루 1 · 12시간 2 · 4시간 6, 빠른 꼴은 1)."""
    h = pd.read_csv(C.ML / f"perp1h_{sym}.csv", parse_dates=["time"], index_col="time")[["open", "high", "low", "close"]].astype(float)
    h = h[~h.index.duplicated()].sort_index()
    h = h[h.index < pd.Timestamp(K.END) + pd.Timedelta(days=1)]
    b = h.resample(rule).agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    f = pd.read_csv(C.ML / f"funding_{sym}.csv")
    ft = (pd.to_datetime(f.time, utc=True).dt.tz_localize(None) - pd.Timedelta(seconds=1)).dt.floor(rule)
    m = K.spot1m(sym)
    s = m.resample(rule).agg({"high": "max", "low": "min"})
    d = pd.DataFrame({"close": b.close})
    d["fund"] = f.rate.astype(float).groupby(ft.values).sum().reindex(b.index).fillna(0.0)
    d["s_high"], d["s_low"] = s.high.reindex(b.index), s.low.reindex(b.index)
    d["ens"] = sum((b.close > b.close.rolling(n * mult, min_periods=n * mult).mean()).astype(float) for n in NS) / len(NS)
    d["g"] = hyst(ztrail(b.close, 30 * mult).to_numpy())
    grp = h.index.floor(rule)
    return (d, h.open.tolist(), h.high.tolist(), h.low.tolist(), np.searchsorted(grp, b.index, "left"), np.searchsorted(grp, b.index, "right"))


def weekly(d, x, wd):
    out, cur = np.zeros(len(x)), 0.0
    for i, day in enumerate(d.index.weekday):
        if day == wd:
            cur = x[i]
        out[i] = cur
    return out


def run(packs, cost="기본", wd=None):
    fc = K.COSTS[cost][0]
    eqs, turn = [], []
    for p in packs.values():
        x = FK.target(p[0], 1.0, 1.0)
        if wd is not None:
            x = weekly(p[0], x, wd)
        eq, cnt, liq = FK.simf(p, x, fc, start=START)
        eqs.append(eq.resample("1D").last().dropna())
        turn.append(cnt["회전"])
    port = sum(eqs) / len(eqs)
    yrs = (port.index[-1] - port.index[0]).days / 365
    st = {n: K.stats(port[(port.index >= pd.Timestamp(a) - pd.Timedelta(days=1)) & (port.index <= b)]) for n, (a, b) in SP.items()}
    ends = {y: float(port[port.index.year == y].iloc[-1]) for y in range(2020, 2027) if (port.index.year == y).any()}
    yr = {str(y): ends[y] / (ends[y - 1] if (y - 1) in ends else float(port.iloc[0])) - 1 for y in range(2021, 2027)}
    return st, yr, float(np.mean(turn) / yrs)


def show(n, st, hv, yr, turn):
    print(f"{n:14s} | 전체 {st['전체']['배']:5.2f}배 {st['전체']['샤프']:.2f} {st['전체']['MDD'] * 100:.0f}% | 찾는 {st['찾는 기간']['배']:.2f}배 {st['찾는 기간']['샤프']:.2f} | 확인 {st['확인 기간']['배']:.2f}배 {st['확인 기간']['샤프']:.2f} {st['확인 기간']['MDD'] * 100:.0f}%"
          f" | 견고성 전체 {hv['전체']['샤프']:.2f} 확인 {hv['확인 기간']['배']:.2f}배 {hv['확인 기간']['샤프']:.2f} | 회전 {turn:.0f} | 해 " + " ".join(f"{v * 100:+.0f}" for v in yr.values()), flush=True)


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    R = {}
    for name, rule, mult in (("D 하루", "1D", 1), ("H12 12시간", "12h", 2), ("H4 4시간", "4h", 6), ("H4f 4시간 빠른 꼴", "4h", 1)):
        packs = {s: pack(s, rule, mult) for s in ("BTC", "ETH")}
        st, yr, turn = run(packs)
        hv = run(packs, "견고성")[0]
        R[name] = dict(기본=st, 견고성=hv, 해=yr, 회전=turn)
        show(name, st, hv, yr, turn)
        if name == "D 하루":
            dp = packs
    W = []
    for wd in range(7):
        st, yr, turn = run(dp, wd=wd)
        hv = run(dp, "견고성", wd=wd)[0]
        W.append(dict(기본=st, 견고성=hv, 해=yr, 회전=turn))
        show(f"W {'월화수목금토일'[wd]}", st, hv, yr, turn)
    med = lambda f: float(np.median([f(w) for w in W]))
    R["W 주(가운데)"] = dict(기본={sp: {k: med(lambda w: w["기본"][sp][k]) for k in ("배", "샤프", "MDD")} for sp in SP}, 견고성={sp: {k: med(lambda w: w["견고성"][sp][k]) for k in ("배", "샤프", "MDD")} for sp in SP},
                         해={y: med(lambda w: w["해"][y]) for y in W[0]["해"]}, 회전=med(lambda w: w["회전"]))
    show("W 주(가운데)", R["W 주(가운데)"]["기본"], R["W 주(가운데)"]["견고성"], R["W 주(가운데)"]["해"], R["W 주(가운데)"]["회전"])
    out["rows"], out["W"] = R, W
    base = R["D 하루"]
    cand = {n: r for n, r in R.items() if n != "D 하루"}
    pick = max(cand, key=lambda n: cand[n]["기본"]["찾는 기간"]["샤프"])
    r = cand[pick]
    conds = dict(확인샤프=r["기본"]["확인 기간"]["샤프"] > base["기본"]["확인 기간"]["샤프"], 확인평가액=r["기본"]["확인 기간"]["배"] >= base["기본"]["확인 기간"]["배"],
                 낙폭=r["기본"]["전체"]["MDD"] >= base["기본"]["전체"]["MDD"] - 0.05, 견고성=r["견고성"]["확인 기간"]["샤프"] > base["견고성"]["확인 기간"]["샤프"])
    verdict = "선물만 가운데 낫다(판단 주기)" if all(conds.values()) else "기각"
    print(f"고른 꼴: {pick} (찾는 기간 샤프 {r['기본']['찾는 기간']['샤프']:.2f} · D {base['기본']['찾는 기간']['샤프']:.2f}) → {conds} → {verdict}")
    out.update(고른꼴=pick, 조건=conds, 판정=verdict)
    (C.OUT / "loop47.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
