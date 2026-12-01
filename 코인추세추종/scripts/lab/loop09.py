"""LOOP.md 9회차: (가) 수수료 민감도 (나) 금(PAXG) 몫. 사용법: python3 scripts/lab/loop09.py → data/lab/loop09.json"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K
from indicators import sma

FEES = {"기본 (0.10 · 0.15%)": (0.001, 0.0015), "BNB 로 냄 (0.095 · 0.125%)": (0.00095, 0.00125), "수수료만 (0.05 · 0.10%)": (0.0005, 0.001),
        "수수료만 + BNB (0.045 · 0.075%)": (0.00045, 0.00075), "견고성 (0.25 · 0.30%)": (0.0025, 0.003)}
T0 = "2021-04-01"


def gold_pack():
    sp = pd.read_csv(C.ML / "spot_PAXG.csv", parse_dates=["date"], index_col="date")[["open", "high", "low", "close"]].astype(float)
    d = sp[sp.index <= K.END].copy()
    d["s_close"], d["s_high"], d["fund"], d["g"] = d.close, d.high, 0.0, 0
    d["ens"] = sum((d.close > sma(d.close, n)).astype(float) for n in (20, 50, 100, 200)) / 4
    return K.intraday_pack(K.add_atr(d), pd.DataFrame({"open": [], "high": [], "low": []}, index=pd.DatetimeIndex([])))


def span(eq, a, b):
    return K.stats(eq[(eq.index >= pd.Timestamp(a) - pd.Timedelta(days=1)) & (eq.index <= b)])


def main():
    P = K.load()
    M = {s: K.intraday_pack(P[s][0], K.spot1m(s)) for s in P}
    out = {"made": datetime.now().isoformat(timespec="seconds"), "수수료": {}, "금": {}}
    print("== (가) 수수료 민감도 (2020-01-01 ~ 2026-11-22): 전체 배 · 연복리 · 샤프 / 확인 기간 배")
    for name, (fc, sc) in FEES.items():
        row = {}
        for cell, packs, kw in (("V0", P, {}), ("추적 7%", M, dict(trail=0.07))):
            eq = sum(K.sim(p, fc, sc, **kw)[0] for p in packs.values()) / len(packs)
            ev = K.evaluate(eq)
            row[cell] = {"전체": ev["전체"], "확인 기간": ev["확인 기간"]}
        out["수수료"][name] = row
        print(f"   {name:30s} V0 {row['V0']['전체']['배']:5.1f}배 연 {row['V0']['전체']['연복리'] * 100:+.1f}% {row['V0']['전체']['샤프']:.2f} / {row['V0']['확인 기간']['배']:.2f}배 | 추적 7% {row['추적 7%']['전체']['배']:5.1f}배 연 {row['추적 7%']['전체']['연복리'] * 100:+.1f}% {row['추적 7%']['전체']['샤프']:.2f} / {row['추적 7%']['확인 기간']['배']:.2f}배", flush=True)
    # (나) 금 몫
    fc, sc = K.COSTS["기본"]
    hc, hs = K.COSTS["견고성"]
    G = gold_pack()
    zero = np.zeros(len(G[0]))
    sleeves = {s: K.sim(p, fc, sc, start=T0)[0] for s, p in P.items()}
    sleeves["금"] = K.sim(G, fc, sc, start=T0, short_t=zero)[0]
    idx = sleeves["BTC"].index.intersection(sleeves["금"].index)
    S = {k: v.reindex(idx).ffill() for k, v in sleeves.items()}
    ports = {"V0 BTC · ETH 반반": 0.5 * S["BTC"] + 0.5 * S["ETH"], "삼등분": (S["BTC"] + S["ETH"] + S["금"]) / 3, "40 · 40 · 20": 0.4 * S["BTC"] + 0.4 * S["ETH"] + 0.2 * S["금"], "금 몫 혼자": S["금"],
             "금 그냥 보유": G[0].close.reindex(idx).ffill() / G[0].close.asof(idx[0])}
    print(f"== (나) 금 몫 ({T0} 시작 ~ {K.END}): 전체 · 찾는 기간(~2023) · 확인 기간(2024~) — 배 · 샤프 · MDD")
    for name, eq in ports.items():
        r = {"전체": K.stats(eq), "찾는 기간": span(eq, T0, "2023-12-31"), "확인 기간": span(eq, "2024-01-01", K.END)}
        ends = {y: float(eq[eq.index.year == y].iloc[-1]) for y in range(2021, 2027)}
        r["해"] = {str(y): ends[y] / (ends[y - 1] if y > 2021 else float(eq.iloc[0])) - 1 for y in ends}
        out["금"][name] = r
        print(f"   {name:16s} " + " | ".join(f"{n} {r[n]['배']:5.2f}배 연 {r[n]['연복리'] * 100:+5.1f}% {r[n]['샤프']:.2f} {r[n]['MDD'] * 100:.0f}%" for n in ("전체", "찾는 기간", "확인 기간")) + " | 해 " + " ".join(f"{x * 100:+.0f}" for x in r["해"].values()), flush=True)
    c = pd.DataFrame({k: v.pct_change() for k, v in S.items()}).corr()
    out["금"]["상관(하루 수익)"] = {"BTC·금": float(c.loc["BTC", "금"]), "ETH·금": float(c.loc["ETH", "금"]), "BTC·ETH": float(c.loc["BTC", "ETH"])}
    v0 = out["금"]["V0 BTC · ETH 반반"]
    verdict = {n: bool(all(out["금"][n][s]["샤프"] > v0[s]["샤프"] and out["금"][n][s]["MDD"] > v0[s]["MDD"] for s in ("찾는 기간", "확인 기간"))) for n in ("삼등분", "40 · 40 · 20")}
    out["금"]["판정"] = verdict
    (C.OUT / "loop09.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("   몫끼리 하루 수익 상관:", {k: round(v, 2) for k, v in out["금"]["상관(하루 수익)"].items()}, "| 판정(두 기간 모두 샤프 ↑ · MDD 얕음):", verdict)


if __name__ == "__main__":
    main()
