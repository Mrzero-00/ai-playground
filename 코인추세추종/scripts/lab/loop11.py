"""LOOP.md 11회차: 여러 기간 추세 묶기 — 현물 비중 신호 8꼴. 사용법: python3 scripts/lab/loop11.py → data/lab/loop11.json"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K


def frac(c, ns, ma):
    return sum((c > ma(c, n)).astype(float) for n in ns) / len(ns)


sma = lambda c, n: c.rolling(n).mean()
ema = lambda c, n: c.ewm(span=n, adjust=False).mean()


def signals(sym):
    sp = pd.read_csv(C.ML / f"spot_{sym}.csv", parse_dates=["date"], index_col="date").astype(float)
    c, h, l, v = sp.close, sp.high, sp.low, sp.volume
    e = frac(c, (20, 50, 100, 200), sma)
    obv = (np.sign(c.diff()).fillna(0.0) * v).cumsum()
    return {"T0 지금 e(확인)": e, "T1 SMA 6개 촘촘히": frac(c, (10, 20, 50, 100, 150, 200), sma), "T2 짧은 쪽 더하기": frac(c, (5, 10, 20, 50, 100, 200), sma),
            "T3 긴 쪽만": frac(c, (50, 100, 200), sma), "T4 지수이동평균": frac(c, (20, 50, 100, 200), ema),
            "T5 수익의 부호": sum((c / c.shift(n) > 1).astype(float) for n in (20, 50, 100, 200)) / 4, "T6 가격 + 거래량(OBV)": 0.5 * e + 0.5 * frac(obv, (20, 50, 100, 200), sma),
            "T7 채널 가운데": sum((c > (h.rolling(n).max() + l.rolling(n).min()) / 2).astype(float) for n in (20, 50, 100, 200)) / 4, "T8 다수결": (e >= 0.5).astype(float)}


def port(P, S, cost, name=None, start=K.START):
    fc, sc = K.COSTS[cost]
    eqs, chg = [], 0
    for s, p in P.items():
        kw = {}
        if name:
            x = S[s][name].reindex(p[0].index).ffill().fillna(0.0).to_numpy()
            kw = dict(spot_t=x, short_t=(1 - x) * (p[0].g.to_numpy() < 0))
            chg += int((np.diff(x[p[0].index >= "2019-12-31"]) != 0).sum())
        eqs.append(K.sim(p, fc, sc, start=start, **kw)[0])
    return sum(eqs) / len(eqs), chg


def main():
    P = K.load()
    S = {s: signals(s) for s in P}
    v0, v0h = K.evaluate(port(P, S, "기본")[0]), K.evaluate(port(P, S, "견고성")[0])
    v0f = K.stats(port(P, S, "기본", start="2024-01-01")[0])
    rows = {}
    for name in next(iter(S.values())):
        eq, chg = port(P, S, "기본", name)
        ev, hv, fr = K.evaluate(eq), K.evaluate(port(P, S, "견고성", name)[0]), K.stats(port(P, S, "기본", name, start="2024-01-01")[0])
        rows[name] = dict(기본=ev, 견고성=hv, 새로2024=fr, 바뀐횟수=chg)
        print(f"{name:20s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} {ev['찾는 기간']['MDD'] * 100:.0f}% | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}%"
              f" | 견고성 확인 {hv['확인 기간']['배']:.2f}배 {hv['확인 기간']['샤프']:.2f} | 2024 새로 {fr['배']:.2f}배 {fr['샤프']:.2f} | 신호 바뀜 {chg} | 해 " + " ".join(f"{x * 100:+.0f}" for x in ev["해"].values()), flush=True)
    print(f"{'V0':20s} | 전체 {v0['전체']['배']:5.1f}배 {v0['전체']['샤프']:.2f} {v0['전체']['MDD'] * 100:.0f}% | 찾는 {v0['찾는 기간']['배']:5.2f}배 {v0['찾는 기간']['샤프']:.2f} | 확인 {v0['확인 기간']['배']:.2f}배 {v0['확인 기간']['샤프']:.2f} {v0['확인 기간']['MDD'] * 100:.0f}% | 견고성 확인 {v0h['확인 기간']['배']:.2f}배 {v0h['확인 기간']['샤프']:.2f} | 2024 새로 {v0f['배']:.2f}배 {v0f['샤프']:.2f}")
    cand = [n for n in rows if not n.startswith("T0")]
    ge = lambda x, s: x["기본"][s]["샤프"] >= v0[s]["샤프"] and x["기본"][s]["배"] >= v0[s]["배"]
    both = [n for n in cand if ge(rows[n], "찾는 기간") and ge(rows[n], "확인 기간")]
    pick = max(cand, key=lambda n: rows[n]["기본"]["찾는 기간"]["샤프"])
    a, b = rows[pick]["기본"]["확인 기간"], v0["확인 기간"]
    ok = bool(len(both) >= 4 and a["샤프"] > b["샤프"] and a["배"] >= b["배"] and a["MDD"] >= b["MDD"] - 0.05 and rows[pick]["견고성"]["확인 기간"]["샤프"] > v0h["확인 기간"]["샤프"])
    out = {"made": datetime.now().isoformat(timespec="seconds"), "V0": v0, "V0 새로2024": v0f, "rows": rows, "두 기간 모두 V0 이상": both, "고른 칸": pick, "통과": ok}
    (C.OUT / "loop11.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("두 기간 모두 V0 이상:", both or "없음", "| 고른 칸:", pick, f"→ 확인 {a['배']:.2f}배 {a['샤프']:.2f} (V0 {b['배']:.2f}배 {b['샤프']:.2f}) →", "통과" if ok else "기각")


if __name__ == "__main__":
    main()
