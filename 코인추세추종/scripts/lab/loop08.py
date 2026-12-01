"""LOOP.md 8회차: 숏 크기 · 조건. 사용법: python3 scripts/lab/loop08.py → data/lab/loop08.json"""
import json
from datetime import datetime

import numpy as np

import common as C
import loopkit as K

CELLS = {"S1 강한 하락장만": lambda e, g: (1 - e) * (g == -2), "S2 넷 다 아래일 때만": lambda e, g: 1.0 * ((g < 0) & (e == 0)),
         "S3 정도 반영": lambda e, g: (1 - e) * np.where(g == -2, 1.0, np.where(g == -1, 0.5, 0.0)), "S4 늘 절반": lambda e, g: 0.5 * (1 - e) * (g < 0),
         "S5 거의 다 아래일 때만": lambda e, g: (1 - e) * ((g < 0) & (e <= 0.25)), "S6 이동평균만(넷 다 아래)": lambda e, g: 1.0 * (e == 0),
         "S7 판별기 없이 쉬는 돈 전부": lambda e, g: 1 - e, "S8 하락장이거나 넷 다 아래": lambda e, g: (1 - e) * ((g < 0) | (e == 0))}


def port(P, cost, fn=None, **kw):
    fc, sc = K.COSTS[cost]
    eqs, days = [], []
    for p in P.values():
        d = p[0]
        if fn:
            kw["short_t"] = fn(d.ens.fillna(0.0).to_numpy(), d.g.to_numpy())
        eq, cnt, _ = K.sim(p, fc, sc, **kw)
        eqs.append(eq)
        days.append(cnt["숏인날"] / (len(eq) - 1))
    return sum(eqs) / len(eqs), float(np.mean(days))


def main():
    P = K.load()
    v0e, v0d = port(P, "기본")
    v0, v0h = K.evaluate(v0e), K.evaluate(port(P, "견고성")[0])
    rows = {}
    for name, fn in CELLS.items():
        eq, days = port(P, "기본", fn)
        ev, hv = K.evaluate(eq), K.evaluate(port(P, "견고성", fn)[0])
        rows[name] = dict(기본=ev, 견고성=hv, 숏인날=days)
        print(f"{name:20s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} {ev['찾는 기간']['MDD'] * 100:.0f}% | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}%"
              f" | 견고성 확인 {hv['확인 기간']['배']:.2f}배 {hv['확인 기간']['샤프']:.2f} | 숏인 날 {days * 100:.0f}% | 해 " + " ".join(f"{x * 100:+.0f}" for x in ev["해"].values()), flush=True)
    print(f"{'V0':20s} | 전체 {v0['전체']['배']:5.1f}배 {v0['전체']['샤프']:.2f} {v0['전체']['MDD'] * 100:.0f}% | 찾는 {v0['찾는 기간']['배']:5.2f}배 {v0['찾는 기간']['샤프']:.2f} {v0['찾는 기간']['MDD'] * 100:.0f}% | 확인 {v0['확인 기간']['배']:.2f}배 {v0['확인 기간']['샤프']:.2f} {v0['확인 기간']['MDD'] * 100:.0f}%"
          f" | 견고성 확인 {v0h['확인 기간']['배']:.2f}배 {v0h['확인 기간']['샤프']:.2f} | 숏인 날 {v0d * 100:.0f}% | 해 " + " ".join(f"{x * 100:+.0f}" for x in v0["해"].values()))
    ge = lambda x, s: x["기본"][s]["샤프"] >= v0[s]["샤프"] and x["기본"][s]["배"] >= v0[s]["배"]
    both = [c for c in rows if ge(rows[c], "찾는 기간") and ge(rows[c], "확인 기간")]
    pick = max(rows, key=lambda c: rows[c]["기본"]["찾는 기간"]["샤프"])
    a, b = rows[pick]["기본"]["확인 기간"], v0["확인 기간"]
    ok = bool(len(both) >= 4 and a["샤프"] > b["샤프"] and a["배"] >= b["배"] and a["MDD"] >= b["MDD"] - 0.05 and rows[pick]["견고성"]["확인 기간"]["샤프"] > v0h["확인 기간"]["샤프"])
    out = {"made": datetime.now().isoformat(timespec="seconds"), "V0": v0, "rows": rows, "두 기간 모두 V0 이상": both, "고른 칸": pick, "통과": ok}
    (C.OUT / "loop08.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("두 기간 모두 V0 이상:", both or "없음", "| 고른 칸:", pick, f"→ 확인 {a['배']:.2f}배 {a['샤프']:.2f} (V0 {b['배']:.2f}배 {b['샤프']:.2f}) →", "통과" if ok else "기각")


if __name__ == "__main__":
    main()
