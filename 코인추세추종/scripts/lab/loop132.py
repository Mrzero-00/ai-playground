"""LOOP.md 132회차: 원화 시장의 숏 없는 봇에 덧붙임(신호를 해외 값으로 · BTC 추세 거르개 · 달마다 반반)을 함께 얹은 표.
사용법: python3 scripts/lab/loop132.py   → data/lab/loop132.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loop65 as L65
import loopkit as K
from loop82 import wk_sharpe
from loop128 import pack_from

DATA = C.ML.parent
END = "2026-11-22"
SYMS = ("BTC", "ETH")


def main():
    raw = {s: pd.read_csv(DATA / f"KRW-{s}.csv", parse_dates=["date"], index_col="date")[["high", "close"]].astype(float) for s in SYMS}
    idx = raw["BTC"].index.intersection(raw["ETH"].index)
    idx = idx[idx <= END]
    up = {s: raw[s].reindex(idx) for s in SYMS}
    bn = {s: pd.read_csv(C.ML / f"spot_{s}.csv", parse_dates=["date"], index_col="date").close.astype(float).reindex(idx).ffill() for s in SYMS}
    E = {"업비트": {s: C.ensemble(up[s].close).fillna(0.0).to_numpy() for s in SYMS}, "바이낸스": {s: C.ensemble(bn[s]).fillna(0.0).to_numpy() for s in SYMS}}
    PK = {s: pack_from(up[s].close, up[s].high) for s in SYMS}

    def port(sig, filt, rebal, cost):
        w = {"BTC": E[sig]["BTC"], "ETH": np.minimum(E[sig]["ETH"], E[sig]["BTC"]) if filt else E[sig]["ETH"]}
        eqs = {s: K.sim(PK[s], 0.0, cost, spot_t=w[s], short_t=np.zeros(len(idx)))[0] for s in SYMS}
        if not rebal:
            return (eqs["BTC"] + eqs["ETH"]) / 2
        R = pd.DataFrame({s: q.pct_change().fillna(0.0) for s, q in eqs.items()})[["BTC", "ETH"]]
        return L65.blend(R, lambda t: np.array([0.5, 0.5]), cost)[0]

    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    for cost in (0.0010, 0.0025):
        for rebal in (False, True):
            for filt in (False, True):
                for sig in ("업비트", "바이낸스"):
                    eq = port(sig, filt, rebal, cost)
                    ev = K.evaluate(eq)
                    name = f"비용 {cost * 100:.2f}% · 신호 {sig} · {'거르개' if filt else '거르개 없음'} · {'반반' if rebal else '맞추지 않음'}"
                    out["rows"][name] = v = dict(배=ev["전체"]["배"], 샤프=ev["전체"]["샤프"], 주샤프=float(wk_sharpe(eq)), MDD=ev["전체"]["MDD"], 찾는=ev["찾는 기간"]["샤프"], 확인=ev["확인 기간"]["샤프"], 확인배=ev["확인 기간"]["배"])
                    print(f"{name:48s} | {v['배']:5.1f}배 · {v['샤프']:.3f}(주 {v['주샤프']:.2f}) · {v['MDD'] * 100:.0f}% · 찾는 {v['찾는']:.2f} · 확인 {v['확인']:.2f}({v['확인배']:.2f}배)", flush=True)
    R = out["rows"]

    def gain(cost, filt, rebal):
        k = lambda sig: f"비용 {cost * 100:.2f}% · 신호 {sig} · {'거르개' if filt else '거르개 없음'} · {'반반' if rebal else '맞추지 않음'}"
        return R[k("바이낸스")]["샤프"] - R[k("업비트")]["샤프"]

    g0 = gain(0.0010, False, False)
    gs = {f"{'거르개' if f else '거르개 없음'} · {'반반' if r else '맞추지 않음'}": gain(0.0010, f, r) for f in (False, True) for r in (False, True)}
    add = all(v >= 0.7 * g0 for v in gs.values())
    base = R["비용 0.25% · 신호 업비트 · 거르개 없음 · 맞추지 않음"]
    full = R["비용 0.25% · 신호 바이낸스 · 거르개 · 반반"]
    shape = full["샤프"] > base["샤프"] and full["MDD"] > base["MDD"]
    print("신호를 해외 값으로 본 덤(샤프 차이, 비용 0.10%): " + " · ".join(f"{k} {v:+.3f}" for k, v in gs.items()) + f" → {'더해진다' if add else '겹친다'}")
    print(f"셋을 다 얹은 꼴(비용 0.25%): {full['배']:.1f}배 · {full['샤프']:.2f} · {full['MDD'] * 100:.0f}% 대 맨 꼴 {base['배']:.1f}배 · {base['샤프']:.2f} · {base['MDD'] * 100:.0f}% → {'물러설 자리의 꼴' if shape else '맨 꼴보다 낫지 않다'}")
    out.update(덤=gs, 더해짐=bool(add), 꼴=bool(shape))
    (C.OUT / "loop132.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
