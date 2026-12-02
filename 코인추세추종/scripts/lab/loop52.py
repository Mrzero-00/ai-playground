"""LOOP.md 52회차: 변동성 배수의 굳기 — 하루 판단 시각(일봉을 0 · 4 · 8 · 12 · 16 · 20시 UTC 에 끊기).
사용법: python3 scripts/lab/loop52.py   → data/lab/loop52.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K
from loop35 import kpath
from regime3 import hyst, ztrail

START = "2021-01-01"
SP = {"전체": (START, K.END), "찾는 기간": (START, "2023-12-31"), "확인 기간": ("2024-01-01", K.END)}
NS = (20, 50, 100, 200)
CELLS = {"σ* 60% · N 30": (0.6, 30), "σ* 60% · N 60": (0.6, 60)}


def pack(sym, hour):
    """일봉을 hour 시(UTC)에 끊은 꾸러미(시각을 hour 만큼 당겨 놓고 하루로 묶는다). 신호는 무기한 종가."""
    sh = pd.Timedelta(hours=hour)
    h = pd.read_csv(C.ML / f"perp1h_{sym}.csv", parse_dates=["time"], index_col="time")[["open", "high", "low", "close"]].astype(float)
    h = h[~h.index.duplicated()].sort_index()
    h = h[h.index < pd.Timestamp(K.END) + pd.Timedelta(days=1)]
    h.index = h.index - sh
    b = h.resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    f = pd.read_csv(C.ML / f"funding_{sym}.csv")
    ft = (pd.to_datetime(f.time, utc=True).dt.tz_localize(None) - sh - pd.Timedelta(seconds=1)).dt.floor("1D")
    m = K.spot1m(sym)
    m.index = m.index - sh
    s = m.resample("1D").agg({"high": "max", "low": "min"})
    d = pd.DataFrame({"close": b.close})
    d["fund"] = f.rate.astype(float).groupby(ft.values).sum().reindex(b.index).fillna(0.0)
    d["s_high"], d["s_low"] = s.high.reindex(b.index), s.low.reindex(b.index)
    d["ens"] = sum((b.close > b.close.rolling(n, min_periods=n).mean()).astype(float) for n in NS) / len(NS)
    d["g"] = hyst(ztrail(b.close, 30).to_numpy())
    grp = h.index.floor("1D")
    return (d, h.open.tolist(), h.high.tolist(), h.low.tolist(), np.searchsorted(grp, b.index, "left"), np.searchsorted(grp, b.index, "right"))


def run(packs, cell=None):
    fc = K.COSTS["기본"][0]
    eqs = []
    for p in packs.values():
        x = FK.target(p[0], 1.0, 1.0)
        if cell:
            x = kpath(p[0], *cell) * x
        eqs.append(FK.simf(p, x, fc, start=START)[0])
    port = sum(eqs) / len(eqs)
    return {n: K.stats(port[(port.index >= pd.Timestamp(a) - pd.Timedelta(days=1)) & (port.index <= b)]) for n, (a, b) in SP.items()}


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    wins = {c: 0 for c in CELLS}
    shallow = {c: 0 for c in CELLS}
    for hour in (0, 4, 8, 12, 16, 20):
        packs = {s: pack(s, hour) for s in ("BTC", "ETH")}
        f1 = run(packs)
        row = {"F1 꼴": f1}
        line = f"{hour:2d}시 | F1 꼴 {f1['전체']['배']:5.2f}배 {f1['전체']['샤프']:.2f} {f1['전체']['MDD'] * 100:.0f}% (찾는 {f1['찾는 기간']['샤프']:.2f} · 확인 {f1['확인 기간']['샤프']:.2f})"
        for c, cell in CELLS.items():
            v = run(packs, cell)
            row[c] = v
            ok = v["찾는 기간"]["샤프"] > f1["찾는 기간"]["샤프"] and v["확인 기간"]["샤프"] > f1["확인 기간"]["샤프"]
            wins[c] += ok
            shallow[c] += v["전체"]["MDD"] > f1["전체"]["MDD"]
            line += f" | {c} {v['전체']['배']:5.2f}배 {v['전체']['샤프']:.2f} {v['전체']['MDD'] * 100:.0f}% (찾는 {v['찾는 기간']['샤프']:.2f} · 확인 {v['확인 기간']['샤프']:.2f}){' ✓' if ok else ''}"
        out["rows"][hour] = row
        print(line, flush=True)
    reads = {c: ("시각에 굳다" if n >= 5 else ("대체로 그렇다" if n >= 3 else "시각에 기댄다")) for c, n in wins.items()}
    out.update(이긴시각=wins, 낙폭얕은시각=shallow, 읽기=reads)
    print("두 기간 모두 F1 꼴 위인 시각 수:", wins, "· 낙폭이 얕아진 시각 수:", shallow, "→", reads)
    (C.OUT / "loop52.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
