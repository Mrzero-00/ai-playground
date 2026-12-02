"""LOOP.md 56회차: 지금 봇 + 변동성 줄이기(Va) 굳기 2 — 판별기 36칸 · 판단 시각.
사용법: python3 scripts/lab/loop56.py   → data/lab/loop56.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loop19 as L19
import loopkit as K
from loop15 import GRID
from loop35 import kpath
from regime3 import hyst, ztrail

CELLS = {"σ* 60% · N 30": (0.6, 30), "σ* 40% · N 20": (0.4, 20)}
START2 = "2021-01-01"
SP2 = {"전체": (START2, K.END), "찾는 기간": (START2, "2023-12-31"), "확인 기간": ("2024-01-01", K.END)}


def port(P, bears, cell=None, start=K.START):
    fc, sc = K.COSTS["기본"]
    eqs = []
    for s, p in P.items():
        d = p[0]
        e = d.ens.fillna(0.0).to_numpy()
        k = kpath(d, cell[0], cell[1], kmax=1.0) if cell else 1.0
        eqs.append(K.sim(p, fc, sc, spot_t=k * e, short_t=k * (1 - e) * bears[s], start=start)[0])
    return sum(eqs) / len(eqs)


def st2(eq):
    return {n: K.stats(eq[(eq.index >= pd.Timestamp(a) - pd.Timedelta(days=1)) & (eq.index <= b)]) for n, (a, b) in SP2.items()}


def main():
    P = K.load()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "판별기": {}, "시각": {}}
    print("== (가) 판별기 36칸")
    rows = []
    for (w, a, b) in GRID:
        bears = {s: hyst(ztrail(p[0].close, w).to_numpy(), a, b) < 0 for s, p in P.items()}
        r = {"V0꼴": K.evaluate(port(P, bears))}
        for cn, cell in CELLS.items():
            r[cn] = K.evaluate(port(P, bears, cell))
        rows.append(r)
    for cn in CELLS:
        ok = sum(r[cn]["전체"]["MDD"] > r["V0꼴"]["전체"]["MDD"] and r[cn]["확인 기간"]["샤프"] > r["V0꼴"]["확인 기간"]["샤프"] - 0.02 for r in rows)
        shallow = sum(r[cn]["전체"]["MDD"] > r["V0꼴"]["전체"]["MDD"] for r in rows)
        fs = sum(r[cn]["전체"]["샤프"] > r["V0꼴"]["전체"]["샤프"] for r in rows)
        cs = sum(r[cn]["확인 기간"]["샤프"] > r["V0꼴"]["확인 기간"]["샤프"] for r in rows)
        med = lambda nm, sp, f: float(np.median([r[nm][sp][f] for r in rows]))
        share = ok / len(rows)
        read = "낙폭 손잡이로 굳다" if share > 0.8 else ("대체로 그렇다" if share >= 0.5 else "값에 기댄다")
        out["판별기"][cn] = dict(통과=ok, 낙폭얕음=shallow, 전체샤프위=fs, 확인샤프위=cs, 읽기=read)
        print(f"{cn}: 낙폭 얕고 확인 샤프 유지 {ok}/36 ({share * 100:.0f}%) → {read} · 낙폭이 얕은 칸 {shallow}/36 · 전체 샤프 위 {fs}/36 · 확인 샤프 위 {cs}/36")
        for nm in ("V0꼴", cn):
            print(f"   {nm:14s} 가운데 | 전체 {med(nm, '전체', '배'):5.1f}배 샤프 {med(nm, '전체', '샤프'):.2f} 낙폭 {med(nm, '전체', 'MDD') * 100:.0f}% | 찾는 샤프 {med(nm, '찾는 기간', '샤프'):.2f} | 확인 {med(nm, '확인 기간', '배'):.2f}배 샤프 {med(nm, '확인 기간', '샤프'):.2f} 낙폭 {med(nm, '확인 기간', 'MDD') * 100:.0f}%")
    print("== (나) 판단 시각(무기한 종가로 어림, 2021-01-01 시작)")
    h1 = {s: pd.read_csv(C.ML / f"perp1h_{s}.csv", parse_dates=["time"], index_col="time")[["open", "high", "low"]].astype(float) for s in ("BTC", "ETH")}
    h1 = {s: x[~x.index.duplicated()].sort_index() for s, x in h1.items()}
    wins = {cn: 0 for cn in CELLS}
    for hour in (0, 4, 8, 12, 16, 20):
        packs = {s: L19.build(s, hour, h1[s]) for s in ("BTC", "ETH")}
        bears = {s: p[0].g.to_numpy() < 0 for s, p in packs.items()}
        base = st2(port(packs, bears, start=START2))
        row = {"V0꼴": base}
        line = f"{hour:2d}시 | 지금 봇 꼴 {base['전체']['배']:5.2f}배 {base['전체']['샤프']:.2f} {base['전체']['MDD'] * 100:.0f}% (확인 {base['확인 기간']['샤프']:.2f})"
        for cn, cell in CELLS.items():
            v = st2(port(packs, bears, cell, start=START2))
            row[cn] = v
            ok = v["전체"]["MDD"] > base["전체"]["MDD"] and v["전체"]["샤프"] >= base["전체"]["샤프"]
            wins[cn] += ok
            line += f" | {cn} {v['전체']['배']:5.2f}배 {v['전체']['샤프']:.2f} {v['전체']['MDD'] * 100:.0f}% (확인 {v['확인 기간']['샤프']:.2f}){' ✓' if ok else ''}"
        out["시각"][hour] = row
        print(line, flush=True)
    reads = {cn: ("시각에 굳다" if n >= 5 else ("대체로 그렇다" if n >= 3 else "시각에 기댄다")) for cn, n in wins.items()}
    out["시각 읽기"] = dict(이긴시각=wins, 읽기=reads)
    print("낙폭이 얕고 전체 샤프가 낮지 않은 시각 수:", wins, "→", reads)
    (C.OUT / "loop56.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
