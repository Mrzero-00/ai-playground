"""LOOP.md '앞으로 걷는 기록': 틀을 얼린 날(2026-11-22) 뒤의 표본 밖 성적 — 줄 여섯(126회차에 얼림).
사용법: python3 scripts/lab/forward.py [--write]   → data/lab/forward.json   (자료는 날마다 새로 고쳐지는 data/ml/spot_* · perp_* · funding_*)
  --write 면 LOOP.md 의 <!-- FORWARD:START --> ~ <!-- FORWARD:END --> 사이 표를 새로 쓴다(최근 30일은 날마다, 그 앞은 달의 마지막 날만).
  둘째 표(<!-- FORWARD2:START --> ~ <!-- FORWARD2:END -->, 130회차에 얼림): 원화 시장 줄 셋 — 업비트 사서 들고 있기 · U(신호 · 거래 업비트) · X(신호 바이낸스 · 거래 업비트), 비용 0.10%, 원화.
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
from loop128 import pack_from       # noqa: E402

FC, SC = 0.001, 0.0015              # 기본 비용(선물 · 현물 편도) — 얼림
FROZEN = {"지금 봇 V0": 25.0933, "숏 없는 봇 N": 13.9937}
LINES = ("사서 들고 있기", "숏 없는 봇 N", "N + 거르개", "지금 봇 V0", "V0 + 거르개", "선물만 F1")
KRW_COST = 0.0010                   # 원화 시장 줄의 비용(편도) — 얼림
KRW_FROZEN = {"U": 33.9, "X": 43.8}
KRW_LINES = ("업비트 사서 들고 있기", "U", "X")


def write_block(a, b, body):
    md = Path(__file__).resolve().parents[2] / "LOOP.md"
    s = md.read_text(encoding="utf-8")
    assert s.count(a) == 1 and s.count(b) == 1, (a, b)
    md.write_text(s[:s.index(a) + len(a)] + "\n" + body + "\n" + s[s.index(b):], encoding="utf-8")


def thin(rows):
    return [r for k, r in enumerate(rows) if k >= len(rows) - 30 or k == len(rows) - 1 or rows[k + 1]["날"][:7] != r["날"][:7]]


def krw_table(fz):
    """원화 시장 줄 셋(130회차에 얼림) → rows."""
    data = C.ML.parent
    raw = {s: pd.read_csv(data / f"KRW-{s}.csv", parse_dates=["date"], index_col="date")[["high", "close"]].astype(float) for s in ("BTC", "ETH")}
    idx = raw["BTC"].index.intersection(raw["ETH"].index)
    up = {s: raw[s].reindex(idx) for s in raw}
    bn = {s: pd.read_csv(C.ML / f"spot_{s}.csv", parse_dates=["date"], index_col="date").close.astype(float).reindex(idx).ffill() for s in raw}
    PK = {"U": {s: pack_from(up[s].close, up[s].high) for s in raw}, "X": {s: pack_from(up[s].close, up[s].high, ens=C.ensemble(bn[s])) for s in raw}}
    sl = {"업비트 사서 들고 있기": {s: up[s].close for s in raw}}
    for k in ("U", "X"):
        sl[k] = {s: K.sim(PK[k][s], 0.0, KRW_COST, spot_t=PK[k][s][0].ens.fillna(0.0).to_numpy(), short_t=np.zeros(len(idx)))[0] for s in raw}
        got = float(sum(q[fz] for q in sl[k].values()) / 2)
        print(f"맞춰 보기 원화 시장 {k}: 얼린 날 평가액 {got:.1f}배 · 얼린 값 {KRW_FROZEN[k]:.1f}배")
        assert abs(got / KRW_FROZEN[k] - 1) < 0.005, (k, got)
    last = min(up[s].close.dropna().index[-1] for s in raw)
    rows = []
    for d in idx[(idx > fz) & (idx <= last)]:
        row = {"날": str(d.date())}
        for s in raw:
            row[s] = dict(종가=float(up[s].close[d]), U=float(PK["U"][s][0].ens[d]), X=float(PK["X"][s][0].ens[d]))
        for name in KRW_LINES:
            row[name] = float(np.mean([q[d] / q[fz] for q in sl[name].values()]) - 1)
        rows.append(row)
    return rows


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
    krw = krw_table(fz)
    out = {"made": datetime.now().isoformat(timespec="seconds"), "얼린날": FREEZE, "끝": str(last.date()), "rows": rows, "원화시장": krw}
    (C.OUT / "forward.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))
    st = lambda x: "하락" if x["하락장"] else "—"
    head = ["| 날 | BTC 종가 · 비중 · 장 | ETH 종가 · 비중(거른 것) · 장 | " + " | ".join(LINES) + " |", "|---|---|---|" + "---|" * len(LINES)]
    fmt = lambda r: f"| {r['날']} | {r['BTC']['종가']:,.0f} · {r['BTC']['현물비중']:.2f} · {st(r['BTC'])} | {r['ETH']['종가']:,.0f} · {r['ETH']['현물비중']:.2f}({r['거른ETH비중']:.2f}) · {st(r['ETH'])} | " + " | ".join(f"{r[n] * 100:+.1f}%" for n in LINES) + " |"
    table = head + [fmt(r) for r in thin(rows)]
    print(f"얼린 날 {FREEZE} 뒤 {len(rows)}일({rows[0]['날']} ~ {rows[-1]['날']}) — 얼린 날 종가 대비 누적 수익")
    print("\n".join(head + [fmt(r) for r in rows[-12:]]))
    head2 = ["| 날 | BTC 원화 종가 · 비중 U · X | ETH 원화 종가 · 비중 U · X | " + " | ".join(KRW_LINES) + " |", "|---|---|---|" + "---|" * len(KRW_LINES)]
    fmt2 = lambda r: f"| {r['날']} | {r['BTC']['종가']:,.0f} · {r['BTC']['U']:.2f} · {r['BTC']['X']:.2f} | {r['ETH']['종가']:,.0f} · {r['ETH']['U']:.2f} · {r['ETH']['X']:.2f} | " + " | ".join(f"{r[n] * 100:+.1f}%" for n in KRW_LINES) + " |"
    print(f"원화 시장 줄({krw[0]['날']} ~ {krw[-1]['날']}, 원화 · 비용 {KRW_COST * 100:.2f}%)")
    print("\n".join(head2 + [fmt2(r) for r in krw[-12:]]))
    if "--write" in sys.argv:
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        write_block("<!-- FORWARD:START -->", "<!-- FORWARD:END -->", f"(마지막으로 새로 쓴 때 {stamp} · 자료 끝 {rows[-1]['날']} · 얼린 날 뒤 {len(rows)}일)\n\n" + "\n".join(table))
        write_block("<!-- FORWARD2:START -->", "<!-- FORWARD2:END -->", f"(마지막으로 새로 쓴 때 {stamp} · 자료 끝 {krw[-1]['날']} · 얼린 날 뒤 {len(krw)}일)\n\n" + "\n".join(head2 + [fmt2(r) for r in thin(krw)]))
        print("LOOP.md 의 '앞으로 걷는 기록' 두 표를 새로 썼다")


if __name__ == "__main__":
    main()
