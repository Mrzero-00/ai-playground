"""LOOP.md 136회차: 봇의 1배 격리 숏은 자동 감축(ADL) 차례에서 어디쯤인가 — 이익률 × 실제 배수의 어림.
사용법: python3 scripts/lab/loop136.py   → data/lab/loop136.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop114 as L4

LEV = 20.0   # 눈금: 하루 전 종가에 20배로 잡은 숏


def score(entry, px, lev):
    """이익일 때의 점수 = 이익률 × 실제 배수. 증거금 = 진입 금액 ÷ lev (격리)."""
    pnl = (entry - px) / px
    eff = px / (entry / lev + (entry - px))
    return np.where((entry > px) & (eff > 0), pnl * eff, 0.0)


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    for s, pk in P.items():
        sl = L4.Sleeve(pk, 1.0, True)
        d = pk[0]
        F = d.close.to_numpy()
        rows = []
        for i in range(sl.i0, len(d) - 1):
            sl.decide(i)
            sl.accrue(i + 1)
            if sl.hq > 0:
                rows.append((d.index[i + 1], sl.entry, F[i + 1], float(score(sl.entry, F[i + 1], 1.0)), sl.hq * F[i + 1] / sl.eq(i + 1)))
        H = pd.DataFrame(rows, columns=["날", "진입가", "값", "점수", "숏몫"]).set_index("날")
        prof = H[H.점수 > 0]
        r = d.close.pct_change()
        bench = pd.Series(score(d.close.shift(1).to_numpy(), d.close.to_numpy(), LEV), index=d.index)
        worst = r[d.index >= "2020-01-01"].nsmallest(10)
        tab = []
        for day, drop in worst.items():
            b = float(H.점수.get(day, np.nan))
            tab.append(dict(날=str(day.date()), 내림=float(drop), 숏=bool(day in H.index), 봇점수=None if np.isnan(b) else b, 눈금=float(bench[day])))
        over = [x for x in tab if x["숏"] and x["봇점수"] is not None and x["봇점수"] > 0.5 * x["눈금"]]
        out[s] = dict(숏인날=int(len(H)), 이익인날=int(len(prof)), 점수=dict(가운데=float(prof.점수.median()), p95=float(prof.점수.quantile(0.95)), 최고=float(prof.점수.max()), 최고날=str(prof.점수.idxmax().date())),
                      이익률최고=float(((H.진입가 - H.값) / H.값).max()), 큰내림=tab, 절반넘는날=len(over))
        v = out[s]
        print(f"{s}: 숏을 든 날 {v['숏인날']}일 · 그 가운데 이익인 날 {v['이익인날']}일 | 이익인 날의 점수 가운데 {v['점수']['가운데']:.3f} · 95% {v['점수']['p95']:.3f} · 가장 높던 날 {v['점수']['최고']:.3f}({v['점수']['최고날']}) · 이익률 가장 높던 날 {v['이익률최고'] * 100:+.0f}%")
        print("   하루 내림이 가장 컸던 열 날: " + " | ".join(f"{x['날']} {x['내림'] * 100:+.0f}% · " + ("숏 아님" if not x["숏"] else f"봇 {x['봇점수']:.2f}") + f" · 눈금 {x['눈금']:.2f}" for x in tab))
        print(f"   봇의 점수가 눈금(전날 {LEV:.0f}배 숏)의 절반을 넘은 날 {len(over)}/10")
    n = sum(out[s]["절반넘는날"] for s in P)
    read = "감축 차례에서 뒤쪽이다" if n == 0 else f"깊이 이익인 1배 숏도 앞쪽에 설 수 있다({n}날)"
    print("읽기: " + read)
    out["읽기"] = read
    (C.OUT / "loop136.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
