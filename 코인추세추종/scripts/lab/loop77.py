"""LOOP.md 77회차: 숏 다리를 코인별로 — ① BTC · ETH 숏을 켜고 끈 네 꼴(2020 ~ 2026) ② 다른 큰 코인 여덟의 숏 다리 몫(2020-04 ~ , 2018 ~ 2019).
사용법: python3 scripts/lab/loop77.py   → data/lab/loop77.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop76 as L6
import loopkit as K
from indicators import sma
from loop15 import GRID, NOW
from regime3 import hyst, ztrail

ALTS = ("BNB", "NEO", "LTC", "ADA", "XRP", "XLM", "TRX", "ETC")
FC, SC = K.COSTS["기본"]
S20 = "2020-04-01"


def bears(d, cell):
    w, a, b = cell
    return hyst(ztrail(d.close, w).to_numpy(), a, b) < 0


def perp_pack(sym):
    """실제 무기한 일봉 · 펀딩 + 현물(신호 · 청산 기준). 장중 경로는 일봉 고가 · 저가."""
    d = pd.read_csv(C.ML / f"perp_{sym}.csv", parse_dates=["date"], index_col="date")[["open", "high", "low", "close"]].astype(float)
    d = d[d.index <= K.END]
    f = pd.read_csv(C.ML / f"funding_{sym}.csv")
    ft = pd.to_datetime(f.time, utc=True, format="mixed").dt.tz_localize(None)
    day = (ft - pd.Timedelta(seconds=1)).dt.normalize()
    d["fund"] = f.rate.astype(float).groupby(day.values).sum().reindex(d.index).fillna(0.0)
    sp = pd.read_csv(C.ML / f"spot_{sym}.csv", parse_dates=["date"], index_col="date")[["high", "low", "close"]].astype(float)
    d["ens"] = (sum((sp.close > sma(sp.close, n)).astype(float) for n in (20, 50, 100, 200)) / 4).reindex(d.index).ffill()
    s = sp.reindex(d.index)
    d["s_high"], d["s_low"], d["s_close"] = s.high.fillna(d.high), s.low.fillna(d.low), s.close.fillna(d.close)
    d["g"] = hyst(ztrail(d.close, 30))
    return K.intraday_pack(K.add_atr(d), d[["open", "high", "low"]])


def v0(pack, bear, start):
    d = pack[0]
    e = d.ens.fillna(0.0).to_numpy()
    return K.sim(pack, FC, SC, start=start, short_t=np.where(bear, 1 - e, 0.0))[0]


def f1(pack, bear, start, fl=None):
    d = pack[0]
    e = d.ens.fillna(0.0).to_numpy()
    return FK.simf(pack, e - np.where(bear, 1 - e, 0.0), FC, start=start, fund_long=None if fl is None else np.full(len(d), fl))[0]


def coin_row(pack, start, fl=None):
    d = pack[0]
    none = np.zeros(len(d), bool)
    s0 = L6.st(v0(pack, none, start))
    now = L6.st(v0(pack, bears(d, NOW), start))
    cells = [L6.st(v0(pack, bears(d, c), start)) for c in GRID]
    return dict(현물만=s0, 지금=now, 가운데=float(np.median([c["배"] for c in cells])), 가운데샤프=float(np.median([c["샤프"] for c in cells])), 나은칸=int(sum(c["배"] > s0["배"] for c in cells)),
                순위=int(1 + sum(c["배"] > now["배"] for c in cells)), 숏인날=int((bears(d, NOW) & (d.index >= start)).sum()), 날=int((d.index >= start).sum()))


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    # 1. 네 꼴
    P = FK.load()
    eqs = {}
    for kind, fn in (("V0", v0), ("F1", f1)):
        for sym, pk in P.items():
            d = pk[0]
            eqs[kind, sym, "없음"] = fn(pk, np.zeros(len(d), bool), K.START)
            for c in GRID:
                eqs[kind, sym, c] = fn(pk, bears(d, c), K.START)
    variants = {"숏 없음": (False, False), "BTC 만": (True, False), "ETH 만": (False, True), "둘 다(지금)": (True, True)}
    res1 = {}
    for kind in ("V0", "F1"):
        res1[kind] = {}
        for name, (b, e) in variants.items():
            def port(c):
                return (eqs[kind, "BTC", c if b else "없음"] + eqs[kind, "ETH", c if e else "없음"]) / 2
            now = K.evaluate(port(NOW))
            evs = [K.evaluate(port(c)) for c in GRID] if (b or e) else [now]
            med = {sp: dict(배=float(np.median([x[sp]["배"] for x in evs])), 샤프=float(np.median([x[sp]["샤프"] for x in evs])), MDD=float(np.median([x[sp]["MDD"] for x in evs]))) for sp in ("전체", "찾는 기간", "확인 기간")}
            res1[kind][name] = dict(지금={sp: {k: now[sp][k] for k in ("배", "샤프", "MDD")} for sp in med}, 가운데=med, 해=now["해"])
            n_, m_ = res1[kind][name]["지금"], med
            print(f"① {kind} {name:10s} | 지금 값: 전체 {n_['전체']['배']:5.1f}배 {n_['전체']['샤프']:.2f} {n_['전체']['MDD'] * 100:.0f}% · 찾는 {n_['찾는 기간']['배']:5.2f}배 {n_['찾는 기간']['샤프']:.2f} · 확인 {n_['확인 기간']['배']:.2f}배 {n_['확인 기간']['샤프']:.2f} {n_['확인 기간']['MDD'] * 100:.0f}%"
                  f" | 36칸 가운데: 전체 {m_['전체']['배']:5.1f}배 {m_['전체']['샤프']:.2f} {m_['전체']['MDD'] * 100:.0f}% · 찾는 {m_['찾는 기간']['배']:5.2f}배 {m_['찾는 기간']['샤프']:.2f} · 확인 {m_['확인 기간']['배']:.2f}배 {m_['확인 기간']['샤프']:.2f}", flush=True)
    out["네꼴"] = res1
    a, b = res1["V0"]["ETH 만"], res1["V0"]["둘 다(지금)"]
    c_med = all(a["가운데"][sp]["샤프"] >= b["가운데"][sp]["샤프"] for sp in ("전체", "찾는 기간", "확인 기간"))
    c_now = a["지금"]["확인 기간"]["샤프"] >= b["지금"]["확인 기간"]["샤프"] - 0.05
    print(f"   읽기: 36칸 가운데 샤프가 세 기간 모두 'ETH 만' ≥ '둘 다' — {c_med} · 지금 값 확인 기간 샤프가 0.05 넘게 낮지 않다 — {c_now}")

    # 2. 다른 코인
    res2 = {"가": {}, "나": {}}
    print("② (가) 2020-04 ~ 2026-11 실제 무기한(일봉 경로):")
    for sym in ("BTC", "ETH") + ALTS:
        r = coin_row(perp_pack(sym), S20)
        res2["가"][sym] = r
        print(f"   {sym:4s} 현물만 {r['현물만']['배']:6.2f}배 {r['현물만']['샤프']:.2f} | 지금 값 V0 {r['지금']['배']:6.2f}배 {r['지금']['샤프']:.2f} ({r['순위']}/36) | 36칸 가운데 {r['가운데']:6.2f}배 {r['가운데샤프']:.2f} · 현물만보다 나은 칸 {r['나은칸']}/36 | 숏인 날 {r['숏인날']}/{r['날']}", flush=True)
    print("② (나) 2018 ~ 2019 현물 값 · 펀딩 C:")
    for sym in ("BTC", "ETH") + ALTS:
        d0 = L6.series(sym)
        first = pd.read_csv(C.ML / f"spot_{sym}.csv", usecols=[0], parse_dates=[0]).iloc[0, 0]
        start = str((max(first, pd.Timestamp("2017-08-17")) + pd.Timedelta(days=200)).date())
        if sym == "BTC":
            start = "2018-03-05"
        pack = L6.mkpack(d0, -0.0003)
        r = coin_row(pack, start)
        r["시작"] = start
        res2["나"][sym] = r
        print(f"   {sym:4s} {start} ~ | 현물만 {r['현물만']['배']:5.2f}배 {r['현물만']['샤프']:+.2f} | 지금 값 V0 {r['지금']['배']:5.2f}배 {r['지금']['샤프']:+.2f} ({r['순위']}/36) | 36칸 가운데 {r['가운데']:5.2f}배 · 현물만보다 나은 칸 {r['나은칸']}/36 | 숏인 날 {r['숏인날']}/{r['날']}", flush=True)
    both = [s for s in ALTS if res2["가"][s]["가운데"] > res2["가"][s]["현물만"]["배"] and res2["나"][s]["가운데"] > res2["나"][s]["현물만"]["배"]]
    ga = [s for s in ALTS if res2["가"][s]["가운데"] > res2["가"][s]["현물만"]["배"]]
    na = [s for s in ALTS if res2["나"][s]["가운데"] > res2["나"][s]["현물만"]["배"]]
    reading = "BTC 가 예외" if len(both) > 6 else ("ETH 가 운" if len(both) < 4 else "가를 수 없다")
    print(f"   여덟 코인 가운데 36칸 가운데 > 현물만: (가) {len(ga)}개 {ga} · (나) {len(na)}개 {na} · 둘 다 {len(both)}개 {both} → {reading}")
    out.update(다른코인=res2, 읽기=dict(가운데샤프=bool(c_med), 지금값=bool(c_now), 가=ga, 나=na, 둘다=both, 코인=reading))
    (C.OUT / "loop77.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=lambda o: bool(o) if isinstance(o, np.bool_) else float(o)))


if __name__ == "__main__":
    main()
