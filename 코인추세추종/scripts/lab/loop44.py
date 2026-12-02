"""LOOP.md 44회차: 롱을 드는 값 — 무기한(펀딩) 대 분기물(베이시스). ① 해마다 재기 ② F1 의 롱 다리를 분기물로(Q1) · 싼 쪽으로(Q2).
사용법: python3 scripts/lab/loop44.py   → data/lab/loop44.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K

START = "2021-03-01"
SP = {"전체": (START, K.END), "찾는 기간": (START, "2023-12-31"), "확인 기간": ("2024-01-01", K.END)}


def deliveries():
    out = []
    for y in range(2021, 2028):
        for m in (3, 6, 9, 12):
            d = pd.Timestamp(year=y, month=m, day=1) + pd.offsets.MonthEnd(0)
            while d.weekday() != 4:
                d -= pd.Timedelta(days=1)
            out.append(d)
    return pd.DatetimeIndex(out)


DEL = deliveries()


def carry(sym, d):
    """날마다: 분기물 보유 비용 c(무기한 수익 − 분기물 수익, 만기일은 0), 만기일 여부, 연 환산 베이시스, 지난 30일 펀딩의 연 환산."""
    q = pd.read_csv(C.ML / f"quarter_{sym}.csv", parse_dates=["date"], index_col="date").close.astype(float).reindex(d.index)
    c = d.close.pct_change() - q.pct_change()
    is_del = d.index.isin(DEL)
    c[is_del] = 0.0
    nxt = DEL[np.searchsorted(DEL, d.index, side="right").clip(max=len(DEL) - 1)]
    dte = np.maximum((nxt - d.index).days, 1)
    ab = (q / d.s_close - 1) * 365 / dte
    f30 = d.fund.rolling(30).sum() * 365 / 30
    return c, is_del, ab, f30, q


def stats(eq, a, b):
    s = eq[(eq.index >= pd.Timestamp(a) - pd.Timedelta(days=1)) & (eq.index <= b)]
    return K.stats(s)


def run(P, mode, cost="기본"):
    fc = K.COSTS[cost][0]
    eqs, cnts = [], []
    for sym, p in P.items():
        d = p[0]
        x = FK.target(d, 1.0, 1.0)
        kw = {}
        if mode != "F1":
            c, is_del, ab, f30, q = carry(sym, d)
            have = q.notna().to_numpy() & c.notna().to_numpy()
            use = have.copy() if mode == "Q1" else (have & (ab.shift(1) < f30.shift(1)).fillna(False).to_numpy())
            kw = dict(fund_long=np.where(use, c.fillna(0.0).to_numpy(), d.fund.to_numpy()), roll=is_del & use)
            cnts.append(float(use[d.index >= START].mean()))
        eq, cnt, _ = FK.simf(p, x, fc, start=START, **kw)
        eqs.append(eq)
    port = sum(eqs) / len(eqs)
    return {n: stats(port, a, b) for n, (a, b) in SP.items()}, {str(y): float(port[port.index.year == y].iloc[-1] / port[port.index.year <= y - 1].iloc[-1] - 1) if y > 2021 else float(port[port.index.year == y].iloc[-1] / port.iloc[0] - 1) for y in range(2021, 2027)}, (float(np.mean(cnts)) if cnts else 0.0)


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "재기": {}, "꼴": {}}
    print("== ① 해마다 롱을 드는 값(연 %, 늘 롱일 때 / 봇의 롱 비중 e 로 잰 것): 무기한 펀딩 대 분기물(베이시스 몫, 갈아타는 비용 연 0.8% 는 따로)")
    for sym, p in P.items():
        d = p[0]
        c, is_del, ab, f30, q = carry(sym, d)
        e = d.ens.fillna(0.0).shift(1)
        m = (d.index >= START) & (d.index <= K.END) & q.notna().to_numpy()
        rows = {}
        for y in list(range(2021, 2027)) + ["전체"]:
            mm = m & ((d.index.year == y) if y != "전체" else True)
            n = mm.sum()
            rows[str(y)] = dict(펀딩=float(d.fund[mm].sum() * 365 / n), 분기물=float(c[mm].sum() * 365 / n), 펀딩e=float((d.fund * e)[mm].sum() * 365 / n), 분기물e=float((c * e)[mm].sum() * 365 / n),
                                연환산베이시스=float(ab[mm].median()), 분기물이싼날=float((ab < f30)[mm].mean()), e=float(e[mm].mean()))
        out["재기"][sym] = rows
        print(f"{sym} | " + " | ".join(f"{y} 펀딩 {v['펀딩'] * 100:+.1f} 분기물 {v['분기물'] * 100:+.1f} (e 로 {v['펀딩e'] * 100:+.1f} 대 {v['분기물e'] * 100:+.1f}) 베이시스 가운데 {v['연환산베이시스'] * 100:+.1f} 싼 날 {v['분기물이싼날'] * 100:.0f}%" for y, v in rows.items()), flush=True)
    print("== ② F1 의 롱 다리를 분기물로(2021-03-01 시작)")
    R = {}
    for mode in ("F1", "Q1", "Q2"):
        ev, yrs, use = run(P, mode)
        hv = run(P, mode, "견고성")[0]
        R[mode] = dict(기본=ev, 견고성=hv, 해=yrs, 분기물인날=use)
        print(f"{mode} | 전체 {ev['전체']['배']:.2f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:.2f}배 {ev['찾는 기간']['샤프']:.2f} | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}%"
              f" | 견고성 확인 {hv['확인 기간']['배']:.2f}배 {hv['확인 기간']['샤프']:.2f} | 분기물로 든 날 {use * 100:.0f}% | 해 " + " ".join(f"{v * 100:+.0f}" for v in yrs.values()), flush=True)
    out["꼴"] = R
    pick = max(("Q1", "Q2"), key=lambda n: R[n]["기본"]["찾는 기간"]["샤프"])
    a, f = R[pick], R["F1"]
    ok = a["기본"]["확인 기간"]["샤프"] > f["기본"]["확인 기간"]["샤프"] and a["기본"]["확인 기간"]["배"] >= f["기본"]["확인 기간"]["배"] and a["견고성"]["확인 기간"]["샤프"] > f["견고성"]["확인 기간"]["샤프"]
    out["판정"] = dict(고른꼴=pick, 판정="선물만 가운데 낫다" if ok else "기각")
    print(f"고른 꼴: {pick} → {'선물만 가운데 낫다' if ok else '기각'}")
    (C.OUT / "loop44.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
