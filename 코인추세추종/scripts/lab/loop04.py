"""LOOP.md 4회차: 추적 손절 크기를 전체 기간 현물 1분봉 경로로. 사용법: python3 scripts/lab/loop04.py → data/lab/loop04.json"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K

PCT = (0.06, 0.07, 0.08, 0.09, 0.10, 0.12)
KS = (0.75, 1.0, 1.25)
CELLS = [("V0", {}), ("손절 5%", dict(sl=0.05))] + [(f"추적 {w * 100:g}%", dict(trail=w)) for w in PCT] + [(f"추적 ATR × {k:g}", dict(trail_atr=k)) for k in KS]


def port(M, cost, **kw):
    fc, sc = K.COSTS[cost]
    res = {s: K.sim(p, fc, sc, **kw) for s, p in M.items()}
    return sum(r[0] for r in res.values()) / len(res), res


def main():
    P = K.load()
    M = {s: K.intraday_pack(P[s][0], K.spot1m(s)) for s in P}
    for s in M:
        print(s, "1분봉", len(M[s][1]), "개", flush=True)
    rows = {}
    for name, kw in CELLS:
        eq, res = port(M, "기본", **kw)
        ev, hv = K.evaluate(eq), K.evaluate(port(M, "견고성", **kw)[0])
        cnt = {k: int(sum(r[1][k] for r in res.values())) for k in ("손절", "추적", "신호정리", "숏인날")}
        rows[name] = dict(기본=ev, 견고성=hv, 횟수=cnt, 코인={s: float(r[0].iloc[-1]) for s, r in res.items()})
        print(f"{name:14s} " + " | ".join(f"{n} {ev[n]['배']:6.2f}배 {ev[n]['샤프']:.2f} {ev[n]['MDD'] * 100:.0f}%" for n in ("전체", "찾는 기간", "확인 기간"))
              + f" | 견고성 확인 {hv['확인 기간']['배']:.2f}배 {hv['확인 기간']['샤프']:.2f} | 손절 {cnt['손절']} 추적 {cnt['추적']} 신호 {cnt['신호정리']} | BTC {rows[name]['코인']['BTC']:.1f} ETH {rows[name]['코인']['ETH']:.1f} | 해 "
              + " ".join(f"{x * 100:+.0f}" for x in ev["해"].values()), flush=True)
    v0, s5 = rows["V0"], rows["손절 5%"]
    better = lambda a, b, span: a["기본"][span]["샤프"] > b["기본"][span]["샤프"] and a["기본"][span]["배"] > b["기본"][span]["배"]
    pick = max((f"추적 {w * 100:g}%" for w in PCT), key=lambda n: rows[n]["기본"]["찾는 기간"]["샤프"])
    r = rows[pick]
    keep = {ref: bool(better(r, b, "확인 기간") and r["기본"]["확인 기간"]["MDD"] >= b["기본"]["확인 기간"]["MDD"] - 0.05 and r["견고성"]["확인 기간"]["샤프"] > b["견고성"]["확인 기간"]["샤프"]) for ref, b in (("V0", v0), ("손절 5%", s5))}
    flat = {f"{w * 100:g}%": bool(better(rows[f"추적 {w * 100:g}%"], v0, "찾는 기간") and better(rows[f"추적 {w * 100:g}%"], v0, "확인 기간")) for w in PCT}
    kbest = max(KS, key=lambda k: rows[f"추적 ATR × {k:g}"]["기본"]["찾는 기간"]["샤프"])
    atr_ok = bool(all(better(rows[f"추적 ATR × {k:g}"], v0, sp) for k in KS for sp in ("찾는 기간", "확인 기간")) and better(rows[f"추적 ATR × {kbest:g}"], r, "확인 기간"))
    # 2020-04-01 에 새로 시작
    fc, sc = K.COSTS["기본"]
    apr = {n: float(np.mean([K.sim(p, fc, sc, start="2020-04-01", **kw)[0].iloc[-1] for p in M.values()])) for n, kw in (("V0", {}), (pick, dict(CELLS)[pick]), ("손절 5%", dict(sl=0.05)))}
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": rows, "고른 칸": pick, "(1) 후보 유지": keep, "(2) 폭에 굳다": flat, "(3) ATR": {"고른 k": kbest, "후보로": atr_ok}, "2020-04 시작": apr}
    (C.OUT / "loop04.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("(1) 고른 칸:", pick, "→", keep, "| (2)", flat, "| (3) ATR k =", kbest, "후보로", atr_ok, "| 2020-04 시작:", {k: round(v, 2) for k, v in apr.items()})


if __name__ == "__main__":
    main()
