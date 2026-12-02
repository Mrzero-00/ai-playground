"""LOOP.md 100회차: 스테이블코인 총 공급의 증가율로 롱 · 숏 거르기.
사용법: python3 scripts/lab/loop100.py   → data/lab/loop100.json   (자료: fetch_stable.py)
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
from loop15 import GRID, NOW
from regime3 import hyst, ztrail

FC, SC = K.COSTS["기본"]
SUP = pd.read_csv(C.ML / "stable" / "total.csv", parse_dates=["date"], index_col="date").usd.astype(float)


def grow(index, n=30):
    g = (SUP / SUP.shift(n) - 1)
    g = g.reindex(pd.date_range(SUP.index[0], index[-1])).ffill().reindex(index)
    return (g > 0).fillna(True).to_numpy()          # 자료가 없는 앞쪽은 '늘어남' 으로(거르지 않는다)


def forms(d, cell, n=30):
    e = d.ens.fillna(0.0).to_numpy()
    bear = hyst(ztrail(d.close, cell[0]).to_numpy(), cell[1], cell[2]) < 0
    up = grow(d.index, n)
    z = np.zeros(len(d))
    return {"현물만": (e, z), "V0": (e, (1 - e) * bear), "L1 롱 거르개": (e * up, z), "S1 숏 거르개": (e, (1 - e) * (bear & ~up)), "S2 판별기 없이": (e, (1 - e) * ~up), "L1 + V0 숏": (e * up, (1 - e) * bear)}, up, bear


def run(pack, sp, sh, start):
    return K.sim(pack, FC, SC, start=start, spot_t=sp, short_t=sh)[0]


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    P = FK.load()
    r1 = {}
    for n in (30, 60, 90):
        eqs = {}
        for s, pk in P.items():
            F, up, bear = forms(pk[0], NOW, n)
            if n == 30:
                m = pk[0].index >= K.START
                print(f"{s}: 공급이 주는 날 {(~up)[m].mean() * 100:.0f}% · 하락장 {bear[m].mean() * 100:.0f}% · 둘 다 {(bear & ~up)[m].mean() * 100:.0f}%(하락장의 {(bear & ~up)[m].sum() / max(1, bear[m].sum()) * 100:.0f}%)")
            for k, (sp, sh) in F.items():
                eqs[k, s] = run(pk, sp, sh, K.START)
        for k in ("현물만", "V0", "L1 롱 거르개", "S1 숏 거르개", "S2 판별기 없이", "L1 + V0 숏"):
            if n != 30 and k in ("현물만", "V0"):
                continue
            ev = K.evaluate((eqs[k, "BTC"] + eqs[k, "ETH"]) / 2)
            r1[f"{k} · {n}일"] = ev
            print(f"① {k:14s} · {n}일 | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}% | 해 " + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()), flush=True)
    med = {}
    for k in ("V0", "S1 숏 거르개"):
        evs = [K.evaluate(sum(run(pk, *forms(pk[0], c)[0][k], K.START) for pk in P.values()) / 2) for c in GRID]
        med[k] = dict(배=float(np.median([x["전체"]["배"] for x in evs])), 샤프=float(np.median([x["전체"]["샤프"] for x in evs])), 확인=float(np.median([x["확인 기간"]["샤프"] for x in evs])), 나은칸=int(sum(x["전체"]["배"] > r1["현물만 · 30일"]["전체"]["배"] for x in evs)))
        print(f"① {k} 36칸 가운데 | {med[k]['배']:.1f}배 · 샤프 {med[k]['샤프']:.2f} · 확인 {med[k]['확인']:.2f} · 현물만보다 나은 칸 {med[k]['나은칸']}/36", flush=True)
    out["평소틀"] = dict(줄={k: {sp: {q: v[sp][q] for q in ("배", "샤프", "MDD")} for sp in ("전체", "찾는 기간", "확인 기간")} for k, v in r1.items()}, 가운데=med)
    # 다른 큰 코인 여덟
    r3, okL, okS = {}, [], []
    for sym in L77.ALTS:
        pack = L77.perp_pack(sym)
        d = pack[0]
        F = forms(d, NOW)[0]
        s0 = L76.st(run(pack, *F["현물만"], L77.S20))
        l1 = L76.st(run(pack, *F["L1 롱 거르개"], L77.S20))
        v0 = L76.st(run(pack, *F["V0"], L77.S20))["배"]
        mg = [L76.st(run(pack, *forms(d, c)[0]["S1 숏 거르개"], L77.S20))["배"] for c in GRID]
        r3[sym] = dict(현물만=s0["배"], 현물만샤프=s0["샤프"], L1=l1["배"], L1샤프=l1["샤프"], V0=v0, S1가운데=float(np.median(mg)), S1나은칸=int(sum(x > s0["배"] for x in mg)))
        if l1["배"] > s0["배"]:
            okL.append(sym)
        if np.median(mg) > s0["배"]:
            okS.append(sym)
        x = r3[sym]
        print(f"② {sym:4s} 현물만 {x['현물만']:6.2f}배({x['현물만샤프']:.2f}) | L1 {x['L1']:6.2f}배({x['L1샤프']:.2f}) | V0 {v0:6.2f}배 | S1 36칸 가운데 {x['S1가운데']:6.2f}배 · 현물만보다 나은 칸 {x['S1나은칸']}/36", flush=True)
    out["다른코인"] = r3
    sp_, l1_, v0_, s1_ = r1["현물만 · 30일"], r1["L1 롱 거르개 · 30일"], r1["V0 · 30일"], r1["S1 숏 거르개 · 30일"]
    cL = bool(l1_["전체"]["샤프"] > sp_["전체"]["샤프"] and l1_["확인 기간"]["샤프"] > sp_["확인 기간"]["샤프"] and len(okL) > 6)
    cS = bool(s1_["찾는 기간"]["샤프"] >= v0_["찾는 기간"]["샤프"] and s1_["확인 기간"]["샤프"] >= v0_["확인 기간"]["샤프"] - 0.05 and med["S1 숏 거르개"]["배"] > sp_["전체"]["배"] and med["S1 숏 거르개"]["배"] > med["V0"]["배"] and len(okS) > 5)
    print(f"판정: L1 {'값을 한다(후보)' if cL else '아니다'}(여덟 가운데 현물만보다 나은 코인 {len(okL)}: {okL}) · S1 {'숏 다리를 고친다(후보)' if cS else '고치지 못한다'}(36칸 가운데 > 현물만인 코인 {len(okS)}: {okS})")
    out.update(판정=dict(L1=cL, S1=cS, L1코인=okL, S1코인=okS))
    (C.OUT / "loop100.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
