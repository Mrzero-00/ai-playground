"""LOOP.md 90회차: 같은 거래소 안의 펀딩 차이 — USDT 무기한 숏 + 코인 마진 무기한 롱(값 중립).
사용법: python3 scripts/lab/loop90.py   → data/lab/loop90.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loop75 as L75

S0, SPLIT, END = "2020-09-01", "2024-01-01", "2026-11-22"


def day(path):
    f = pd.read_csv(path)
    t = pd.to_datetime(f.time, utc=True, format="mixed").dt.tz_localize(None)
    return f.rate.astype(float).groupby((t - pd.Timedelta(seconds=1)).dt.normalize().values).sum()


def st(r):
    eq = (1 + r).cumprod()
    yrs = len(r) / 365
    return dict(수익=float(eq.iloc[-1] - 1), 연=float(eq.iloc[-1] ** (1 / yrs) - 1), 변동성=float(r.std() * np.sqrt(365)), 샤프=float(r.mean() / r.std() * np.sqrt(365)) if r.std() > 0 else 0.0, 낙폭=float((eq / eq.cummax() - 1).min()))


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    days = pd.date_range(S0, END)
    R = {}
    for s in ("BTC", "ETH"):
        u = pd.read_csv(C.ML / f"perp_{s}.csv", parse_dates=["date"], index_col="date").close.astype(float).reindex(days)
        c = pd.read_csv(C.ML / "coinm" / f"perp_{s}.csv", parse_dates=["date"], index_col="date").close.astype(float).reindex(days)
        fu, fc_ = day(C.ML / f"funding_{s}.csv").reindex(days).fillna(0.0), day(C.ML / "coinm" / f"funding_{s}.csv").reindex(days).fillna(0.0)
        j = pd.concat([u.rename("u"), c.rename("c")], axis=1).dropna()
        prem = (j.c / j.u - 1)
        print(f"{s}: 코인 마진 ÷ USDT 마진 − 1(종가) 평균 {prem.mean() * 100:+.3f}% · 1 ~ 99% {prem.quantile(0.01) * 100:+.2f} ~ {prem.quantile(0.99) * 100:+.2f}% · 끝 {prem.min() * 100:+.2f} ~ {prem.max() * 100:+.2f}%")
        for g in (0.5, 2.5):
            for cost in (0.001, 0.0025):
                r, ex, liq = L75.pair(j.u, j.c, fu.reindex(j.index), fc_.reindex(j.index), g, cost)
                R[s, g, cost] = r
                a, b = st(r), st(r[r.index >= SPLIT])
                d = st(r[r.index < SPLIT])
                yr = {str(y): float((1 + x).prod() - 1) for y, x in r.groupby(r.index.year)}
                out["rows"][f"{s} · g {g} · 비용 {cost * 100:.2f}%"] = dict(전체=a, 찾는=d, 확인=b, 해=yr, 펀딩=ex["펀딩"], 값=ex["값"], 청산=liq)
                print(f"{s} g {g} 비용 {cost * 100:.2f}% | 전체 {a['수익'] * 100:+6.1f}% (연 {a['연'] * 100:+.2f}%) 샤프 {a['샤프']:.2f} 낙폭 {a['낙폭'] * 100:.1f}% | 찾는 연 {d['연'] * 100:+.2f}% · 확인 연 {b['연'] * 100:+.2f}% (샤프 {b['샤프']:.2f}) | 받은 순 펀딩 {ex['펀딩'] * 100:+.1f}% · 값 차이 손익 {ex['값'] * 100:+.1f}% | 청산 {liq or '없음'} | 해 " + " ".join(f"{v * 100:+.1f}" for v in yr.values()), flush=True)
    conds = {}
    for s in ("BTC", "ETH"):
        row = out["rows"][f"{s} · g 0.5 · 비용 0.10%"]
        conds[s] = bool(row["확인"]["수익"] > 0 and all(row["해"][y] > 0 for y in ("2024", "2025", "2026")))
    verdict = "받을 차이가 있다" if all(conds.values()) else "지금은 없다"
    print(f"조건(g 0.5 · 비용 0.10%): {conds} → {verdict}")
    out.update(조건=conds, 판정=verdict)
    (C.OUT / "loop90.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
