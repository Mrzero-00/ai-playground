"""LOOP.md 10회차: 비중을 언제 다시 맞추나 — 드나드는 방식 · 몫 사이 맞추기. 사용법: python3 scripts/lab/loop10.py → data/lab/loop10.json"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K

MODES = {"M1 날마다": lambda d: dict(force=np.ones(len(d), bool)), "M2 주마다": lambda d: dict(force=np.asarray(d.index.weekday == 0)), "M3 달마다": lambda d: dict(force=np.asarray(d.index.day == 1)),
         "M4 10%p 벗어나면": lambda d: dict(band=0.10), "M5 바뀐 만큼만": lambda d: dict(incr=True)}
WHEN = {"해마다": lambda t: t.month == 1 and t.day == 1, "분기마다": lambda t: t.month in (1, 4, 7, 10) and t.day == 1, "달마다": lambda t: t.day == 1}


def sleeves(P, fc, sc, mode=None, **kw):
    return {s: K.sim(p, fc, sc, **(mode(p[0]) if mode else {}), **kw)[0] for s, p in P.items()}


def across(eqs, when, cost):
    """두 몫을 정한 날에 반반으로 되돌린다(옮기는 돈 × 2 × 비용)."""
    r = pd.DataFrame({s: e.pct_change().fillna(0.0) for s, e in eqs.items()})
    v, out, moves = np.full(r.shape[1], 1 / r.shape[1]), [], 0
    for t, row in zip(r.index, r.to_numpy()):
        v = v * (1 + row)
        if when(t) and t > r.index[0]:
            tot = v.sum()
            moved = np.abs(v - tot / len(v)).sum() / 2
            tot -= cost * 2 * moved
            v, moves = np.full(len(v), tot / len(v)), moves + 1
        out.append(v.sum())
    return pd.Series(out, index=r.index), moves


def main():
    P = K.load()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}, "갈라 보기": {}}
    (fc, sc), (hc, hs) = K.COSTS["기본"], K.COSTS["견고성"]
    base = sleeves(P, fc, sc)
    v0, v0h = K.evaluate(sum(base.values()) / 2), K.evaluate(sum(sleeves(P, hc, hs).values()) / 2)
    rows = out["rows"]
    for name, mode in MODES.items():
        ev, hv = K.evaluate(sum(sleeves(P, fc, sc, mode).values()) / 2), K.evaluate(sum(sleeves(P, hc, hs, mode).values()) / 2)
        rows[name] = dict(기본=ev, 견고성=hv)
    hbase = sleeves(P, hc, hs)
    for name, when in WHEN.items():
        eq, moves = across(base, when, sc)
        rows[f"몫 사이 {name}"] = dict(기본=K.evaluate(eq), 견고성=K.evaluate(across(hbase, when, hs)[0]), 횟수=moves)
    pr = lambda n, ev, hv: print(f"{n:16s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} {ev['찾는 기간']['MDD'] * 100:.0f}% | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}%"
                           f" | 견고성 확인 {hv['확인 기간']['배']:.2f}배 {hv['확인 기간']['샤프']:.2f} | 해 " + " ".join(f"{x * 100:+.0f}" for x in ev["해"].values()), flush=True)
    pr("M0 바뀐 날에만(V0)", v0, v0h)
    for n, r in rows.items():
        pr(n, r["기본"], r["견고성"])
    ge = lambda x, s: x["기본"][s]["샤프"] >= v0[s]["샤프"] and x["기본"][s]["배"] >= v0[s]["배"]
    both = [n for n in rows if ge(rows[n], "찾는 기간") and ge(rows[n], "확인 기간")]
    pick = max(rows, key=lambda n: rows[n]["기본"]["찾는 기간"]["샤프"])
    a, b = rows[pick]["기본"]["확인 기간"], v0["확인 기간"]
    ok = bool(len(both) >= 4 and a["샤프"] > b["샤프"] and a["배"] >= b["배"] and a["MDD"] >= b["MDD"] - 0.05 and rows[pick]["견고성"]["확인 기간"]["샤프"] > v0h["확인 기간"]["샤프"])
    # 갈라 보기: 비용 0, 현물만 / 숏까지, M0 대 M1
    daily = MODES["M1 날마다"]
    for s, p in P.items():
        z = np.zeros(len(p[0]))
        g = {"현물만 · 바뀐 날": K.sim(p, 0, 0, short_t=z)[0].iloc[-1], "현물만 · 날마다": K.sim(p, 0, 0, short_t=z, **daily(p[0]))[0].iloc[-1],
             "숏까지 · 바뀐 날": K.sim(p, 0, 0)[0].iloc[-1], "숏까지 · 날마다": K.sim(p, 0, 0, **daily(p[0]))[0].iloc[-1], "그냥 보유": float(p[0].s_close.iloc[-1] / p[0].s_close.asof(pd.Timestamp("2019-12-31")))}
        out["갈라 보기"][s] = {k: float(v) for k, v in g.items()}
        print(f"갈라 보기(비용 0) {s}: " + " · ".join(f"{k} {v:.1f}배" for k, v in g.items()))
    out.update(V0=v0, 두기간모두=both, 고른칸=pick, 통과=ok)
    (C.OUT / "loop10.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("두 기간 모두 V0 이상:", both or "없음", "| 고른 칸:", pick, f"→ 확인 {a['배']:.2f}배 {a['샤프']:.2f} (V0 {b['배']:.2f}배 {b['샤프']:.2f}) →", "통과" if ok else "기각")


if __name__ == "__main__":
    main()
