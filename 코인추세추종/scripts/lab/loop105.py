"""LOOP.md 105회차: 숏 다리를 BTC 의 장으로 확인하기 — 제 판별기 그리고 BTC 판별기가 둘 다 하락장일 때만 숏.
사용법: python3 scripts/lab/loop105.py   → data/lab/loop105.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop76 as L76
import loop77 as L77
import loop103 as L3
import loopkit as K
from loop15 import GRID, NOW
from regime3 import hyst, ztrail

FC, SC = K.COSTS["기본"]


def bear_of(close, cell, index=None):
    b = pd.Series(hyst(ztrail(close, cell[0]).to_numpy(), cell[1], cell[2]) < 0, index=close.index)
    return b.to_numpy() if index is None else b.astype(float).reindex(index).ffill().fillna(0.0).to_numpy() > 0


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    P = FK.load()
    e = {s: pk[0].ens.fillna(0.0).to_numpy() for s, pk in P.items()}
    cb, ce = P["BTC"][0].close, P["ETH"][0].close
    ib, ie = cb.index, ce.index
    z = {s: np.zeros(len(pk[0])) for s, pk in P.items()}
    spot = K.evaluate(sum(K.sim(pk, FC, SC, short_t=z[s])[0] for s, pk in P.items()) / 2)

    def frame1(cell):
        bB, bE = bear_of(cb, cell), bear_of(ce, cell)
        bB_e, bE_b = bear_of(cb, cell, ie), bear_of(ce, cell, ib)
        btc_v0 = K.sim(P["BTC"], FC, SC, short_t=(1 - e["BTC"]) * bB)[0]
        eth = lambda m: K.sim(P["ETH"], FC, SC, short_t=(1 - e["ETH"]) * m)[0]
        forms = {"V0 제 판별기": (btc_v0, eth(bE)), "B1 둘 다 하락장": (btc_v0, eth(bE & bB_e)), "B2 BTC 판별기만": (btc_v0, eth(bB_e)), "B3 하나라도": (btc_v0, eth(bE | bB_e)),
                 "P 가짜(BTC 숏을 ETH 로 확인)": (K.sim(P["BTC"], FC, SC, short_t=(1 - e["BTC"]) * (bB & bE_b))[0], eth(bE))}
        return {k: K.evaluate((a + b) / 2) for k, (a, b) in forms.items()}, (bE & bB_e).sum() / max(1, bE.sum())

    now, share = frame1(NOW)
    print(f"현물만 {spot['전체']['배']:.1f}배 {spot['전체']['샤프']:.2f} | ETH 하락장인 날 가운데 BTC 도 하락장인 날 {share * 100:.0f}%")
    grid = [frame1(c)[0] for c in GRID]
    r1 = {}
    for k, ev in now.items():
        ms = [g[k] for g in grid]
        med = dict(배=float(np.median([x["전체"]["배"] for x in ms])), 샤프=float(np.median([x["전체"]["샤프"] for x in ms])), 찾는=float(np.median([x["찾는 기간"]["샤프"] for x in ms])), 확인=float(np.median([x["확인 기간"]["샤프"] for x in ms])),
                   나은칸=int(sum(x["전체"]["배"] > spot["전체"]["배"] for x in ms)))
        r1[k] = dict(지금={sp: {q: ev[sp][q] for q in ("배", "샤프", "MDD")} for sp in ("전체", "찾는 기간", "확인 기간")}, 가운데=med, 해=ev["해"])
        print(f"① {k:24s} | 지금 값: 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% · 찾는 {ev['찾는 기간']['샤프']:.2f} · 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} | 36칸 가운데: {med['배']:5.1f}배 {med['샤프']:.2f} · 찾는 {med['찾는']:.2f} · 확인 {med['확인']:.2f} · 현물만보다 나은 칸 {med['나은칸']}/36 | 해 " + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()), flush=True)
    out["평소틀"] = r1
    b1, v0 = r1["B1 둘 다 하락장"], r1["V0 제 판별기"]
    c1 = bool(b1["지금"]["찾는 기간"]["샤프"] >= v0["지금"]["찾는 기간"]["샤프"] and b1["지금"]["확인 기간"]["샤프"] >= v0["지금"]["확인 기간"]["샤프"] - 0.05 and b1["가운데"]["배"] > spot["전체"]["배"] and b1["가운데"]["배"] > v0["가운데"]["배"])
    # 2. ETH 2018-03 ~ 2019
    pack = L76.mkpack(L76.series("ETH"), -0.0003)
    d = pack[0]
    ee = d.ens.fillna(0.0).to_numpy()
    bs = L3.BTC[:"2019-12-31"]
    run = lambda m: L76.st(K.sim(pack, FC, SC, start="2018-03-05", spot_t=ee, short_t=(1 - ee) * m)[0])
    bE, bB = bear_of(d.close, NOW), bear_of(bs, NOW, d.index)
    r2 = {"현물만": run(np.zeros(len(d), bool)), "V0": run(bE), "B1": run(bE & bB), "B2": run(bB)}
    r2m = {k: float(np.median([run(f(c))["배"] for c in GRID])) for k, f in (("V0", lambda c: bear_of(d.close, c)), ("B1", lambda c: bear_of(d.close, c) & bear_of(bs, c, d.index)))}
    print("② ETH 2018-03 ~ 2019: " + " · ".join(f"{k} {v['배']:.2f}배({v['샤프']:+.2f})" for k, v in r2.items()) + f" | 36칸 가운데: V0 {r2m['V0']:.2f}배 · B1 {r2m['B1']:.2f}배 | 해마다 숏 몫(V0 / B1, %p): " + " · ".join(f"{y} {(r2['V0']['해'][y] - r2['현물만']['해'][y]) * 100:+.0f}/{(r2['B1']['해'][y] - r2['현물만']['해'][y]) * 100:+.0f}" for y in r2["현물만"]["해"]))
    out["이전"] = dict(줄={k: dict(배=v["배"], 샤프=v["샤프"]) for k, v in r2.items()}, 가운데=r2m)
    c2 = bool(r2["B1"]["배"] >= r2["현물만"]["배"])
    # 3. 다른 큰 코인 여덟
    r3, ok = {}, []
    for sym in L77.ALTS:
        pk = L77.perp_pack(sym)
        dd = pk[0]
        ea = dd.ens.fillna(0.0).to_numpy()
        run3 = lambda m: L76.st(K.sim(pk, FC, SC, start=L77.S20, spot_t=ea, short_t=(1 - ea) * m)[0])["배"]
        s0 = run3(np.zeros(len(dd), bool))
        mv = [run3(bear_of(dd.close, c)) for c in GRID]
        mb = [run3(bear_of(dd.close, c) & bear_of(cb, c, dd.index)) for c in GRID]
        r3[sym] = dict(현물만=s0, V0지금=run3(bear_of(dd.close, NOW)), B1지금=run3(bear_of(dd.close, NOW) & bear_of(cb, NOW, dd.index)), V0가운데=float(np.median(mv)), B1가운데=float(np.median(mb)), B1나은칸=int(sum(x > s0 for x in mb)))
        if np.median(mb) > s0:
            ok.append(sym)
        x = r3[sym]
        print(f"③ {sym:4s} 현물만 {s0:6.2f}배 | V0 꼴: 지금 값 {x['V0지금']:6.2f}배 · 36칸 가운데 {x['V0가운데']:6.2f}배 | B1: 지금 값 {x['B1지금']:6.2f}배 · 36칸 가운데 {x['B1가운데']:6.2f}배 · 현물만보다 나은 칸 {x['B1나은칸']}/36", flush=True)
    out["다른코인"] = r3
    c3 = len(ok) >= 6
    conds = {"(가) 평소 틀": c1, "(나) ETH 2018 ~ 19": c2, "(다) 여덟 코인": bool(c3)}
    verdict = "BTC 로 확인한 숏이 값을 한다(후보)" if all(conds.values()) else "기각"
    print(f"조건: {conds} (B1 의 36칸 가운데 > 현물만인 코인 {len(ok)}: {ok}) → {verdict}")
    out.update(조건=conds, 넘은코인=ok, 판정=verdict)
    (C.OUT / "loop105.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
