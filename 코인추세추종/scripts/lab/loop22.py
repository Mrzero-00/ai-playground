"""LOOP.md 22회차: 굳기 재기 4 — 판별기 값을 해마다 지난 L 년 샤프로 골라 다음 해에 쓴다(걸어가며 고르기).
사용법: python3 scripts/lab/loop22.py   → data/lab/loop22.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K
from loop15 import GRID, NOW
from loop16 import sleeves

WIN = [c for c in GRID if c[1] == 1.0 and c[2] == 0.5]


def sharpe(r):
    return float(r.mean() / r.std()) if len(r) > 30 and r.std() > 0 else -9.0


def walk(R, cells, L, first):
    """R: 칸 → 묶음 하루 수익. 해마다 앞 L 년 샤프가 가장 높은 칸을 골라 그 해 수익을 잇는다."""
    parts, picks = [], {}
    for y in range(first, 2027):
        look = {c: R[c][(R[c].index >= f"{y - L}-01-01") & (R[c].index < f"{y}-01-01")] for c in cells}
        best = max(cells, key=lambda c: sharpe(look[c]))
        picks[str(y)] = list(best)
        parts.append(R[best][R[best].index.year == y])
    return pd.concat(parts), picks


def desc(r):
    eq = (1 + r).cumprod()
    return {"배": float(eq.iloc[-1]), "샤프": float(r.mean() / r.std() * np.sqrt(365)), "MDD": float((eq / eq.cummax() - 1).min())}


def main():
    P = K.load()
    M = {s: K.intraday_pack(P[s][0], K.spot1m(s)) for s in P}
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    spot = (sum(sleeves(P, noshort=True).values()) / 2).pct_change().dropna()
    for bn, packs, kw in (("V0", P, {}), ("추적 7%", M, dict(trail=0.07))):
        R = {c: (sum(sleeves(packs, c, **kw).values()) / 2).pct_change().dropna() for c in GRID}
        out[bn] = {}
        for L, first in ((2, 2022), (3, 2023)):
            span = lambda r: r[r.index.year >= first]
            fixed, sp = desc(span(R[NOW])), desc(span(spot))
            med = float(np.median([desc(span(R[c]))["배"] for c in GRID]))
            row = {"지금 값 고정": fixed, "현물 봇": sp, "36칸 가운데": med}
            print(f"== [{bn}] 앞 {L}년으로 고름 · {first} ~ 2026-11 | 지금 값 고정 {fixed['배']:.2f}배 {fixed['샤프']:.2f} · 36칸 가운데 {med:.2f}배 · 현물 봇 {sp['배']:.2f}배 {sp['샤프']:.2f}")
            for nm, cells in (("창만(4칸)", WIN), ("36칸", GRID)):
                r, picks = walk(R, cells, L, first)
                w = desc(r)
                ratio = w["배"] / fixed["배"]
                read = "값을 미리 몰랐어도 숏이 보탬이 됐다" if (w["배"] > sp["배"] and ratio >= 0.7) else ("숏의 값은 지금 값을 미리 안 덕이다" if w["배"] <= sp["배"] else "보탬은 됐지만 지금 값만큼은 아니다")
                row[nm] = dict(w, 고른값=picks, 지금값대비=ratio, 읽기=read)
                print(f"   {nm}: {w['배']:.2f}배 샤프 {w['샤프']:.2f} MDD {w['MDD'] * 100:.0f}% (지금 값 고정의 {ratio * 100:.0f}%) → {read}")
                print("      해마다 고른 값: " + " · ".join(f"{y} {v[0]}/{v[1]:g}/{v[2]:g}" for y, v in picks.items()), flush=True)
            out[bn][f"L{L}"] = row
    (C.OUT / "loop22.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
