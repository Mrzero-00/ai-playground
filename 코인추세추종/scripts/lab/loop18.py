"""LOOP.md 18회차: 굳기 재기 2 — 현물 신호의 이동평균 기간을 통째로 늘이고 줄인다(배수 0.5 ~ 2).
사용법: python3 scripts/lab/loop18.py   → data/lab/loop18.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K

SCALES = (0.5, 0.75, 1.0, 1.5, 2.0)
BASE = (20, 50, 100, 200)


def signal(sym, k):
    c = pd.read_csv(C.ML / f"spot_{sym}.csv", parse_dates=["date"], index_col="date").close.astype(float)
    ns = [int(round(n * k)) for n in BASE]
    return sum((c > c.rolling(n).mean()).astype(float) for n in ns) / len(ns), ns


def port(packs, k, noshort=False, **kw):
    fc, sc = K.COSTS["기본"]
    eqs = []
    for s, p in packs.items():
        d = p[0]
        x = signal(s, k)[0].reindex(d.index).ffill().fillna(0.0).to_numpy()
        eqs.append(K.sim(p, fc, sc, spot_t=x, short_t=np.zeros(len(d)) if noshort else (1 - x) * (d.g.to_numpy() < 0), **kw)[0])
    return K.evaluate(sum(eqs) / len(eqs))


def main():
    P = K.load()
    M = {s: K.intraday_pack(P[s][0], K.spot1m(s)) for s in P}
    hold = sum(p[0].s_close[p[0].index >= "2019-12-31"] / p[0].s_close.asof(pd.Timestamp("2019-12-31")) for p in P.values()) / 2
    hv = K.evaluate(hold)
    out = {"made": datetime.now().isoformat(timespec="seconds"), "그냥 보유": hv, "rows": {}, "읽기": {}}
    print(f"그냥 보유 | 전체 {hv['전체']['배']:.1f}배 {hv['전체']['샤프']:.2f} | 찾는 {hv['찾는 기간']['배']:.2f}배 | 확인 {hv['확인 기간']['배']:.2f}배 {hv['확인 기간']['샤프']:.2f}")
    for bn, packs, kw in (("현물 봇(숏 없음)", P, dict(noshort=True)), ("V0", P, {}), ("추적 7%", M, dict(trail=0.07))):
        rows = {}
        for k in SCALES:
            ev = port(packs, k, **kw)
            ns = signal("BTC", k)[1]
            rows[k] = ev
            out["rows"][f"{bn} · × {k:g}"] = dict(기간=ns, **ev)
            print(f"[{bn}] × {k:<4g} SMA {ns} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f}"
                  f" | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}% | 해 " + " ".join(f"{x * 100:+.0f}" for x in ev["해"].values()), flush=True)
        vals = [rows[k]["전체"]["배"] for k in SCALES]
        now, med = rows[1.0]["전체"]["배"], float(np.median(vals))
        rank = 1 + sum(v > now for v in vals)
        above = sum(v > hv["전체"]["배"] for v in vals)
        read = "기간에 굳다" if (med >= 0.7 * now and above == len(SCALES)) else ("값 하나에 기댄다" if (rank == 1 and med < 0.7 * now) else "가운데")
        out["읽기"][bn] = dict(지금=now, 가운데=med, 가장낮음=min(vals), 가장높음=max(vals), 순위=rank, 보유보다높은칸=above, 확인기간=[rows[k]["확인 기간"]["배"] for k in SCALES], 읽기=read)
        print(f"[{bn}] 지금 {now:.1f}배 · 다섯 칸 {min(vals):.1f} ~ {max(vals):.1f}배(가운데 {med:.1f} = 지금의 {med / now * 100:.0f}%) · 지금 값 {rank}번째 · 그냥 보유보다 높은 칸 {above}/5 → {read}")
    (C.OUT / "loop18.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
