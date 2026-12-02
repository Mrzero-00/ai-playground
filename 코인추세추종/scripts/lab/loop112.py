"""LOOP.md 112회차: BTC 추세 거르개 × 달마다 반반 × 비용(가정 · 실제) — 숏 없음 · 지금 봇, 판별기 36칸 가운데.
사용법: python3 scripts/lab/loop112.py   → data/lab/loop112.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop65 as L65
import loop103 as L3
import loopkit as K
from loop15 import GRID, NOW
from regime3 import hyst, ztrail

COSTS = {"가정(현물 0.15% · 선물 0.10%)": (0.0010, 0.0015), "실제(현물 0.10% · 선물 0.05%)": (0.0005, 0.0010)}


def main():
    P = FK.load()
    e = {s: pk[0].ens.fillna(0.0).to_numpy() for s, pk in P.items()}
    idx = {s: pk[0].index for s, pk in P.items()}
    eb = L3.on(pd.Series(e["BTC"], index=idx["BTC"]), idx["ETH"])
    W = {False: dict(BTC=e["BTC"], ETH=e["ETH"]), True: dict(BTC=e["BTC"], ETH=np.minimum(e["ETH"], eb))}

    def port(filt, short, rebal, fc, sc, cell=NOW):
        eqs = {}
        for s, pk in P.items():
            w = W[filt][s]
            bear = hyst(ztrail(pk[0].close, cell[0]).to_numpy(), cell[1], cell[2]) < 0
            eqs[s] = K.sim(pk, fc, sc, spot_t=w, short_t=(1 - w) * bear if short else np.zeros(len(w)))[0]
        if not rebal:
            return (eqs["BTC"] + eqs["ETH"]) / 2
        R = pd.DataFrame({s: q.pct_change().fillna(0.0) for s, q in eqs.items()})[["BTC", "ETH"]]
        return L65.blend(R, lambda t: np.array([0.5, 0.5]), sc)[0]

    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    reads = {}
    for cn, (fc, sc) in COSTS.items():
        for bn, short in (("숏 없음", False), ("지금 봇", True)):
            gains = {}
            for rebal in (False, True):
                sh = {}
                for filt in (False, True):
                    ev = K.evaluate(port(filt, short, rebal, fc, sc))
                    name = f"{cn} · {bn} · {'반반' if rebal else '맞추지 않음'} · {'거르개' if filt else '거르개 없음'}"
                    out["rows"][name] = {sp: {k: ev[sp][k] for k in ("배", "샤프", "MDD")} for sp in ("전체", "찾는 기간", "확인 기간")}
                    sh[filt] = ev["전체"]["샤프"]
                    print(f"{name:58s} | {ev['전체']['배']:5.1f}배 · {ev['전체']['샤프']:.3f} · {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['샤프']:.2f} · 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}%", flush=True)
                gains[rebal] = sh[True] - sh[False]
            reads[f"{cn} · {bn}"] = dict(덤_맞추지않음=float(gains[False]), 덤_반반=float(gains[True]), 읽기="더해진다" if gains[True] >= 0.7 * gains[False] else "겹친다")
    # 36칸 가운데(지금 봇 · 반반 · 가정 비용)
    fc, sc = COSTS["가정(현물 0.15% · 선물 0.10%)"]
    med = {}
    for filt in (False, True):
        evs = [K.evaluate(port(filt, True, True, fc, sc, c)) for c in GRID]
        med[filt] = dict(배=float(np.median([x["전체"]["배"] for x in evs])), 샤프=float(np.median([x["전체"]["샤프"] for x in evs])), MDD=float(np.median([x["전체"]["MDD"] for x in evs])), 찾는=float(np.median([x["찾는 기간"]["샤프"] for x in evs])), 확인=float(np.median([x["확인 기간"]["샤프"] for x in evs])))
        print(f"36칸 가운데 · 지금 봇 · 반반 · {'거르개' if filt else '거르개 없음'} | {med[filt]['배']:.1f}배 · {med[filt]['샤프']:.2f} · {med[filt]['MDD'] * 100:.0f}% · 찾는 {med[filt]['찾는']:.2f} · 확인 {med[filt]['확인']:.2f}", flush=True)
    wins = sum(1 for c in GRID if K.evaluate(port(True, True, True, fc, sc, c))["전체"]["샤프"] > K.evaluate(port(False, True, True, fc, sc, c))["전체"]["샤프"])
    indep = med[True]["배"] > med[False]["배"] and med[True]["샤프"] > med[False]["샤프"] and med[True]["MDD"] > med[False]["MDD"]
    print(f"36칸 가운데 거르개가 샤프를 올린 칸 {wins}/36 → {'판별기 값에 기대지 않는다' if indep else '가운데에서는 셋 모두 낫지는 않다'}")
    print("읽기: " + " | ".join(f"{k}: 덤 {v['덤_맞추지않음']:+.3f} → 반반과 함께 {v['덤_반반']:+.3f} ({v['읽기']})" for k, v in reads.items()))
    out.update(읽기=reads, 가운데={"없음": med[False], "거르개": med[True]}, 오른칸=int(wins), 판별기무관=bool(indep))
    (C.OUT / "loop112.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
