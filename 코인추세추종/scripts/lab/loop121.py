"""LOOP.md 121회차: BTC 추세 거르개를 선물만 꼴(코인 마진 · USDT 마진)에 얹은 표.
사용법: python3 scripts/lab/loop121.py   → data/lab/loop121.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop79 as L79
import loop103 as L3
import loopkit as K

FC, SC = K.COSTS["기본"]
S0 = L79.S0


def main():
    P = FK.load()
    FR = {s: L79.coinm_frame(s, P[s][0]) for s in P}
    e = {s: pk[0].ens.fillna(0.0).to_numpy() for s, pk in P.items()}
    idx = {s: pk[0].index for s, pk in P.items()}
    eb = L3.on(pd.Series(e["BTC"], index=idx["BTC"]), idx["ETH"])
    W = {"없음": dict(BTC=e["BTC"], ETH=e["ETH"]), "거르개": dict(BTC=e["BTC"], ETH=np.minimum(e["ETH"], eb))}
    bear = {s: (pk[0].g.to_numpy() < 0) for s, pk in P.items()}
    forms = {
        "현물 봇(숏 없음)": lambda s, w: K.sim(P[s], FC, SC, start=S0, spot_t=w, short_t=np.zeros(len(w)))[0],
        "코인 마진 꼴": lambda s, w: L79.coinm(FR[s], w, FC)[0],
        "USDT 마진 롱만": lambda s, w: FK.simf(P[s], w, FC, start=S0)[0],
        "지금 봇(현물 + 숏)": lambda s, w: K.sim(P[s], FC, SC, start=S0, spot_t=w, short_t=(1 - w) * bear[s])[0],
        "코인 마진 꼴 + 숏": lambda s, w: L79.coinm(FR[s], w - (1 - w) * bear[s], FC)[0],
        "USDT 마진 F1": lambda s, w: FK.simf(P[s], w - (1 - w) * bear[s], FC, start=S0)[0],
    }
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    ok = {}
    for name, fn in forms.items():
        row = {}
        for fk, w in W.items():
            eq = sum(fn(s, w[s]) for s in P) / 2
            sp = L79.spans(eq)
            r = eq.pct_change().dropna()
            row[fk] = dict(sp["전체"], 찾는=sp["찾는 기간"]["샤프"], 확인=sp["확인 기간"]["샤프"], 확인배=sp["확인 기간"]["배"], 평균=float(r.mean() * 365), 변동성=float(r.std() * np.sqrt(365)))
        a, b = row["없음"], row["거르개"]
        ok[name] = bool(b["샤프"] > a["샤프"] and b["낙폭"] > a["낙폭"])
        out["rows"][name] = row
        print(f"{name:14s} | 없음 {a['배']:5.1f}배 · {a['샤프']:.3f} · {a['낙폭'] * 100:.0f}% · 찾는 {a['찾는']:.2f} · 확인 {a['확인']:.2f} | 거르개 {b['배']:5.1f}배 · {b['샤프']:.3f} · {b['낙폭'] * 100:.0f}% · 찾는 {b['찾는']:.2f} · 확인 {b['확인']:.2f} | 산술 평균(연) {a['평균'] * 100:.0f} → {b['평균'] * 100:.0f}% · 변동성 {a['변동성'] * 100:.0f} → {b['변동성'] * 100:.0f}%", flush=True)
    fut = ("코인 마진 꼴", "코인 마진 꼴 + 숏", "USDT 마진 롱만", "USDT 마진 F1")
    read = "거르개는 드는 방식을 가리지 않는다" if all(ok[k] for k in fut) else "갈린다: " + " · ".join(k for k in fut if not ok[k])
    print("읽기: " + read + " | " + " · ".join(f"{k} {'○' if v else '×'}" for k, v in ok.items()))
    out.update(읽기=read, 나음=ok)
    (C.OUT / "loop121.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
