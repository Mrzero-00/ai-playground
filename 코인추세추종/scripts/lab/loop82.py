"""LOOP.md 82회차: 판단을 여섯 시각(0 · 4 · 8 · 12 · 16 · 20시 UTC)으로 나눠 하기 — 시각의 운을 줄이는가.
사용법: python3 scripts/lab/loop82.py   → data/lab/loop82.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loop19 as L19
import loopkit as K

T0, SPLIT = L19.T0, "2024-01-01"
HOURS = L19.HOURS


def wk_sharpe(eq):
    w = eq.resample("W-MON").last().dropna()
    r = w.pct_change().dropna()
    return float(r.mean() / r.std() * np.sqrt(52)) if len(r) > 3 and r.std() > 0 else 0.0


def stat(eq):
    a, b = eq[eq.index < SPLIT], eq[eq.index >= SPLIT]
    return dict(배=float(eq.iloc[-1] / eq.iloc[0]), 샤프=wk_sharpe(eq), 찾는=wk_sharpe(a), 확인=wk_sharpe(b), 낙폭=float((eq / eq.cummax() - 1).min()), 확인배=float(b.iloc[-1] / b.iloc[0]))


def main():
    fc, sc = K.COSTS["기본"]
    m1 = {s: K.spot1m(s) for s in ("BTC", "ETH")}
    grid = pd.date_range(pd.Timestamp(T0), pd.Timestamp(K.END) + pd.Timedelta(days=1), freq="4h")
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    curves = {"현물 봇": {}, "V0": {}}
    for h in HOURS:
        packs = {s: L19.build(s, h, m1[s]) for s in ("BTC", "ETH")}
        for bn in curves:
            eqs = []
            for s, p in packs.items():
                kw = dict(short_t=np.zeros(len(p[0]))) if bn == "현물 봇" else {}
                eq = K.sim(p, fc, sc, start=T0, **kw)[0]
                eq.index = eq.index + pd.Timedelta(days=1, hours=h)      # 그 일봉이 닫힌 실제 시각
                eqs.append(eq.reindex(grid, method="ffill").fillna(1.0))
            curves[bn][h] = sum(eqs) / 2
        print(f"{h}시 끝", flush=True)
    conds = {}
    for bn, cs in curves.items():
        singles = {h: stat(c) for h, c in cs.items()}
        tr = sum(cs.values()) / len(cs)
        ts = stat(tr)
        med = {k: float(np.median([v[k] for v in singles.values()])) for k in ts}
        lo = {k: float(min(v[k] for v in singles.values())) for k in ts}
        hi = {k: float(max(v[k] for v in singles.values())) for k in ts}
        # 시각의 운: 같은 시작 주의 1년 수익이 여섯 시각에서 벌어지는 폭
        W = pd.DataFrame({h: c.resample("W-MON").last() for h, c in cs.items()}).dropna()
        y1 = (W.shift(-52) / W - 1).dropna()
        spread = (y1.max(axis=1) - y1.min(axis=1))
        wt = tr.resample("W-MON").last().dropna()
        y1t = (wt.shift(-52) / wt - 1).dropna()
        luck = dict(폭가운데=float(spread.median()), 폭가장큼=float(spread.max()), 하나짜리표준편차=float(y1.std(axis=1).median()), 나눈꼴과평균차=float((y1t - y1.mean(axis=1)).abs().median()),
                    하나짜리손실비율=float((y1 < 0).mean().mean()), 나눈꼴손실비율=float((y1t < 0).mean()), 하나짜리나쁜1년=float(y1.min().min()), 나눈꼴나쁜1년=float(y1t.min()))
        for h, v in singles.items():
            print(f"[{bn}] {h:2d}시 | {v['배']:5.1f}배 · 주 샤프 {v['샤프']:.2f} (찾는 {v['찾는']:.2f} · 확인 {v['확인']:.2f}) · 낙폭 {v['낙폭'] * 100:.0f}% · 확인 {v['확인배']:.2f}배")
        print(f"[{bn}] 하나짜리 가운데(최저 ~ 최고) | {med['배']:5.1f}배({lo['배']:.1f} ~ {hi['배']:.1f}) · 주 샤프 {med['샤프']:.2f}({lo['샤프']:.2f} ~ {hi['샤프']:.2f}) · 찾는 {med['찾는']:.2f} · 확인 {med['확인']:.2f}({lo['확인']:.2f} ~ {hi['확인']:.2f}) · 낙폭 {med['낙폭'] * 100:.0f}%({lo['낙폭'] * 100:.0f} ~ {hi['낙폭'] * 100:.0f})")
        print(f"[{bn}] 나눈 꼴(여섯 시각 6분의 1 씩) | {ts['배']:5.1f}배 · 주 샤프 {ts['샤프']:.2f} (찾는 {ts['찾는']:.2f} · 확인 {ts['확인']:.2f}) · 낙폭 {ts['낙폭'] * 100:.0f}% · 확인 {ts['확인배']:.2f}배")
        print(f"[{bn}] 시각의 운: 같은 주에 시작한 1년 수익이 여섯 시각에서 벌어진 폭 가운데 {luck['폭가운데'] * 100:.0f}%p · 가장 큼 {luck['폭가장큼'] * 100:.0f}%p | 1년 손실 비율 하나짜리 평균 {luck['하나짜리손실비율'] * 100:.0f}% · 나눈 꼴 {luck['나눈꼴손실비율'] * 100:.0f}% | 가장 나쁜 1년 하나짜리 {luck['하나짜리나쁜1년'] * 100:.0f}% · 나눈 꼴 {luck['나눈꼴나쁜1년'] * 100:.0f}%", flush=True)
        c = dict(전체=ts["샤프"] > med["샤프"], 찾는=ts["찾는"] > med["찾는"], 확인=ts["확인"] > med["확인"], 낙폭=ts["낙폭"] > med["낙폭"])
        conds[bn] = c
        out["rows"][bn] = dict(하나짜리={str(h): v for h, v in singles.items()}, 가운데=med, 최저=lo, 최고=hi, 나눈꼴=ts, 운=luck, 조건={k: bool(v) for k, v in c.items()})
    spot_ok = all(conds["현물 봇"].values())
    v0_n = sum(conds["V0"].values())
    verdict = "나눠 판단하기가 흔들림을 줄인다" + (" — 숏이 있어도 같다" if v0_n >= 3 else " — 숏이 있으면 아니다") if spot_ok else "덤이 없다"
    print(f"조건: 현물 봇 {conds['현물 봇']} · V0 {conds['V0']} → {verdict}")
    out.update(판정=verdict)
    (C.OUT / "loop82.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
