"""LOOP.md 98회차: 두 코인 몫의 비중 — 맞추지 않음 · 반반 · 변동성 반비례 · 고정 비중(달마다).
사용법: python3 scripts/lab/loop98.py   → data/lab/loop98.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop65 as L65
import loop76 as L76
import loopkit as K

FC, SC = K.COSTS["기본"]
COST = 0.0015


def weights(R, rule):
    sd = R.rolling(60).std().to_numpy()

    def target(t):
        if rule == "맞추지 않음":
            return None
        if rule == "반반":
            return np.array([0.5, 0.5])
        if rule == "변동성 반비례":
            s = sd[t - 1]
            if not (np.all(np.isfinite(s)) and (s > 0).all()):
                return np.array([0.5, 0.5])
            w = 1 / s
            return w / w.sum()
        b = float(rule.split()[1].rstrip("%")) / 100
        return np.array([b, 1 - b])
    return target


RULES = ("맞추지 않음", "반반", "변동성 반비례", "BTC 40%", "BTC 60%", "BTC 70%")


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    reads = []
    for base, short in (("숏 없음", False), ("지금 봇(둘 다 숏)", True)):
        eqs = {s: K.sim(pk, FC, SC, **({} if short else dict(short_t=np.zeros(len(pk[0])))))[0] for s, pk in P.items()}
        R = pd.DataFrame({s: e.pct_change().fillna(0.0) for s, e in eqs.items()})[["BTC", "ETH"]]
        res = {}
        for rule in RULES:
            eq, wb = L65.blend(R, weights(R, rule), COST)
            ev = K.evaluate(eq)
            res[rule] = dict(평가={sp: {k: ev[sp][k] for k in ("배", "샤프", "MDD")} for sp in ("전체", "찾는 기간", "확인 기간")}, BTC평균비중=wb)
            print(f"{base:14s} · {rule:10s} | BTC 평균 비중 {wb:.2f} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.3f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.3f} | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.3f} {ev['확인 기간']['MDD'] * 100:.0f}%", flush=True)
        out["rows"][base] = res
        a, b = res["변동성 반비례"]["평가"], res["반반"]["평가"]
        reads.append(a["찾는 기간"]["샤프"] > b["찾는 기간"]["샤프"] and a["확인 기간"]["샤프"] > b["확인 기간"]["샤프"])
    # 2018-03 ~ 2019, 숏 없음(현물 값)
    a0, b0 = L76.WIN["ETH"]
    eqs = {}
    for s in ("BTC", "ETH"):
        d0 = L76.series(s) if s == "ETH" else pd.read_csv(C.ML / "spot_BTC.csv", parse_dates=["date"], index_col="date")[["open", "high", "low", "close"]].astype(float)[:"2019-12-31"]
        pack = L76.mkpack(d0, 0.0)
        eqs[s] = K.sim(pack, FC, SC, start=a0, short_t=np.zeros(len(pack[0])))[0]
    R = pd.DataFrame({s: e.pct_change().fillna(0.0) for s, e in eqs.items()})[["BTC", "ETH"]]
    old = {}
    for rule in RULES:
        eq, wb = L65.blend(R, weights(R, rule), COST)
        st = L76.st(eq)
        old[rule] = dict(배=st["배"], 샤프=st["샤프"], 낙폭=st["낙폭"], BTC평균비중=wb)
        print(f"2018-03 ~ 2019 숏 없음 · {rule:10s} | BTC 평균 비중 {wb:.2f} | {st['배']:.2f}배 · 샤프 {st['샤프']:.3f} · 낙폭 {st['낙폭'] * 100:.0f}%")
    out["rows"]["2018-03 ~ 2019 숏 없음"] = old
    reads.append(old["변동성 반비례"]["샤프"] > old["반반"]["샤프"])
    verdict = "변동성 반비례가 낫다(후보)" if all(reads) else "반반으로 충분하다"
    print(f"읽기: 숏 없음 {reads[0]} · 지금 봇 {reads[1]} · 2018 ~ 19 {reads[2]} → {verdict}")
    out.update(읽기=dict(숏없음=bool(reads[0]), 지금봇=bool(reads[1]), 이전=bool(reads[2])), 판정=verdict)
    (C.OUT / "loop98.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
