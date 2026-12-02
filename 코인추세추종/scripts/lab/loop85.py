"""LOOP.md 85회차: 숏 다리에 주식 추세 거르개 — 나스닥이 200일 평균선 아래일 때만 숏.
사용법: python3 scripts/lab/loop85.py   → data/lab/loop85.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop74 as L74
import loop76 as L76
import loop77 as L77
import loopkit as K
from loop15 import GRID, NOW
from regime3 import hyst, ztrail

FC, SC = K.COSTS["기본"]


def riskoff(index):
    """코인 일봉 날짜 → (나스닥 < SMA200, 나스닥 앙상블 == 0). D 날까지의 나스닥 종가."""
    nq = L74.fred("NASDAQCOM")
    a = (nq < nq.rolling(200, min_periods=200).mean())
    ens = sum((nq > nq.rolling(n, min_periods=n).mean()).astype(float) for n in (20, 50, 100, 200)) / 4
    b = (ens == 0) & nq.rolling(200, min_periods=200).mean().notna()
    days = pd.date_range(nq.index[0], index[-1])
    f = lambda s: s.astype(float).reindex(days).ffill().reindex(index).fillna(0.0).to_numpy() > 0
    return f(a), f(b)


def bears(d, cell):
    return hyst(ztrail(d.close, cell[0]).to_numpy(), cell[1], cell[2]) < 0


def forms(d, cell):
    e = d.ens.fillna(0.0).to_numpy()
    bear = bears(d, cell)
    off, off2 = riskoff(d.index)
    z = np.zeros(len(d))
    return {"현물만": (e, z), "V0": (e, (1 - e) * bear), "G1 숏 거르개": (e, (1 - e) * (bear & off)), "G2 숏 거르개(앙상블 0)": (e, (1 - e) * (bear & off2)),
            "G3 롱 거르개": (e * ~off, (1 - e) * bear), "G4 판별기 없이": (e, (1 - e) * off)}, off, bear


def run(pack, sp, sh, start):
    return K.sim(pack, FC, SC, start=start, spot_t=sp, short_t=sh)[0]


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    # 1. 평소 틀
    P = FK.load()
    eqs, cells = {}, {"V0": [], "G1 숏 거르개": []}
    for s, pk in P.items():
        d = pk[0]
        F, off, bear = forms(d, NOW)
        m = d.index >= K.START
        print(f"{s}: 위험 회피인 날 {off[m].mean() * 100:.0f}% · 하락장인 날 {bear[m].mean() * 100:.0f}% · 둘 다 {(off & bear)[m].mean() * 100:.0f}% (하락장의 {(off & bear)[m].sum() / max(1, bear[m].sum()) * 100:.0f}%)")
        for n, (sp, sh) in F.items():
            eqs[n, s] = run(pk, sp, sh, K.START)
    r1 = {}
    for n in ("현물만", "V0", "G1 숏 거르개", "G2 숏 거르개(앙상블 0)", "G3 롱 거르개", "G4 판별기 없이"):
        ev = K.evaluate((eqs[n, "BTC"] + eqs[n, "ETH"]) / 2)
        r1[n] = ev
        print(f"① {n:20s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}% | 해 " + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()), flush=True)
    med = {}
    for n in cells:
        evs = []
        for c in GRID:
            e2 = []
            for s, pk in P.items():
                sp, sh = forms(pk[0], c)[0][n]
                e2.append(run(pk, sp, sh, K.START))
            evs.append(K.evaluate(sum(e2) / 2))
        med[n] = {sp_: dict(배=float(np.median([x[sp_]["배"] for x in evs])), 샤프=float(np.median([x[sp_]["샤프"] for x in evs]))) for sp_ in ("전체", "찾는 기간", "확인 기간")}
        med[n]["현물만보다나은칸"] = int(sum(x["전체"]["배"] > r1["현물만"]["전체"]["배"] for x in evs))
        print(f"① {n} 36칸 가운데 | 전체 {med[n]['전체']['배']:.1f}배 {med[n]['전체']['샤프']:.2f} · 찾는 {med[n]['찾는 기간']['샤프']:.2f} · 확인 {med[n]['확인 기간']['배']:.2f}배 {med[n]['확인 기간']['샤프']:.2f} · 현물만보다 나은 칸 {med[n]['현물만보다나은칸']}/36", flush=True)
    g, v = r1["G1 숏 거르개"], r1["V0"]
    c1 = bool(g["찾는 기간"]["샤프"] >= v["찾는 기간"]["샤프"] and g["확인 기간"]["샤프"] >= v["확인 기간"]["샤프"] - 0.05 and med["G1 숏 거르개"]["전체"]["배"] > r1["현물만"]["전체"]["배"] and med["G1 숏 거르개"]["전체"]["배"] > med["V0"]["전체"]["배"])
    out["평소틀"] = dict(지금값={n: {sp_: {k: r1[n][sp_][k] for k in ("배", "샤프", "MDD")} for sp_ in ("전체", "찾는 기간", "확인 기간")} for n in r1}, 가운데=med)

    # 2. 2020 이전(현물 값 · 펀딩 C)
    r2 = {}
    for sym, (a, b) in L76.WIN.items():
        pack = L76.mkpack(L76.series(sym), -0.0003)
        d = pack[0]
        F, off, bear = forms(d, NOW)
        m = (d.index >= a)
        row = {n: L76.st(run(pack, sp, sh, a)) for n, (sp, sh) in F.items()}
        g1m = float(np.median([L76.st(run(pack, *forms(d, c)[0]["G1 숏 거르개"], a))["배"] for c in GRID]))
        r2[sym] = dict(rows=row, G1가운데=g1m, 위험회피=float(off[m].mean()))
        print(f"② {sym} {a[:7]} ~ {b[:7]} (위험 회피인 날 {off[m].mean() * 100:.0f}%): " + " · ".join(f"{n} {x['배']:.2f}배({x['샤프']:.2f})" for n, x in row.items()) + f" | G1 36칸 가운데 {g1m:.2f}배")
        print("     해마다 숏 몫(V0 / G1, %p): " + " · ".join(f"{y} {(row['V0']['해'][y] - row['현물만']['해'][y]) * 100:+.0f}/{(row['G1 숏 거르개']['해'][y] - row['현물만']['해'][y]) * 100:+.0f}" for y in row["V0"]["해"]), flush=True)
    c2 = bool(r2["BTC"]["rows"]["G1 숏 거르개"]["배"] >= r2["BTC"]["rows"]["현물만"]["배"])
    out["이전"] = r2

    # 3. 다른 큰 코인 여덟
    r3, ok = {}, []
    for sym in L77.ALTS:
        pack = L77.perp_pack(sym)
        d = pack[0]
        F = forms(d, NOW)[0]
        s0 = L76.st(run(pack, *F["현물만"], L77.S20))["배"]
        v0 = L76.st(run(pack, *F["V0"], L77.S20))["배"]
        g1 = L76.st(run(pack, *F["G1 숏 거르개"], L77.S20))["배"]
        mv = [L76.st(run(pack, *forms(d, c)[0]["V0"], L77.S20))["배"] for c in GRID]
        mg = [L76.st(run(pack, *forms(d, c)[0]["G1 숏 거르개"], L77.S20))["배"] for c in GRID]
        r3[sym] = dict(현물만=s0, V0=v0, G1=g1, V0가운데=float(np.median(mv)), G1가운데=float(np.median(mg)), G1나은칸=int(sum(x > s0 for x in mg)))
        if np.median(mg) > s0:
            ok.append(sym)
        x = r3[sym]
        print(f"③ {sym:4s} 현물만 {s0:6.2f}배 | V0 {v0:6.2f}배 · 36칸 가운데 {x['V0가운데']:6.2f}배 | G1 {g1:6.2f}배 · 36칸 가운데 {x['G1가운데']:6.2f}배 · 현물만보다 나은 칸 {x['G1나은칸']}/36", flush=True)
    c3 = len(ok) > 5
    out["다른코인"] = r3
    conds = {"① 평소 틀": c1, "② BTC 2013 ~ 2019": c2, "③ 여덟 코인": bool(c3)}
    n = sum(conds.values())
    verdict = "주식 추세 거르개가 숏 다리를 고친다 — 후보" if n == 3 else f"고치지 못한다({n}/3)"
    print(f"조건: {conds} (여덟 가운데 G1 가운데 > 현물만: {len(ok)}개 {ok}) → {verdict}")
    out.update(조건=conds, 넘은코인=ok, 판정=verdict)
    (C.OUT / "loop85.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
