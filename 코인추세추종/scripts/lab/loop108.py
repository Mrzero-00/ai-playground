"""LOOP.md 108회차: ETH 를 스테이킹 토큰(WBETH)으로 들면 — 이자 · 값 벌어짐 · 거래대금 · 봇의 ETH 몫.
사용법: python3 scripts/lab/loop108.py   → data/lab/loop108.json   (자료: fetch_wbeth.py)
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C

W = C.ML / "wbeth"
A, B = "2023-07-19", "2026-11-22"
NS = (20, 50, 100, 200)


def load(name):
    return pd.read_csv(W / f"{name}.csv", parse_dates=["date"], index_col="date").astype(float)


def bot(e, r, cost):
    return e.shift(1).fillna(0.0) * r - cost * e.diff().abs().shift(1).fillna(0.0)


def ann(x):
    return float((1 + x).prod() ** (365 / len(x)) - 1)


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    we, wu = load("WBETHETH"), load("WBETHUSDT")
    eth = pd.read_csv(C.ML / "spot_ETH.csv", parse_dates=["date"], index_col="date").astype(float)
    ratio = we.close[:B]
    # 1. 이자
    yrs = {}
    for y in sorted(set(ratio.index.year)):
        x = ratio[str(y)]
        prev = ratio[:str(y - 1)]
        start = prev.iloc[-1] if len(prev) else x.iloc[0]
        days = (x.index[-1] - (prev.index[-1] if len(prev) else x.index[0])).days
        yrs[str(y)] = float((x.iloc[-1] / start) ** (365 / max(1, days)) - 1)
    total = float((ratio.iloc[-1] / ratio.iloc[0]) ** (365 / (ratio.index[-1] - ratio.index[0]).days) - 1)
    print(f"① WBETHETH 비율 {ratio.iloc[0]:.4f}({ratio.index[0].date()}) → {ratio.iloc[-1]:.4f}({ratio.index[-1].date()}) · 불어남 연 {total * 100:.2f}% | 해마다: " + " · ".join(f"{y} {v * 100:.2f}%" for y, v in yrs.items()))
    out["이자"] = dict(전체=total, 해=yrs)
    # 2. 값 벌어짐
    med = ratio.rolling(15, center=True, min_periods=8).median()
    dev = (ratio / med - 1).dropna()
    devlow = (we.low[:B] / med - 1).dropna()
    devhigh = (we.high[:B] / med - 1).dropna()
    syn = (eth.close * we.close).reindex(wu.index)
    d2 = (wu.close / syn - 1)[A:B].dropna()
    print(f"② (가) WBETHETH 종가가 15일 가운데 값에서 벗어난 정도: 1 ~ 99% {dev.quantile(0.01) * 100:+.2f} ~ {dev.quantile(0.99) * 100:+.2f}% · 끝 {dev.min() * 100:+.2f}%({dev.idxmin().date()}) ~ {dev.max() * 100:+.2f}%({dev.idxmax().date()}) · ±0.5% 넘은 날 {(dev.abs() > 0.005).sum()} · ±1% 넘은 날 {(dev.abs() > 0.01).sum()} | 일봉 저가 기준 가장 깊음 {devlow.min() * 100:+.2f}%({devlow.idxmin().date()}) · 고가 기준 {devhigh.max() * 100:+.2f}%({devhigh.idxmax().date()})")
    print(f"② (나) WBETHUSDT ÷ (ETHUSDT × WBETHETH) − 1(종가): 평균 {d2.mean() * 100:+.3f}% · 1 ~ 99% {d2.quantile(0.01) * 100:+.2f} ~ {d2.quantile(0.99) * 100:+.2f}% · 끝 {d2.min() * 100:+.2f}%({d2.idxmin().date()}) ~ {d2.max() * 100:+.2f}%({d2.idxmax().date()}) · ±1% 넘은 날 {(d2.abs() > 0.01).sum()}")
    out["벌어짐"] = dict(비율=dict(p1=float(dev.quantile(0.01)), p99=float(dev.quantile(0.99)), 최저=float(dev.min()), 최고=float(dev.max()), 넘은날=int((dev.abs() > 0.01).sum()), 저가최저=float(devlow.min()), 고가최고=float(devhigh.max())),
                       직접=dict(평균=float(d2.mean()), p1=float(d2.quantile(0.01)), p99=float(d2.quantile(0.99)), 최저=float(d2.min()), 최고=float(d2.max()), 넘은날=int((d2.abs() > 0.01).sum())))
    c2 = (dev.abs() > 0.01).sum() == 0 and (d2.abs() > 0.01).sum() == 0
    # 3. 거래
    vu = float(wu.quote_volume.tail(30).median())
    ve = float((we.quote_volume * eth.close.reindex(we.index)).tail(30).median())
    v1 = float(wu.quote_volume[A:B].quantile(0.05))
    print(f"③ 하루 거래대금(최근 30일 가운데): WBETHUSDT {vu / 1e6:.2f}백만 USDT · WBETHETH {ve / 1e6:.2f}백만 USDT 어치 | WBETHUSDT 의 아래 5% 날 {v1 / 1e3:.0f}천 USDT · ETHUSDT 현물 {eth.quote_volume.tail(30).median() / 1e6:.0f}백만" if "quote_volume" in eth.columns else f"③ 하루 거래대금(최근 30일 가운데): WBETHUSDT {vu / 1e6:.2f}백만 USDT · WBETHETH {ve / 1e6:.2f}백만 USDT 어치 | WBETHUSDT 의 아래 5% 날 {v1 / 1e3:.0f}천 USDT")
    out["거래"] = dict(WBETHUSDT=vu, WBETHETH=ve, 아래5=v1)
    c3 = vu > 35000
    # 4. 봇의 ETH 몫
    c = eth.close
    e = sum((c > c.rolling(n, min_periods=n).mean()).astype(float) for n in NS) / 4
    rE = c.pct_change()
    rW = wu.close.reindex(c.index).pct_change()
    rS = (c * we.close.reindex(c.index)).pct_change()
    rows = {"ETH 로 듦(0.15%)": bot(e, rE, 0.0015)[A:B], "① WBETHUSDT 로 바로(0.18%)": bot(e, rW, 0.0018)[A:B], "① 견고성(0.25%)": bot(e, rW, 0.0025)[A:B], "② 두 다리(0.255%)": bot(e, rS, 0.00255)[A:B], "③ 감싸서 들고 시장에서 팖(0.2025%)": bot(e, rS, 0.002025)[A:B]}
    base = ann(rows["ETH 로 듦(0.15%)"])
    w = e.shift(1)[A:B]
    turn = float(e.diff().abs()[A:B].sum() / (len(w) / 365))
    print(f"④ ETH 몫 {A} ~ {B}: 평균 비중 {w.mean():.2f} · 한 해 비중 변화 합 {turn:.1f} · 그냥 보유 ETH 연 {ann(rE[A:B]) * 100:+.1f}% · WBETH 연 {ann(rW[A:B].fillna(0)) * 100:+.1f}%")
    res4 = {}
    for k, x in rows.items():
        a = ann(x)
        res4[k] = dict(연=a, 차이=a - base)
        print(f"   {k:28s} 연 {a * 100:+6.2f}% (ETH 로 든 것 대비 {(a - base) * 100:+.2f}%p · 두 코인 계좌로는 {(a - base) * 50:+.2f}%p)")
    out["ETH몫"] = dict(평균비중=float(w.mean()), 회전=turn, 줄=res4)
    c1 = res4["① WBETHUSDT 로 바로(0.18%)"]["차이"] > 0.005 and res4["① 견고성(0.25%)"]["차이"] > 0
    conds = {"(a) 덤": bool(c1), "(b) 벌어짐 ±1% 안": bool(c2), "(c) 거래대금": bool(c3)}
    verdict = "덤이 있다(드는 방식 — 봇 코드와 사용자 결정이 먼저)" if all(conds.values()) else "덤이 비용 · 위험에 못 미친다"
    print(f"조건: {conds} → {verdict}")
    out.update(조건=conds, 판정=verdict)
    (C.OUT / "loop108.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
