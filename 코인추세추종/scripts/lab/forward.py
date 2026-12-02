"""LOOP.md '앞으로 걷는 기록': 틀을 얼린 날(2026-11-22) 뒤의 표본 밖 성적 — 줄 여섯(126회차에 얼림).
사용법: python3 scripts/lab/forward.py [--write]   → data/lab/forward.json   (자료는 날마다 새로 고쳐지는 data/ml/spot_* · perp_* · funding_*)
  --write 면 LOOP.md 의 <!-- FORWARD:START --> ~ <!-- FORWARD:END --> 사이 표를 새로 쓴다(최근 30일은 날마다, 그 앞은 달의 마지막 날만).
주문 · 장부를 건드리지 않는다. 줄 · 비용 · 판별기 값은 바꾸지 않는다.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import regime_futures as R

FREEZE = R.END                      # "2026-11-22" — 백테스트 틀의 끝
R.END = "2099-12-31"                # 자료 끝까지 읽는다(아래 모듈들이 이 값을 가져간다)

import common as C                  # noqa: E402
import futkit as FK                 # noqa: E402
import loop103 as L3                # noqa: E402
import loopkit as K                 # noqa: E402

FC, SC = 0.001, 0.0015              # 기본 비용(선물 · 현물 편도) — 얼림
FROZEN = {"지금 봇 V0": 25.0933, "숏 없는 봇 N": 13.9937}
LINES = ("사서 들고 있기", "숏 없는 봇 N", "N + 거르개", "지금 봇 V0", "V0 + 거르개", "선물만 F1")


def main():
    P = FK.load()
    e = {s: pk[0].ens.fillna(0.0).to_numpy() for s, pk in P.items()}
    idx = {s: pk[0].index for s, pk in P.items()}
    bear = {s: (pk[0].g.to_numpy() < 0) for s, pk in P.items()}
    eb = L3.on(pd.Series(e["BTC"], index=idx["BTC"]), idx["ETH"])
    W = {False: dict(BTC=e["BTC"], ETH=e["ETH"]), True: dict(BTC=e["BTC"], ETH=np.minimum(e["ETH"], eb))}
    sl = {}                          # 줄 → 코인 → 평가액 곡선
    sl["사서 들고 있기"] = {s: P[s][0].s_close for s in P}
    for name, filt, short in (("숏 없는 봇 N", False, False), ("N + 거르개", True, False), ("지금 봇 V0", False, True), ("V0 + 거르개", True, True)):
        sl[name] = {s: K.sim(P[s], FC, SC, spot_t=W[filt][s], short_t=((1 - W[filt][s]) * bear[s]) if short else np.zeros(len(e[s])))[0] for s in P}
    sl["선물만 F1"] = {s: FK.simf(P[s], FK.target(P[s][0]), FC)[0] for s in P}
    fz = pd.Timestamp(FREEZE)
    # 맞춰 보기: 얼린 날까지는 백테스트 값과 같아야 한다
    for name, want in FROZEN.items():
        got = float(sum(q[fz] for q in sl[name].values()) / 2)
        print(f"맞춰 보기 {name}: 얼린 날 평가액 {got:.4f}배 · 얼린 값 {want:.4f}배")
        assert abs(got / want - 1) < 1e-4, (name, got, want)
    last = min(q.index[-1] for q in sl["지금 봇 V0"].values())
    days = sl["지금 봇 V0"]["BTC"].index
    days = days[(days > fz) & (days <= last)]
    rows = []
    for d in days:
        row = {"날": str(d.date())}
        for s in P:
            i = idx[s].get_loc(d)
            row[s] = dict(종가=float(P[s][0].s_close.iloc[i]), 현물비중=float(e[s][i]), 하락장=bool(bear[s][i]))
        row["거른ETH비중"] = float(W[True]["ETH"][idx["ETH"].get_loc(d)])
        for name in LINES:
            row[name] = float(np.mean([q[d] / q[fz] for q in sl[name].values()]) - 1)
        rows.append(row)
    out = {"made": datetime.now().isoformat(timespec="seconds"), "얼린날": FREEZE, "끝": str(last.date()), "rows": rows}
    (C.OUT / "forward.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))
    st = lambda x: "하락" if x["하락장"] else "—"
    head = ["| 날 | BTC 종가 · 비중 · 장 | ETH 종가 · 비중(거른 것) · 장 | " + " | ".join(LINES) + " |", "|---|---|---|" + "---|" * len(LINES)]
    fmt = lambda r: f"| {r['날']} | {r['BTC']['종가']:,.0f} · {r['BTC']['현물비중']:.2f} · {st(r['BTC'])} | {r['ETH']['종가']:,.0f} · {r['ETH']['현물비중']:.2f}({r['거른ETH비중']:.2f}) · {st(r['ETH'])} | " + " | ".join(f"{r[n] * 100:+.1f}%" for n in LINES) + " |"
    keep = [r for k, r in enumerate(rows) if k >= len(rows) - 30 or k == len(rows) - 1 or rows[k + 1]["날"][:7] != r["날"][:7]]
    table = head + [fmt(r) for r in keep]
    print(f"얼린 날 {FREEZE} 뒤 {len(rows)}일({rows[0]['날']} ~ {rows[-1]['날']}) — 얼린 날 종가 대비 누적 수익")
    print("\n".join(head + [fmt(r) for r in rows[-12:]]))
    if "--write" in sys.argv:
        md = Path(__file__).resolve().parents[2] / "LOOP.md"
        s = md.read_text(encoding="utf-8")
        a, b = "<!-- FORWARD:START -->", "<!-- FORWARD:END -->"
        assert s.count(a) == 1 and s.count(b) == 1
        s = s[:s.index(a) + len(a)] + f"\n(마지막으로 새로 쓴 때 {datetime.now().strftime('%Y-%m-%d %H:%M')} · 자료 끝 {rows[-1]['날']} · 얼린 날 뒤 {len(rows)}일)\n\n" + "\n".join(table) + "\n" + s[s.index(b):]
        md.write_text(s, encoding="utf-8")
        print("LOOP.md 의 '앞으로 걷는 기록' 을 새로 썼다")


if __name__ == "__main__":
    main()
