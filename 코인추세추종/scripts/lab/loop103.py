"""LOOP.md 103회차: 다른 코인의 현물 비중을 BTC 추세로 거르기 — min(제 앙상블, BTC 앙상블) 등.
사용법: python3 scripts/lab/loop103.py   → data/lab/loop103.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop76 as L76
import loop77 as L77
import loopkit as K

FC, SC = K.COSTS["기본"]
NS = (20, 50, 100, 200)
BTC = pd.read_csv(C.ML / "spot_BTC.csv", parse_dates=["date"], index_col="date").close.astype(float)
E_BTC = sum((BTC > BTC.rolling(n, min_periods=n).mean()).astype(float) for n in NS) / 4
UP_BTC = (BTC > BTC.rolling(200, min_periods=200).mean()).astype(float)


def on(series, index):
    return series.reindex(index).ffill().fillna(0.0).to_numpy()


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    # 1. 평소 틀
    P = FK.load()
    e = {s: pk[0].ens.fillna(0.0).to_numpy() for s, pk in P.items()}
    idx = {s: pk[0].index for s, pk in P.items()}
    eb_on_eth, ee_on_btc = on(pd.Series(e["BTC"], index=idx["BTC"]), idx["ETH"]), on(pd.Series(e["ETH"], index=idx["ETH"]), idx["BTC"])
    forms = {"N 제 앙상블": dict(BTC=e["BTC"], ETH=e["ETH"]),
             "M1 min(제 것, BTC)": dict(BTC=e["BTC"], ETH=np.minimum(e["ETH"], eb_on_eth)),
             "M2 두 앙상블 평균": dict(BTC=(e["BTC"] + ee_on_btc) / 2, ETH=(e["ETH"] + eb_on_eth) / 2),
             "M3 제 것 × BTC 200일 위": dict(BTC=e["BTC"], ETH=e["ETH"] * on(UP_BTC, idx["ETH"])),
             "P 가짜(BTC 를 ETH 로 거름)": dict(BTC=np.minimum(e["BTC"], ee_on_btc), ETH=e["ETH"])}
    r1 = {}
    for short in (False, True):
        for name, w in forms.items():
            eqs = []
            for s, pk in P.items():
                bear = pk[0].g.to_numpy() < 0
                eqs.append(K.sim(pk, FC, SC, spot_t=w[s], short_t=(1 - w[s]) * bear if short else np.zeros(len(pk[0])))[0])
            ev = K.evaluate(sum(eqs) / 2)
            key = f"{'지금 봇 꼴' if short else '숏 없음'} · {name}"
            r1[key] = {sp: {k: ev[sp][k] for k in ("배", "샤프", "MDD")} for sp in ("전체", "찾는 기간", "확인 기간")}
            m = idx["ETH"] >= K.START
            print(f"① {key:34s} | ETH 평균 비중 {w['ETH'][m].mean():.2f} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.3f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.3f} | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.3f} {ev['확인 기간']['MDD'] * 100:.0f}% | 해 " + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()), flush=True)
    out["평소틀"] = r1
    a, b = r1["숏 없음 · M1 min(제 것, BTC)"], r1["숏 없음 · N 제 앙상블"]
    c1 = a["찾는 기간"]["샤프"] > b["찾는 기간"]["샤프"] and a["확인 기간"]["샤프"] > b["확인 기간"]["샤프"]
    # 2. ETH 2018-03 ~ 2019
    pack = L76.mkpack(L76.series("ETH"), 0.0)
    d = pack[0]
    ee = d.ens.fillna(0.0).to_numpy()
    z = np.zeros(len(d))
    r2 = {}
    for name, w in (("N", ee), ("M1", np.minimum(ee, on(E_BTC, d.index))), ("M3", ee * on(UP_BTC, d.index))):
        st = L76.st(K.sim(pack, FC, SC, start="2018-03-05", spot_t=w, short_t=z)[0])
        r2[name] = st
        print(f"② ETH 2018-03 ~ 2019 · {name} | {st['배']:.2f}배 · 샤프 {st['샤프']:+.3f} · 낙폭 {st['낙폭'] * 100:.0f}%")
    out["이전"] = r2
    c2 = r2["M1"]["샤프"] >= r2["N"]["샤프"]
    # 3. 다른 큰 코인 여덟
    r3, w1, w3 = {}, [], []
    for sym in L77.ALTS:
        pack = L77.perp_pack(sym)
        d = pack[0]
        ea = d.ens.fillna(0.0).to_numpy()
        z = np.zeros(len(d))
        row = {}
        for name, w in (("N", ea), ("M1", np.minimum(ea, on(E_BTC, d.index))), ("M3", ea * on(UP_BTC, d.index))):
            row[name] = L76.st(K.sim(pack, FC, SC, start=L77.S20, spot_t=w, short_t=z)[0])
        r3[sym] = {k: dict(배=v["배"], 샤프=v["샤프"], 낙폭=v["낙폭"]) for k, v in row.items()}
        if row["M1"]["샤프"] > row["N"]["샤프"]:
            w1.append(sym)
        if row["M3"]["샤프"] > row["N"]["샤프"]:
            w3.append(sym)
        print(f"③ {sym:4s} | N {row['N']['배']:6.2f}배 {row['N']['샤프']:.2f} {row['N']['낙폭'] * 100:.0f}% | M1 {row['M1']['배']:6.2f}배 {row['M1']['샤프']:.2f} {row['M1']['낙폭'] * 100:.0f}% | M3 {row['M3']['배']:6.2f}배 {row['M3']['샤프']:.2f} {row['M3']['낙폭'] * 100:.0f}%", flush=True)
    out["다른코인"] = r3
    c3 = len(w1) > 6
    conds = {"(가) 평소 틀": bool(c1), "(나) ETH 2018 ~ 19": bool(c2), "(다) 여덟 코인": bool(c3)}
    verdict = "BTC 추세로 거르는 것이 값을 한다(후보)" if all(conds.values()) else "기각"
    print(f"조건: {conds} (M1 이 N 보다 샤프가 높은 코인 {len(w1)}: {w1} · M3 {len(w3)}: {w3}) → {verdict}")
    out.update(조건=conds, M1코인=w1, M3코인=w3, 판정=verdict)
    (C.OUT / "loop103.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
