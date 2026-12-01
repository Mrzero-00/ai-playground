"""볼린저 하단 매수 + 2% 익절 (RESEARCH.md '볼린저 하단 매수 + 2% 익절', 2026-12-01 등록).
바이낸스 현물 1분봉 2022 ~ 2026-11 → 15분 · 1시간 · 4시간 · 1일. 손절 없음 · 2% · 5% × 거르기 항상 · 횡보장만 = 24칸, BTC · ETH.
신호는 봉 종가(종가 < 20봉 SMA − 2σ)에 내고 그 종가에 산다. 익절 · 손절은 다음 봉부터 실제 고가 · 저가로, 같은 봉에서 둘 다면 손절.
사용법: python3 scripts/lab/bb_tp.py   → data/lab/bb_tp.json
"""
import json
import math
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
from indicators import sma
from regime3 import hyst, ztrail
from shortterm import SPLIT, bars, bench, daily_equity, load, periods, stats

SYMS = ["BTC", "ETH"]
TFS = {"15분": "15min", "1시간": "1h", "4시간": "4h", "1일": "1D"}
STOPS = {"손절 없음": None, "손절 2%": 0.02, "손절 5%": 0.05}
FILTERS = ["항상", "횡보장만"]
COSTS = {"0": 0.0, "0.10%": 0.001, "0.25%": 0.0025}
TP = 0.02
YEARS = [2022, 2023, 2024, 2025, 2026]


def sideways_days(sym):
    """판별기 (나): 현물 일봉 종가 30일 z, hyst 1 / 0.5. 날짜 D 의 값 = D−1 마감 일봉의 상태가 0(횡보)인가."""
    d = pd.read_csv(C.ML / f"spot_{sym}.csv", parse_dates=["date"], index_col="date").close.astype(float)
    g = pd.Series(hyst(ztrail(d, 30).to_numpy()), index=d.index)
    return (g == 0).shift(1, fill_value=False)


def sim(b, enter, stop):
    """롱만. 봉마다 (수익률, 체결 수), 거래 목록 (진입 봉, 청산 봉, 비용 전 수익, 익절인가)."""
    o, h, l, c = (b[k].to_numpy() for k in ("open", "high", "low", "close"))
    n = len(c)
    r, f, trades = np.zeros(n), np.zeros(n), []
    pos, entry, ei = False, 0.0, 0
    for i in range(1, n):
        if pos:
            tp = entry * (1 + TP)
            sp = entry * (1 - stop) if stop else -1.0
            px = None
            if l[i] <= sp:
                px, win = (o[i] if o[i] < sp else sp), False
            elif h[i] >= tp:
                px, win = (o[i] if o[i] > tp else tp), True
            if px is None:
                r[i] = c[i] / c[i - 1] - 1
                continue
            r[i] = px / c[i - 1] - 1
            f[i] += 1
            trades.append((ei, i, px / entry - 1, win))
            pos = False
            continue  # 판 봉에서는 다시 사지 않는다
        if enter[i]:
            pos, entry, ei = True, c[i], i
            f[i] += 1
    return r, f, trades, pos


def yearly(eq):
    out = {}
    for y in YEARS:
        a = eq[eq.index.year < y]
        b = eq[eq.index.year == y]
        if len(b):
            out[y] = float(b.iloc[-1] / (a.iloc[-1] if len(a) else b.iloc[0]) - 1)
    return out


def main():
    data = {s: load(s) for s in SYMS}
    start = max(d.index[0] for d in data.values()).normalize()
    end = min(d.index[-1] for d in data.values()).normalize() - pd.Timedelta(days=1)
    side = {s: sideways_days(s) for s in SYMS}
    res = {}
    for tf, rule in TFS.items():
        for s in SYMS:
            b = bars(data[s], rule)
            b = b[b.index < end + pd.Timedelta(days=1)]
            mins = (b.index[1] - b.index[0]).total_seconds() / 60
            c = b.close
            low = sma(c, 20) - 2 * c.rolling(20).std()
            below = (c < low).to_numpy()
            ok = side[s].reindex(b.index.normalize()).fillna(False).to_numpy()
            for flt in FILTERS:
                enter = below & ok if flt == "횡보장만" else below
                for sname, stop in STOPS.items():
                    r, f, tr, still = sim(b, enter, stop)
                    key = f"{tf}|{sname}|{flt}"
                    cell = res.setdefault(key, dict(tf=tf, stop=sname, filter=flt, sleeves={}))
                    held = sum(t[1] - t[0] for t in tr) / len(b)
                    g = float(np.sum(np.log1p(r)))
                    F = float(f.sum())
                    cell["sleeves"][s] = dict(
                        eq={k: daily_equity(b.index, r, f, v) for k, v in COSTS.items()},
                        trades=[(t[2], (t[1] - t[0]) * mins, t[3]) for t in tr],
                        breakeven=float(1 - math.exp(-g / F)) if F else None, held=held, open_at_end=bool(still))
            print(datetime.now().strftime("%H:%M:%S"), tf, s, len(b), "봉", flush=True)
    bm = bench(start, end)
    out = []
    for key, cell in res.items():
        sl = cell["sleeves"]
        tr = sl["BTC"]["trades"] + sl["ETH"]["trades"]
        row = {k: cell[k] for k in ("tf", "stop", "filter")}
        for cname in COSTS:
            port = 0.5 * sl["BTC"]["eq"][cname] + 0.5 * sl["ETH"]["eq"][cname]
            port = port[(port.index >= start) & (port.index <= end)]
            row[cname] = periods(port / port.iloc[0])
            if cname == "0.10%":
                row["해마다 0.10%"] = yearly(port / port.iloc[0])
        for s in SYMS:
            e = sl[s]["eq"]["0.10%"]
            e = e[(e.index >= start) & (e.index <= end)]
            st = stats(e / e.iloc[0])
            row[s] = dict(연복리_010=st["연복리"] if st else None, MDD_010=st["MDD"] if st else None, 손익분기편도=sl[s]["breakeven"],
                          거래=len(sl[s]["trades"]), 들고있던비율=sl[s]["held"], 끝에들고있음=sl[s]["open_at_end"])
        g = [t[0] for t in tr]
        row.update(거래=len(tr), 익절비율=float(np.mean([t[2] for t in tr])) if tr else None, 거래당=float(np.mean(g)) if g else None,
                   최악거래=float(min(g)) if g else None, 보유분중앙=float(np.median([t[1] for t in tr])) if tr else None,
                   보유분최장=float(max(t[1] for t in tr)) if tr else None)
        b10, b25 = bm["현물 봇 0.10%"]["전체"], bm["현물 봇 0.25%"]["전체"]
        s10, s25 = row["0.10%"]["전체"], row["0.25%"]["전체"]
        row["판정"] = {"1 샤프·MDD": s10["샤프"] > b10["샤프"] and s10["MDD"] >= b10["MDD"] - 0.05, "2 0.25% 비용": s25["샤프"] > b25["샤프"], "3 거래 30회": len(tr) >= 30}
        row["통과"] = all(row["판정"].values())
        row["수수료 뒤 +"] = {s: (row[s]["연복리_010"] or 0) > 0 for s in SYMS}
        out.append(row)
    (C.OUT / "bb_tp.json").write_text(json.dumps({"made": datetime.now().isoformat(timespec="seconds"), "window": [str(start.date()), str(end.date())],
                                                  "bench": bm, "cells": out}, ensure_ascii=False, indent=1))
    print("기간", start.date(), "~", end.date())
    for k, v in bm.items():
        a = v["전체"]
        print(f"  {k}: 샤프 {a['샤프']:.2f} 연 {a['연복리'] * 100:+.1f}% MDD {a['MDD'] * 100:.0f}%")
    for row in out:
        a, z, q = row["0.10%"]["전체"], row["0"]["전체"], row["0.25%"]["전체"]
        print(f"{row['tf']:>4} {row['stop']:<6} {row['filter']:<5} | 비용전 연 {z['연복리'] * 100:+6.1f}% | 0.10% 샤프 {a['샤프']:5.2f} 연 {a['연복리'] * 100:+6.1f}% MDD {a['MDD'] * 100:4.0f}%"
              f" | 0.25% 샤프 {q['샤프']:5.2f} 연 {q['연복리'] * 100:+6.1f}% | 거래 {row['거래']:5d} 익절 {row['익절비율'] * 100 if row['익절비율'] is not None else 0:3.0f}%"
              f" 거래당 {row['거래당'] * 100 if row['거래당'] is not None else 0:+.3f}% 최악 {row['최악거래'] * 100 if row['최악거래'] is not None else 0:+.0f}%"
              f" | BTC {row['BTC']['연복리_010'] * 100:+.1f}% ETH {row['ETH']['연복리_010'] * 100:+.1f}% | 손익분기 BTC {(row['BTC']['손익분기편도'] or 0) * 100:.3f}% ETH {(row['ETH']['손익분기편도'] or 0) * 100:.3f}%"
              f" | {'통과' if row['통과'] else '-'}")


if __name__ == "__main__":
    main()
