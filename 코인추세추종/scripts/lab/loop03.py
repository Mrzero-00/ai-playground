"""LOOP.md 3회차: 쉬는 돈의 상한 — 지금 봇에서 USDT 가 쉬는 날(하락장이 아닌데 e < 1)에 캐리 · 이자를 얹으면 최대 얼마가 보태지나.
사용법: python3 scripts/lab/loop03.py → data/lab/loop03.json"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K


def main():
    P, out = K.load(), {"made": datetime.now().isoformat(timespec="seconds"), "코인": {}}
    for s, pack in P.items():
        d = pack[0]
        d = d[d.index >= pd.Timestamp(K.START) - pd.Timedelta(days=1)]
        idle = ((1 - d.ens) * (d.g >= 0)).shift().fillna(0.0)  # 전날 종가에 정한 쉬는 돈이 오늘 쉰다
        short = ((1 - d.ens) * (d.g < 0)).shift().fillna(0.0)
        d = d.iloc[1:]
        idle, short = idle.iloc[1:], short.iloc[1:]
        yrs = len(d) / 365
        row = {"쉬는 날 비율": float((idle > 0).mean()), "쉬는 돈 평균(모든 날)": float(idle.mean()), "쉬는 돈 평균(쉬는 날)": float(idle[idle > 0].mean()),
               "숏인 날 비율": float((short > 0).mean()), "현물만 꽉 찬 날(e = 1)": float((d.ens.shift().fillna(0) == 1).mean()),
               "펀딩 평균(8시간, 전체)": float(d.fund.mean() / 3), "펀딩 평균(8시간, 쉬는 날)": float(d.fund[idle > 0].mean() / 3),
               "캐리 상한(늘 들고 있음, 연)": float((idle * d.fund / 2).sum() / yrs), "캐리 상한(펀딩이 + 인 날만 — 미래를 본 값, 연)": float((idle * d.fund.clip(lower=0) / 2).sum() / yrs),
               "이자 상한(연)": {f"{r * 100:g}%": float(idle.mean() * r) for r in (0.015, 0.03, 0.05, 0.08)},
               "캐리만 하는 몫(자본의 절반에 펀딩, 해마다)": {str(y): float(d.fund[d.index.year == y].sum() / 2) for y in range(2020, 2027)},
               "해마다 쉬는 돈 평균": {str(y): float(idle[idle.index.year == y].mean()) for y in range(2020, 2027)},
               "해마다 캐리 상한": {str(y): float((idle * d.fund / 2)[idle.index.year == y].sum()) for y in range(2020, 2027)}}
        out["코인"][s] = row
        print(f"== {s}: 쉬는 날 {row['쉬는 날 비율'] * 100:.0f}% · 쉬는 돈 평균 {row['쉬는 돈 평균(모든 날)'] * 100:.1f}%(쉬는 날에는 {row['쉬는 돈 평균(쉬는 날)'] * 100:.0f}%) · 숏인 날 {row['숏인 날 비율'] * 100:.0f}% · e = 1 인 날 {row['현물만 꽉 찬 날(e = 1)'] * 100:.0f}%")
        print(f"   펀딩 평균 8시간 전체 {row['펀딩 평균(8시간, 전체)'] * 100:+.4f}% · 쉬는 날 {row['펀딩 평균(8시간, 쉬는 날)'] * 100:+.4f}%")
        print(f"   캐리 상한: 늘 {row['캐리 상한(늘 들고 있음, 연)'] * 100:+.2f}%/년 · + 인 날만 {row['캐리 상한(펀딩이 + 인 날만 — 미래를 본 값, 연)'] * 100:+.2f}%/년 | 이자 상한: " + " · ".join(f"{k} → {v * 100:+.2f}%/년" for k, v in row["이자 상한(연)"].items()))
        print("   해마다 쉬는 돈 평균 " + " ".join(f"{v * 100:.0f}%" for v in row["해마다 쉬는 돈 평균"].values()) + " | 캐리 상한 " + " ".join(f"{v * 100:+.2f}" for v in row["해마다 캐리 상한"].values())
              + " | 캐리만 하는 몫 " + " ".join(f"{v * 100:+.1f}" for v in row["캐리만 하는 몫(자본의 절반에 펀딩, 해마다)"].values()))
    both = {k: float(np.mean([out["코인"][s][k] for s in out["코인"]])) for k in ("캐리 상한(늘 들고 있음, 연)", "캐리 상한(펀딩이 + 인 날만 — 미래를 본 값, 연)", "쉬는 돈 평균(모든 날)")}
    out["묶음"] = both
    out["판정: 상한이 연 1% 를 넘나"] = {"캐리": bool(both["캐리 상한(펀딩이 + 인 날만 — 미래를 본 값, 연)"] > 0.01), "이자 5%": bool(both["쉬는 돈 평균(모든 날)"] * 0.05 > 0.01), "이자 8%": bool(both["쉬는 돈 평균(모든 날)"] * 0.08 > 0.01)}
    (C.OUT / "loop03.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("== 묶음:", {k: round(v * 100, 2) for k, v in both.items()}, "·", out["판정: 상한이 연 1% 를 넘나"])


if __name__ == "__main__":
    main()
