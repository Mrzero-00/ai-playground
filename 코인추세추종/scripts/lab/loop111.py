"""LOOP.md 111회차: 현물 비용의 값 · 다른 견적 통화(FDUSD · USDC)의 위험과 거래대금.
사용법: python3 scripts/lab/loop111.py   → data/lab/loop111.json   (자료: fetch_quote.py)
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K

Q = C.ML / "quote"
END = "2026-11-22"


def load(sym):
    return pd.read_csv(Q / f"{sym}.csv", parse_dates=["date"], index_col="date").astype(float)


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    P = FK.load()
    # 1. 현물 비용의 값
    r1 = {}
    for fc in (0.0010, 0.0005):
        for sc in (0.0015, 0.0010, 0.00075, 0.0005, 0.0002, 0.0):
            row = {}
            for bn, short in (("숏 없음", False), ("지금 봇", True)):
                eq = sum(K.sim(pk, fc, sc, **({} if short else dict(short_t=np.zeros(len(pk[0])))))[0] for pk in P.values()) / 2
                ev = K.evaluate(eq)
                row[bn] = dict(배=ev["전체"]["배"], 연=ev["전체"]["연복리"], 샤프=ev["전체"]["샤프"], 확인=ev["확인 기간"]["샤프"])
            r1[f"선물 {fc * 100:.2f}% · 현물 {sc * 100:.3f}%"] = row
            print(f"① 선물 {fc * 100:.2f}% · 현물 {sc * 100:.3f}% | 숏 없음 {row['숏 없음']['배']:5.1f}배 연 {row['숏 없음']['연'] * 100:+.1f}% 샤프 {row['숏 없음']['샤프']:.2f} | 지금 봇 {row['지금 봇']['배']:5.1f}배 연 {row['지금 봇']['연'] * 100:+.1f}% 샤프 {row['지금 봇']['샤프']:.2f} · 확인 {row['지금 봇']['확인']:.2f}", flush=True)
    out["비용"] = r1
    gain = r1["선물 0.10% · 현물 0.050%"]["지금 봇"]["연"] - r1["선물 0.10% · 현물 0.150%"]["지금 봇"]["연"]
    gain0 = r1["선물 0.10% · 현물 0.050%"]["숏 없음"]["연"] - r1["선물 0.10% · 현물 0.150%"]["숏 없음"]["연"]
    print(f"   현물 0.15% → 0.05%: 지금 봇 연 {gain * 100:+.2f}%p · 숏 없음 연 {gain0 * 100:+.2f}%p")
    # 2. 스테이블코인 값
    r2, okc = {}, {}
    for st in ("FDUSD", "USDC"):
        d = load(f"{st}USDT")[:END]
        dev = d.close - 1
        e_sum = 0
        idle = None
        for s, pk in P.items():
            e = pk[0].ens.fillna(0.0)
            idle = (1 - e.shift(1)) if idle is None else idle + (1 - e.shift(1))
        idle = (idle / 2).reindex(d.index).fillna(0.0)
        extra = idle * d.close.pct_change().fillna(0.0)
        eqx = (1 + extra).cumprod()
        yearly = {str(y): float(g.mean()) for y, g in dev.groupby(dev.index.year)}
        r2[st] = dict(시작=str(d.index[0].date()), 평균=float(dev.mean()), p1=float(dev.quantile(0.01)), p99=float(dev.quantile(0.99)), 최저=float(dev.min()), 최저날=str(dev.idxmin().date()), 최고=float(dev.max()), 벗어난날=float((dev.abs() > 0.005).mean()),
                      저가최저=float(d.low.min() - 1), 저가최저날=str(d.low.idxmin().date()), 지금=float(dev.iloc[-1]), 해=yearly, 쉬는돈손익=float(eqx.iloc[-1] - 1), 쉬는돈낙폭=float((eqx / eqx.cummax() - 1).min()))
        v = r2[st]
        print(f"② {st}USDT({v['시작']} ~ ): 종가 − 1 평균 {v['평균'] * 100:+.3f}% · 1 ~ 99% {v['p1'] * 100:+.2f} ~ {v['p99'] * 100:+.2f}% · 끝 {v['최저'] * 100:+.2f}%({v['최저날']}) ~ {v['최고'] * 100:+.2f}% · ±0.5% 벗어난 날 {v['벗어난날'] * 100:.1f}% · 장중 가장 깊음 {v['저가최저'] * 100:+.2f}%({v['저가최저날']}) · 지금 {v['지금'] * 100:+.2f}% | 해마다 평균 " + " ".join(f"{y} {x * 100:+.2f}%" for y, x in yearly.items()) + f" | 쉬는 돈을 이 통화로 들었다면 봇에 {v['쉬는돈손익'] * 100:+.2f}%(가장 깊은 낙폭 {v['쉬는돈낙폭'] * 100:.2f}%)")
        okc[st] = v["벗어난날"] < 0.01 and v["최저"] > -0.02
    out["스테이블"] = r2
    # 3. 거래
    r3 = {}
    for coin in ("BTC", "ETH"):
        for q in ("USDT", "FDUSD", "USDC"):
            d = load(f"{coin}{q}")
            px = 1.0 if q == "USDT" else float(load(f"{q}USDT").close.iloc[-1])
            r3[f"{coin}{q}"] = float(d.quote_volume.tail(30).median() * px)
    print("③ 하루 거래대금(최근 30일 가운데, 백만 USDT 어치): " + " · ".join(f"{k} {v / 1e6:,.0f}" for k, v in r3.items()))
    out["거래"] = r3
    for st in okc:
        okc[st] = bool(okc[st] and r3[f"BTC{st}"] > 1e7 and r3[f"ETH{st}"] > 1e7)
    read = "현물 비용을 줄이는 길이 있다(수수료 프로그램이 지금 있는지는 사용자 확인)" if gain > 0.015 and any(okc.values()) else "아니다"
    print(f"읽기: 비용의 값 {gain * 100:+.2f}%p(기준 +1.5%p) · 쓸 만한 통화 {okc} → {read}")
    out.update(값=float(gain), 통화=okc, 읽기=read)
    (C.OUT / "loop111.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
