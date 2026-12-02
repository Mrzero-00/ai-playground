"""LOOP.md 95회차: 현물 추세의 때 맞추기가 줄어 왔나 — BTC 2013 ~ 2026(이은 줄) · ETH 2018 ~ 2026, 구간별 · 장세별.
사용법: python3 scripts/lab/loop95.py   → data/lab/loop95.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loop94 as L94

END = "2026-11-22"
PERIODS = {"2013 ~ 16": ("2013-01-01", "2016-12-31"), "2017 ~ 19": ("2017-01-01", "2019-12-31"), "2020 ~ 21": ("2020-01-01", "2021-12-31"), "2022 ~ 23": ("2022-01-01", "2023-12-31"), "2024 ~ 26": ("2024-01-01", END)}
COST = 0.0015


def btc():
    a = pd.read_csv(C.ML / "old" / "bitstamp_BTC.csv", parse_dates=["date"], index_col="date").close.astype(float)
    b = pd.read_csv(C.ML / "spot_BTC.csv", parse_dates=["date"], index_col="date").close.astype(float)
    j = b.index[0]
    a = a[a.index <= j] * (b[j] / a[j])
    c = pd.concat([a[a.index < j], b])
    c = c[c.index <= END]
    return c.reindex(pd.date_range(c.index[0], c.index[-1])).ffill()


def sh(r):
    return float(r.mean() / r.std() * np.sqrt(365)) if r.std() > 0 else 0.0


def mdd(r):
    eq = (1 + r).cumprod()
    return float((eq / eq.cummax() - 1).min())


def study(label, c, periods):
    S = L94.signals(c)
    r = c.pct_change().fillna(0.0)
    bots = {n: (e.shift(1).fillna(0.0) * r - COST * e.diff().abs().shift(1).fillna(0.0), e.shift(1).fillna(0.0)) for n, e in S.items()}
    res = {"구간": {}, "해": {}}
    print(f"== {label}")
    for pn, (a, b) in periods.items():
        rb = r[a:b]
        row = {}
        for n, (br, es) in bots.items():
            x, w = br[a:b], float(es[a:b].mean())
            row[n] = dict(샤프=sh(x), 수익=float((1 + x).prod() - 1), 낙폭=mdd(x), 비중=w, 때샤프=sh(x - w * rb))
        now = row["앙상블(지금)"]
        ts = [v["때샤프"] for v in row.values()]
        res["구간"][pn] = dict(보유=dict(샤프=sh(rb), 수익=float((1 + rb).prod() - 1), 낙폭=mdd(rb)), 지금=now, 때범위=(min(ts), float(np.median(ts)), max(ts)), 양수신호=int(sum(t > 0 for t in ts)))
        v = res["구간"][pn]
        print(f"① {pn} | 그냥 보유 {v['보유']['수익'] * 100:+6.0f}% 샤프 {v['보유']['샤프']:.2f} 낙폭 {v['보유']['낙폭'] * 100:.0f}% | 봇 {now['수익'] * 100:+6.0f}% 샤프 {now['샤프']:.2f} 낙폭 {now['낙폭'] * 100:.0f}% (평균 비중 {now['비중']:.2f}) | 때를 맞춘 몫 샤프 {now['때샤프']:+.2f} · 열여섯 {v['때범위'][0]:+.2f} ~ {v['때범위'][2]:+.2f}(가운데 {v['때범위'][1]:+.2f}, + 인 신호 {v['양수신호']}/16)", flush=True)
    br, es = bots["앙상블(지금)"]
    first = list(periods.values())[0][0]
    wbar = float(es[first:].mean())
    groups = {"오름": [], "옆걸음": [], "내림": []}
    for y, g in r[first:].groupby(r[first:].index.year):
        hold = float((1 + g).prod() - 1)
        bot = float((1 + br[g.index]).prod() - 1)
        k = "오름" if hold > 0.25 else ("내림" if hold < -0.10 else "옆걸음")
        res["해"][str(y)] = dict(보유=hold, 봇=bot, 장세=k, 때=bot - wbar * hold, 낙폭보유=mdd(g), 낙폭봇=mdd(br[g.index]))
        groups[k].append(res["해"][str(y)])
    print("② 해마다(그냥 보유 → 봇, %): " + " · ".join(f"{y} {v['보유'] * 100:+.0f} → {v['봇'] * 100:+.0f}" for y, v in res["해"].items()))
    res["장세"] = {}
    for k, vs in groups.items():
        if vs:
            res["장세"][k] = dict(해=len(vs), 보유평균=float(np.mean([v["보유"] for v in vs])), 봇평균=float(np.mean([v["봇"] for v in vs])), 때평균=float(np.mean([v["때"] for v in vs])), 봇이나은해=int(sum(v["봇"] > v["보유"] for v in vs)),
                              낙폭보유=float(np.mean([v["낙폭보유"] for v in vs])), 낙폭봇=float(np.mean([v["낙폭봇"] for v in vs])))
            x = res["장세"][k]
            print(f"   {k} 해 {x['해']}번 | 그냥 보유 평균 {x['보유평균'] * 100:+.0f}% · 봇 평균 {x['봇평균'] * 100:+.0f}% · 봇이 나은 해 {x['봇이나은해']}/{x['해']} | 때를 맞춘 몫(봇 − 평균 비중 {wbar:.2f} × 보유)의 해 평균 {x['때평균'] * 100:+.0f}%p | 해 안의 낙폭 평균: 보유 {x['낙폭보유'] * 100:.0f}% · 봇 {x['낙폭봇'] * 100:.0f}%")
    return res


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    out["BTC"] = study("BTC 2013 ~ 2026(비트스탬프 → 바이낸스)", btc(), PERIODS)
    e = pd.read_csv(C.ML / "spot_ETH.csv", parse_dates=["date"], index_col="date").close.astype(float)
    e = e[e.index <= END]
    out["ETH"] = study("ETH 2018-03 ~ 2026(바이낸스 현물)", e, {"2018-03 ~ 19": ("2018-03-05", "2019-12-31"), **{k: v for k, v in PERIODS.items() if k[:4] >= "2020"}})
    for sym in ("BTC", "ETH"):
        ps = list(out[sym]["구간"].values())
        ts = [p["지금"]["때샤프"] for p in ps]
        n_early = 2 if sym == "BTC" else 1
        decay = all(t < min(ts[:n_early]) for t in ts[n_early:])
        g = out[sym]["장세"]
        best = max(g, key=lambda k: g[k]["때평균"])
        out[sym]["읽기"] = ("줄어 왔다" if decay else "구간마다 다르다(줄었다고 못 한다)") + " · " + ("값은 내리는 해를 피하는 데서 나온다" if best == "내림" else f"때를 맞춘 몫이 가장 큰 것은 {best} 해")
        print(f"읽기 {sym}: 구간별 때를 맞춘 몫 샤프 {' → '.join(f'{t:+.2f}' for t in ts)} → {out[sym]['읽기']}")
    (C.OUT / "loop95.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
