"""장 방향 돌파 단타 — 양방향 (RESEARCH.md 같은 이름, 2026-12-01 등록).
상승장인 날 종가 > 볼린저(20, 2) 상단이면 롱(1배 · 2배), 하락장인 날 종가 < 하단이면 1배 숏, 횡보장은 쉰다. 익절 2%, 손절 2% · 5%.
같은 봉에서 익절 · 손절이 둘 다 닿으면 1분봉으로 순서를 가린다(견주려고 '손절로 침' 도 계산). 현물 1분봉을 선물 가격 대신, 펀딩비 없음.
사용법: python3 scripts/lab/regime_scalp.py   → data/lab/regime_scalp.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
from bb_tp import COSTS, SYMS, TFS, TP, yearly
from indicators import sma
from regime3 import hyst, ztrail
from shortterm import bars, bench, daily_equity, load, periods, stats

STOPS = {"손절 2%": 0.02, "손절 5%": 0.05}
LEVS = (1, 2)


def day_dir(sym):
    """판별기 (나): 날짜 D 의 값 = D−1 마감 현물 일봉의 상태 부호(+1 상승장 · 0 횡보 · −1 하락장)."""
    d = pd.read_csv(C.ML / f"spot_{sym}.csv", parse_dates=["date"], index_col="date").close.astype(float)
    return pd.Series(np.sign(hyst(ztrail(d, 30).to_numpy())), index=d.index).shift(1, fill_value=0)


def sim(b, m, el, es, stop, k_long, resolve):
    """봉마다 (몫 수익률, 체결 명목), 거래 (진입 봉, 청산 봉, 몫 기준 비용 전 수익, 익절인가, 방향), 둘 다 닿은 봉 수."""
    o, h, l, c = (b[x].to_numpy() for x in ("open", "high", "low", "close"))
    idx, n = b.index, len(b)
    step = idx[1] - idx[0]
    r, f, trades, amb = np.zeros(n), np.zeros(n), [], 0
    pos, k, entry, ei = 0, 1, 0.0, 0
    for i in range(1, n):
        if pos:
            if pos > 0:
                tp, sp = entry * (1 + TP), entry * (1 - stop)
                hs, ht, gs, gt = l[i] <= sp, h[i] >= tp, o[i] <= sp, o[i] >= tp
            else:
                tp, sp = entry * (1 - TP), entry * (1 + stop)
                hs, ht, gs, gt = h[i] >= sp, l[i] <= tp, o[i] >= sp, o[i] <= tp
            px = None
            if gs:
                px, win = o[i], False
            elif gt:
                px, win = o[i], True
            elif hs and ht:
                amb += 1
                px, win = sp, False
                if resolve:
                    mm = m.loc[idx[i]: idx[i] + step - pd.Timedelta(minutes=1)]
                    lo, hi = mm.low.to_numpy(), mm.high.to_numpy()
                    a, t = ((lo <= sp), (hi >= tp)) if pos > 0 else ((hi >= sp), (lo <= tp))
                    if t.any() and (not a.any() or np.argmax(t) < np.argmax(a)):  # 같은 1분봉이면 손절
                        px, win = tp, True
            elif hs:
                px, win = sp, False
            elif ht:
                px, win = tp, True
            prev = 1 + pos * k * (c[i - 1] / entry - 1)
            if px is None:
                r[i] = (1 + pos * k * (c[i] / entry - 1)) / prev - 1
                continue
            r[i] = (1 + pos * k * (px / entry - 1)) / prev - 1
            f[i] += k
            trades.append((ei, i, pos * k * (px / entry - 1), win, pos))
            pos = 0
            continue  # 갚은 봉에서는 다시 잡지 않는다
        if el[i]:
            pos, k, entry, ei = 1, k_long, c[i], i
            f[i] += k
        elif es[i]:
            pos, k, entry, ei = -1, 1, c[i], i
            f[i] += 1
    return r, f, trades, amb


def main():
    data = {s: load(s) for s in SYMS}
    start = max(d.index[0] for d in data.values()).normalize()
    end = min(d.index[-1] for d in data.values()).normalize() - pd.Timedelta(days=1)
    dirs = {s: day_dir(s) for s in SYMS}
    cells, parts = {}, {}
    for tf, rule in TFS.items():
        for s in SYMS:
            b = bars(data[s], rule)
            b = b[b.index < end + pd.Timedelta(days=1)]
            mins = (b.index[1] - b.index[0]).total_seconds() / 60
            c = b.close
            mid, sd = sma(c, 20), c.rolling(20).std()
            g = dirs[s].reindex(b.index.normalize()).fillna(0).to_numpy()
            el, es = ((c > mid + 2 * sd).to_numpy() & (g > 0)), ((c < mid - 2 * sd).to_numpy() & (g < 0))
            no = np.zeros(len(b), bool)
            for sname, stop in STOPS.items():
                for k in LEVS:
                    for mode, resolve in (("가름", True), ("손절로 침", False)):
                        r, f, tr, amb = sim(b, data[s], el, es, stop, k, resolve)
                        cell = cells.setdefault((tf, sname, k), dict(tf=tf, stop=sname, lev=k, sleeves={}))
                        cell["sleeves"].setdefault(s, {})[mode] = dict(eq={cn: daily_equity(b.index, r, f, cv) for cn, cv in COSTS.items()},
                                                                      trades=[(t[2], (t[1] - t[0]) * mins, t[3], t[4]) for t in tr], amb=amb, held=sum(t[1] - t[0] for t in tr) / len(b))
                for side, (a, z) in (("롱만", (el, no)), ("숏만", (no, es))):
                    r, f, tr, _ = sim(b, data[s], a, z, stop, 1, True)
                    parts.setdefault((tf, sname, side), {})[s] = dict(eq={cn: daily_equity(b.index, r, f, cv) for cn, cv in COSTS.items()}, trades=[(t[2], t[3]) for t in tr])
            print(datetime.now().strftime("%H:%M:%S"), tf, s, len(b), "봉", flush=True)

    def port(sl, cn):
        p = 0.5 * sl["BTC"]["eq"][cn] + 0.5 * sl["ETH"]["eq"][cn]
        p = p[(p.index >= start) & (p.index <= end)]
        return p / p.iloc[0]

    def coin(e):
        e = e[(e.index >= start) & (e.index <= end)]
        return e / e.iloc[0]

    bm = bench(start, end)
    b10, b25 = bm["현물 봇 0.10%"]["전체"], bm["현물 봇 0.25%"]["전체"]
    out = []
    for (tf, sname, k), cell in cells.items():
        row = dict(tf=tf, stop=sname, lev=k)
        for mode in ("가름", "손절로 침"):
            sl = {s: cell["sleeves"][s][mode] for s in SYMS}
            tr = sl["BTC"]["trades"] + sl["ETH"]["trades"]
            m = {cn: periods(port(sl, cn)) for cn in COSTS}
            m["해마다 0.10%"] = yearly(port(sl, "0.10%"))
            for s in SYMS:
                e = coin(sl[s]["eq"]["0.10%"])
                m[s] = dict(연복리_010=stats(e)["연복리"], 해마다_010=yearly(e), 거래=len(sl[s]["trades"]), 들고있던비율=sl[s]["held"])
            lg, sh = [t for t in tr if t[3] > 0], [t for t in tr if t[3] < 0]
            m.update(거래=len(tr), 롱거래=len(lg), 숏거래=len(sh), 익절비율=float(np.mean([t[2] for t in tr])) if tr else None,
                     롱익절비율=float(np.mean([t[2] for t in lg])) if lg else None, 숏익절비율=float(np.mean([t[2] for t in sh])) if sh else None,
                     롱거래당=float(np.mean([t[0] for t in lg])) / k if lg else None, 숏거래당=float(np.mean([t[0] for t in sh])) if sh else None,
                     보유분중앙=float(np.median([t[1] for t in tr])) if tr else None, 애매한봉=sl["BTC"]["amb"] + sl["ETH"]["amb"])
            row[mode] = m
        a = row["가름"]
        row["판정"] = {"1 샤프·MDD": a["0.10%"]["전체"]["샤프"] > b10["샤프"] and a["0.10%"]["전체"]["MDD"] >= b10["MDD"] - 0.05,
                     "2 0.25% 비용": a["0.25%"]["전체"]["샤프"] > b25["샤프"], "3 거래 30회": a["거래"] >= 30}
        row["통과"] = all(row["판정"].values())
        row["수수료 뒤 +"] = {s: a[s]["연복리_010"] > 0 for s in SYMS}
        out.append(row)
    side = []
    for (tf, sname, sd), sl in parts.items():
        tr = sl["BTC"]["trades"] + sl["ETH"]["trades"]
        side.append(dict(tf=tf, stop=sname, side=sd, 거래=len(tr), 익절비율=float(np.mean([t[1] for t in tr])) if tr else None, 거래당=float(np.mean([t[0] for t in tr])) if tr else None,
                         **{cn: periods(port(sl, cn)) for cn in COSTS}, 해마다=yearly(port(sl, "0.10%")), BTC=stats(coin(sl["BTC"]["eq"]["0.10%"]))["연복리"], ETH=stats(coin(sl["ETH"]["eq"]["0.10%"]))["연복리"]))
    (C.OUT / "regime_scalp.json").write_text(json.dumps({"made": datetime.now().isoformat(timespec="seconds"), "window": [str(start.date()), str(end.date())], "bench": bm, "cells": out, "sides": side},
                                                        ensure_ascii=False, indent=1))
    print("기간", start.date(), "~", end.date())
    for kk, v in bm.items():
        print(f"  {kk}: " + " / ".join(f"{p} 샤프 {x['샤프']:.2f} 연 {x['연복리'] * 100:+.1f}% MDD {x['MDD'] * 100:.0f}%" for p, x in v.items()))
    print("== 양방향 (1분봉으로 가른 값, 괄호는 '손절로 침')")
    for row in out:
        m, w = row["가름"], row["손절로 침"]
        a, z, q = m["0.10%"]["전체"], m["0"]["전체"], m["0.25%"]["전체"]
        p1, p2 = m["0.10%"]["2022-01~2025-06"], m["0.10%"]["2025-07~"]
        print(f"{row['tf']:>4} {row['stop']} 롱 {row['lev']}배 | 비용전 연 {z['연복리'] * 100:+6.1f}% | 0.10% 샤프 {a['샤프']:5.2f} ({w['0.10%']['전체']['샤프']:.2f}) 연 {a['연복리'] * 100:+6.1f}% ({w['0.10%']['전체']['연복리'] * 100:+.1f}) MDD {a['MDD'] * 100:4.0f}%"
              f" (앞 {p1['샤프']:.2f} 뒤 {p2['샤프']:.2f}) | 0.25% 샤프 {q['샤프']:5.2f} 연 {q['연복리'] * 100:+6.1f}% | 거래 롱 {m['롱거래']} 숏 {m['숏거래']} 익절 롱 {(m['롱익절비율'] or 0) * 100:.0f}% 숏 {(m['숏익절비율'] or 0) * 100:.0f}%"
              f" 거래당(1배) 롱 {(m['롱거래당'] or 0) * 100:+.2f}% 숏 {(m['숏거래당'] or 0) * 100:+.2f}% 애매 {m['애매한봉']} | BTC {m['BTC']['연복리_010'] * 100:+.1f}% ETH {m['ETH']['연복리_010'] * 100:+.1f}% | {'통과' if row['통과'] else '-'}")
        print("       해마다 묶음 " + " ".join(f"{y} {v * 100:+.0f}%" for y, v in m["해마다 0.10%"].items())
              + " | BTC " + " ".join(f"{v * 100:+.0f}" for v in m["BTC"]["해마다_010"].values()) + " | ETH " + " ".join(f"{v * 100:+.0f}" for v in m["ETH"]["해마다_010"].values()))
    print("== 롱만 · 숏만 (1배, 가른 값, 0.10%)")
    for sdr in side:
        a = sdr["0.10%"]["전체"]
        print(f"{sdr['tf']:>4} {sdr['stop']} {sdr['side']} | 비용전 연 {sdr['0']['전체']['연복리'] * 100:+6.1f}% | 0.10% 샤프 {a['샤프']:5.2f} 연 {a['연복리'] * 100:+6.1f}% MDD {a['MDD'] * 100:4.0f}% | 거래 {sdr['거래']} 익절 {(sdr['익절비율'] or 0) * 100:.0f}% 거래당 {(sdr['거래당'] or 0) * 100:+.2f}%"
              f" | BTC {sdr['BTC'] * 100:+.1f}% ETH {sdr['ETH'] * 100:+.1f}% | 해마다 " + " ".join(f"{v * 100:+.0f}" for v in sdr["해마다"].values()))


if __name__ == "__main__":
    main()
