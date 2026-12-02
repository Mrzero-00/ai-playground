"""LOOP.md 128회차: 원화 시장의 덤(127회차 33.9 대 16.5배)은 사고파는 날의 시차인가 웃돈의 느린 흐름인가.
사용법: python3 scripts/lab/loop128.py   → data/lab/loop128.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K
from loop82 import wk_sharpe
from loop122 import late

COST = 0.0010
DATA = C.ML.parent
END = "2026-11-22"
SYMS = ("BTC", "ETH")


def pack_from(close, high=None, ens=None):
    out = pd.DataFrame(index=close.index)
    out["close"] = out["s_close"] = close
    out["s_high"] = close if high is None else high
    out["ens"] = C.ensemble(close) if ens is None else ens
    out["g"], out["fund"] = 0.0, 0.0
    z = np.zeros(len(out), int)
    return (out, [], [], [], z, z)


def run(packs, d=0):
    return sum(K.sim(pk, 0.0, COST, spot_t=late(pk[0].ens.fillna(0.0).to_numpy(), d), short_t=np.zeros(len(pk[0])))[0] for pk in packs.values()) / 2


def stat(eq):
    ev = K.evaluate(eq)
    return dict(배=ev["전체"]["배"], 주샤프=float(wk_sharpe(eq)), MDD=ev["전체"]["MDD"], 확인배=ev["확인 기간"]["배"])


def main():
    raw = {s: pd.read_csv(DATA / f"KRW-{s}.csv", parse_dates=["date"], index_col="date")[["high", "close"]].astype(float) for s in SYMS}
    idx = raw["BTC"].index.intersection(raw["ETH"].index)
    idx = idx[idx <= END]
    up = {s: raw[s].reindex(idx) for s in SYMS}
    # 바이낸스 현물 종가(USDT) — 평균선 준비 기간이 있도록 현물 파일 전체에서 읽는다(꾸러미의 s_close 는 2019-09 뒤부터라 모자란다)
    bn = {s: pd.read_csv(C.ML / f"spot_{s}.csv", parse_dates=["date"], index_col="date").close.astype(float).reindex(idx).ffill() for s in SYMS}
    I = (up["BTC"].close / bn["BTC"]).ffill()                                         # 암묵 환율
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    U = {s: pack_from(up[s].close, up[s].high) for s in SYMS}
    B = {s: pack_from(bn[s]) for s in SYMS}                                           # 바이낸스 값(USDT)으로 같은 틀

    def add(name, eq):
        out["rows"][name] = v = stat(eq)
        print(f"{name:44s} | {v['배']:5.1f}배 · 주 단위 샤프 {v['주샤프']:.2f} · 낙폭 {v['MDD'] * 100:.0f}% · 확인 기간 {v['확인배']:.2f}배", flush=True)
        return v

    # 1. 늦음
    for d in (0, 1, 2):
        a = add(f"업비트 꼴 · {d}일 늦음", run(U, d))
        eqb = run(B, d)
        b = add(f"바이낸스 꼴 → 원화 · {d}일 늦음", eqb * I.reindex(eqb.index) / I.reindex(eqb.index).iloc[0])
        out["rows"][f"비 · {d}일"] = a["배"] / b["배"]
        print(f"   → 업비트 ÷ 바이낸스 {a['배'] / b['배']:.2f}배")
    # 2. 가르기: 바이낸스 값 × 고른 암묵 환율
    for n in (7, 30):
        Is = I.rolling(n, min_periods=1).mean()
        S = {s: pack_from(bn[s] * Is) for s in SYMS}
        add(f"바이낸스 값 × 지난 {n}일 평균 암묵 환율", run(S))
    # 3. 신호의 몫: 신호는 바이낸스, 거래는 업비트
    X = {s: pack_from(up[s].close, up[s].high, ens=C.ensemble(bn[s])) for s in SYMS}
    add("신호는 바이낸스 값 · 거래는 업비트 값", run(X))
    Y = {s: pack_from(bn[s], ens=C.ensemble(up[s].close)) for s in SYMS}
    eqy = run(Y)
    add("신호는 업비트 값 · 거래는 바이낸스 값 → 원화", eqy * I.reindex(eqy.index) / I.reindex(eqy.index).iloc[0])
    r1 = out["rows"]["비 · 1일"]
    read = "덤은 늦어도 남는다 — 웃돈의 느린 흐름에서 온다" if r1 >= 1.5 else f"덤은 종가에 바로 사고팔 때만 잡힌다 — 실전에서는 줄어든다(하루 늦으면 {r1:.2f}배)"
    print("읽기: " + read)
    out["읽기"] = read
    (C.OUT / "loop128.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
