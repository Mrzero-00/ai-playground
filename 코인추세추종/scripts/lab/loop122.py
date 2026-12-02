"""LOOP.md 122회차: BTC 추세 거르개는 판단이 늦어도 남는가 — 모든 판단이 d 일 늦음 · 거르개만 늦음 · 긴 표본.
사용법: python3 scripts/lab/loop122.py   → data/lab/loop122.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop103 as L3
import loop118 as L8
import loopkit as K

FC, SC = K.COSTS["기본"]


def late(w, d):
    if d == 0:
        return w
    out = np.zeros_like(w)
    out[d:] = w[:-d]
    return out


def main():
    P = FK.load()
    e = {s: pk[0].ens.fillna(0.0).to_numpy() for s, pk in P.items()}
    idx = {s: pk[0].index for s, pk in P.items()}
    eb = L3.on(pd.Series(e["BTC"], index=idx["BTC"]), idx["ETH"])

    def port(wb, we):
        eq = (K.sim(P["BTC"], FC, SC, spot_t=wb, short_t=np.zeros(len(wb)))[0] + K.sim(P["ETH"], FC, SC, spot_t=we, short_t=np.zeros(len(we)))[0]) / 2
        ev = K.evaluate(eq)
        return {k: ev["전체"][k] for k in ("배", "샤프", "MDD")} | {"찾는": ev["찾는 기간"]["샤프"], "확인": ev["확인 기간"]["샤프"]}

    out = {"made": datetime.now().isoformat(timespec="seconds"), "가": {}, "나": {}, "다": {}}
    for d in (0, 1, 2, 3):
        n = port(late(e["BTC"], d), late(e["ETH"], d))
        m = port(late(e["BTC"], d), late(np.minimum(e["ETH"], eb), d))
        out["가"][str(d)] = dict(N=n, M1=m, 차이=m["샤프"] - n["샤프"])
        print(f"(가) 모든 판단이 {d}일 늦음 | N {n['배']:5.1f}배 · {n['샤프']:.3f} · {n['MDD'] * 100:.0f}% | M1 {m['배']:5.1f}배 · {m['샤프']:.3f} · {m['MDD'] * 100:.0f}% | 샤프 차이 {m['샤프'] - n['샤프']:+.3f}(찾는 {m['찾는'] - n['찾는']:+.2f} · 확인 {m['확인'] - n['확인']:+.2f})", flush=True)
    n0 = out["가"]["0"]["N"]
    for d in (1, 2, 3, 5):
        m = port(e["BTC"], np.minimum(e["ETH"], late(eb, d)))
        out["나"][str(d)] = dict(M1=m, 차이=m["샤프"] - n0["샤프"])
        print(f"(나) 거르개만 {d}일 늦음 | M1 {m['배']:5.1f}배 · {m['샤프']:.3f} · {m['MDD'] * 100:.0f}% | N 대비 샤프 차이 {m['샤프'] - n0['샤프']:+.3f}", flush=True)
    eth = L8.px("ETH")
    btc = L8.px("BTC").reindex(eth.index).ffill()
    eN, eB = L8.ens(eth), L8.ens(btc)
    span = (eth.index >= "2016-03-01") & (eth.index <= "2026-11-22")
    for d in (0, 1, 2, 3):
        wn, wm = eN.shift(d).fillna(0.0), np.minimum(eN, eB).shift(d).fillna(0.0)
        n, m = L8.st(L8.bot(eth, wn)[span]), L8.st(L8.bot(eth, wm)[span])
        out["다"][str(d)] = dict(N=n, M1=m, 차이=m["샤프"] - n["샤프"])
        print(f"(다) 긴 표본 · 모든 판단이 {d}일 늦음 | N {n['배']:7.0f}배 · {n['샤프']:.3f} · {n['낙폭'] * 100:.0f}% | M1 {m['배']:7.0f}배 · {m['샤프']:.3f} · {m['낙폭'] * 100:.0f}% | 샤프 차이 {m['샤프'] - n['샤프']:+.3f}", flush=True)
    ok = all(out[k][str(d)]["차이"] > 0 and out[k][str(d)]["차이"] >= 0.5 * out[k]["0"]["차이"] for k in ("가", "다") for d in (1, 2, 3))
    bad = [f"({k}) {d}일" for k in ("가", "다") for d in (1, 2, 3) if not (out[k][str(d)]["차이"] > 0 and out[k][str(d)]["차이"] >= 0.5 * out[k]["0"]["차이"])]
    read = "판단이 늦어도 남는다 — 하루 어긋남의 잡음에 기대지 않는다" if ok else "숏 다리처럼 시각에 기댄다: " + " · ".join(bad)
    print("읽기: " + read)
    out["읽기"] = read
    (C.OUT / "loop122.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
