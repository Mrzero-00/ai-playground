"""LOOP.md 131회차: 국내 값(업비트)이 해외 값(바이낸스)을 늦게 따라오는 정도는 해마다 줄고 있는가.
사용법: python3 scripts/lab/loop131.py   → data/lab/loop131.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K
from loop122 import late
from loop128 import pack_from

DATA = C.ML.parent
END = "2026-11-22"
SYMS = ("BTC", "ETH")


def main():
    raw = {s: pd.read_csv(DATA / f"KRW-{s}.csv", parse_dates=["date"], index_col="date")[["high", "close"]].astype(float) for s in SYMS}
    idx = raw["BTC"].index.intersection(raw["ETH"].index)
    idx = idx[idx <= END]
    up = {s: raw[s].reindex(idx) for s in SYMS}
    bn = {s: pd.read_csv(C.ML / f"spot_{s}.csv", parse_dates=["date"], index_col="date").close.astype(float).reindex(idx).ffill() for s in SYMS}
    fx = pd.to_numeric(pd.read_csv(C.ML / "fx" / "DEXKOUS.csv", parse_dates=["observation_date"], index_col="observation_date").iloc[:, 0], errors="coerce").dropna().reindex(idx, method="ffill")
    out = {"made": datetime.now().isoformat(timespec="seconds"), "해": {}}
    coef = {}
    for s in SYMS:
        y = up[s].close.pct_change()
        X = pd.DataFrame({"b0": bn[s].pct_change(), "b1": bn[s].pct_change().shift(1), "b2": bn[s].pct_change().shift(2)})
        df = pd.concat([y.rename("y"), X], axis=1).dropna()
        for yr, g in df.groupby(df.index.year):
            if yr < 2018:
                continue
            A = np.column_stack([np.ones(len(g)), g[["b0", "b1", "b2"]].to_numpy()])
            b = np.linalg.lstsq(A, g.y.to_numpy(), rcond=None)[0]
            coef.setdefault(yr, {})[s] = [float(b[1]), float(b[2]), float(b[3])]
    prem = (up["BTC"].close / bn["BTC"]) / fx - 1
    # 해마다 수익: U · X · 바이낸스 꼴(원화)
    PK = {"U": {s: pack_from(up[s].close, up[s].high) for s in SYMS}, "X": {s: pack_from(up[s].close, up[s].high, ens=C.ensemble(bn[s])) for s in SYMS}, "B": {s: pack_from(bn[s]) for s in SYMS}}
    eq = {k: sum(K.sim(PK[k][s], 0.0, 0.0010, start="2018-05-01", spot_t=PK[k][s][0].ens.fillna(0.0).to_numpy(), short_t=np.zeros(len(idx)))[0] for s in SYMS) / 2 for k in PK}
    I = (up["BTC"].close / bn["BTC"]).ffill()
    eq["B"] = eq["B"] * I.reindex(eq["B"].index) / I.reindex(eq["B"].index).iloc[0]
    print("| 해 | 그날 계수 BTC · ETH | 전날 계수 | 이틀 전 계수 | 웃돈 하루 변화의 흔들림 | 웃돈 가운데 | U − 바이낸스 꼴 | X − U |")
    for yr in sorted(coef):
        r = {k: float(v[str(yr)].iloc[-1] / v[str(yr)].iloc[0] - 1) for k, v in eq.items() if str(yr) in v.index.year.astype(str)}
        pv, pm = float(prem[str(yr)].diff().std()), float(prem[str(yr)].median())
        out["해"][str(yr)] = dict(계수=coef[yr], 웃돈흔들림=pv, 웃돈가운데=pm, 수익=r)
        print(f"| {yr} | {coef[yr]['BTC'][0]:.2f} · {coef[yr]['ETH'][0]:.2f} | {coef[yr]['BTC'][1]:+.2f} · {coef[yr]['ETH'][1]:+.2f} | {coef[yr]['BTC'][2]:+.2f} · {coef[yr]['ETH'][2]:+.2f} | {pv * 100:.2f}%p | {pm * 100:+.1f}% | {(r.get('U', 0) - r.get('B', 0)) * 100:+.0f}%p | {(r.get('X', 0) - r.get('U', 0)) * 100:+.0f}%p |")
    early = np.mean([np.mean([coef[y][s][0] for s in SYMS]) for y in (2018, 2019, 2020, 2021)])
    lately = np.mean([np.mean([coef[y][s][0] for s in SYMS]) for y in (2024, 2025, 2026)])
    e1 = np.mean([np.mean([coef[y][s][1] for s in SYMS]) for y in (2018, 2019, 2020, 2021)])
    l1 = np.mean([np.mean([coef[y][s][1] for s in SYMS]) for y in (2024, 2025, 2026)])
    read = (f"시차가 줄고 있다 — 원화 시장의 덤은 줄어드는 쪽" if lately - early > 0.05 else "시차는 그대로다") + f"(그날 계수 2018 ~ 21 평균 {early:.3f} → 2024 ~ 26 평균 {lately:.3f} · 전날 계수 {e1:+.3f} → {l1:+.3f})"
    print("읽기: " + read)
    out.update(읽기=read, 그날계수=[float(early), float(lately)], 전날계수=[float(e1), float(l1)])
    (C.OUT / "loop131.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
