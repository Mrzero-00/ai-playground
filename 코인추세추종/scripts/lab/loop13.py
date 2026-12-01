"""LOOP.md 13회차: 숏을 잡는 시점. 사용법: python3 scripts/lab/loop13.py → data/lab/loop13.json"""
import json
from datetime import datetime

import numpy as np

import common as C
import loopkit as K

RULES = {"E1 종가 > 5일 평균": lambda d: d.close > d.close.rolling(5).mean(), "E2 종가 > 10일 평균": lambda d: d.close > d.close.rolling(10).mean(),
         "E3 20일 저가에서 5% 되오름": lambda d: d.close >= d.low.rolling(20).min() * 1.05, "E4 종가 < 5일 평균(견줌)": lambda d: d.close < d.close.rolling(5).mean(),
         "E5 전날보다 오른 날": lambda d: d.close > d.close.shift()}
BASES = {"V0": {}, "추적 7%": dict(trail=0.07)}


def port(M, cost, rule=None, **kw):
    fc, sc = K.COSTS[cost]
    res = [K.sim(p, fc, sc, **(dict(entry_ok=rule(p[0]).fillna(False).to_numpy()) if rule else {}), **kw) for p in M.values()]
    return sum(r[0] for r in res) / len(res), float(np.mean([r[1]["숏인날"] / (len(r[0]) - 1) for r in res]))


def main():
    P = K.load()
    M = {s: K.intraday_pack(P[s][0], K.spot1m(s)) for s in P}
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}, "판정": {}}
    for bn, kw in BASES.items():
        beq, bd = port(M, "기본", **kw)
        b, bh = K.evaluate(beq), K.evaluate(port(M, "견고성", **kw)[0])
        out["rows"][f"{bn} · 바탕"] = dict(기본=b, 견고성=bh, 숏인날=bd)
        print(f"[{bn}] 바탕               | 전체 {b['전체']['배']:5.1f}배 {b['전체']['샤프']:.2f} {b['전체']['MDD'] * 100:.0f}% | 찾는 {b['찾는 기간']['배']:5.2f}배 {b['찾는 기간']['샤프']:.2f} | 확인 {b['확인 기간']['배']:.2f}배 {b['확인 기간']['샤프']:.2f} {b['확인 기간']['MDD'] * 100:.0f}% | 견고성 확인 {bh['확인 기간']['배']:.2f}배 {bh['확인 기간']['샤프']:.2f} | 숏인 날 {bd * 100:.0f}%", flush=True)
        rows = {}
        for rn, rule in RULES.items():
            eq, days = port(M, "기본", rule, **kw)
            ev, hv = K.evaluate(eq), K.evaluate(port(M, "견고성", rule, **kw)[0])
            rows[rn] = dict(기본=ev, 견고성=hv, 숏인날=days)
            out["rows"][f"{bn} · {rn}"] = rows[rn]
            print(f"[{bn}] {rn:20s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}%"
                  f" | 견고성 확인 {hv['확인 기간']['배']:.2f}배 {hv['확인 기간']['샤프']:.2f} | 숏인 날 {days * 100:.0f}% | 해 " + " ".join(f"{x * 100:+.0f}" for x in ev["해"].values()), flush=True)
        ge = lambda x, s: x["기본"][s]["샤프"] >= b[s]["샤프"] and x["기본"][s]["배"] >= b[s]["배"]
        both = [n for n in rows if ge(rows[n], "찾는 기간") and ge(rows[n], "확인 기간")]
        pick = max(rows, key=lambda n: rows[n]["기본"]["찾는 기간"]["샤프"])
        a, c = rows[pick]["기본"]["확인 기간"], b["확인 기간"]
        ok = bool(len(both) >= 3 and a["샤프"] > c["샤프"] and a["배"] >= c["배"] and a["MDD"] >= c["MDD"] - 0.05 and rows[pick]["견고성"]["확인 기간"]["샤프"] > bh["확인 기간"]["샤프"])
        out["판정"][bn] = dict(두기간모두=both, 고른칸=pick, 통과=ok)
        print(f"[{bn}] 두 기간 모두 바탕 이상: {both or '없음'} | 고른 칸: {pick} → 확인 {a['배']:.2f}배 {a['샤프']:.2f} (바탕 {c['배']:.2f}배 {c['샤프']:.2f}) → {'통과' if ok else '기각'}")
    (C.OUT / "loop13.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
