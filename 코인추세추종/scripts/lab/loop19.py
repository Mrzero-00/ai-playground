"""LOOP.md 19회차: 굳기 재기 3 — 하루 판단 시각. 일봉을 UTC 0 · 4 · 8 · 12 · 16 · 20시에 끊어 다시 만들어 돌린다.
현물 값은 무기한 종가로 대신한다(2020 이전 장중 현물 자료가 없다). 2020-07-01 시작.
사용법: python3 scripts/lab/loop19.py   → data/lab/loop19.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K
from indicators import sma
from regime3 import hyst, ztrail

T0 = "2020-07-01"
HOURS = (0, 4, 8, 12, 16, 20)
AGG = {"open": "first", "high": "max", "low": "min", "close": "last"}


def build(sym, h, m1):
    off = pd.Timedelta(hours=h)
    x = pd.read_csv(C.ML / f"perp1h_{sym}.csv", parse_dates=["time"], index_col="time")[["open", "high", "low", "close"]].astype(float)
    x = x[~x.index.duplicated()].sort_index()
    x.index = x.index - off
    d = x.resample("1D").agg(AGG).dropna()
    d = d[d.index <= K.END]
    f = pd.read_csv(C.ML / f"funding_{sym}.csv", parse_dates=["time"])
    day = (f.time.dt.tz_localize(None) - pd.Timedelta(seconds=1) - off).dt.normalize()
    d["fund"] = f.groupby(day).rate.sum().reindex(d.index).fillna(0.0)
    d["s_close"], d["s_high"] = d.close, d.high
    d["ens"] = sum((d.close > sma(d.close, n)).astype(float) for n in (20, 50, 100, 200)) / 4
    d["g"] = hyst(ztrail(d.close, 30))
    K.add_atr(d)
    m = m1.copy()
    m.index = m.index - off
    return K.intraday_pack(d, m)


def main():
    fc, sc = K.COSTS["기본"]
    m1 = {s: K.spot1m(s) for s in ("BTC", "ETH")}
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}, "읽기": {}}
    P = K.load()
    std = sum(K.sim(p, fc, sc, start=T0)[0] for p in P.values()) / 2
    print(f"평소 틀(현물 종가) V0, {T0} 시작: {std.iloc[-1]:.2f}배 · 샤프 {K.stats(std)['샤프']:.2f}")
    out["평소 틀 V0"] = K.stats(std)
    res = {}
    for h in HOURS:
        packs = {s: build(s, h, m1[s]) for s in ("BTC", "ETH")}
        for bn, kw in (("현물 봇(숏 없음)", "noshort"), ("V0", {}), ("추적 7%", dict(trail=0.07))):
            eqs = []
            for s, p in packs.items():
                k2 = dict(short_t=np.zeros(len(p[0]))) if kw == "noshort" else dict(kw)
                eqs.append(K.sim(p, fc, sc, start=T0, **k2)[0])
            eq = sum(eqs) / 2
            st, late = K.stats(eq), K.stats(eq[eq.index >= "2023-12-31"])
            res[(bn, h)] = dict(전체=st, 뒤2024=late)
            out["rows"][f"{bn} · {h}시"] = res[(bn, h)]
            print(f"[{bn}] {h:2d}시 UTC ({(h + 9) % 24:02d}시 KST) | 전체 {st['배']:5.1f}배 연 {st['연복리'] * 100:+.0f}% 샤프 {st['샤프']:.2f} MDD {st['MDD'] * 100:.0f}% | 2024 뒤 {late['배']:.2f}배 {late['샤프']:.2f}", flush=True)
    for bn in ("현물 봇(숏 없음)", "V0", "추적 7%"):
        v = [res[(bn, h)]["전체"]["배"] for h in HOURS]
        now, med = v[0], float(np.median(v))
        rank = 1 + sum(x > now for x in v)
        read = "시각에 굳다" if med >= 0.7 * now else ("시각 하나에 기댄다" if rank == 1 else "가운데")
        out["읽기"][bn] = dict(영시=now, 가운데=med, 가장낮음=min(v), 가장높음=max(v), 순위=rank, 뒤2024=[res[(bn, h)]["뒤2024"]["배"] for h in HOURS], 읽기=read)
        print(f"[{bn}] 0시 {now:.1f}배 · 여섯 시각 {min(v):.1f} ~ {max(v):.1f}배(가운데 {med:.1f} = 0시의 {med / now * 100:.0f}%) · 0시는 {rank}번째 → {read}")
    (C.OUT / "loop19.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
