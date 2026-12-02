"""LOOP.md 109회차: 봇이 빠지는 날의 값 — 판단을 건너뛴 날에는 전날 포지션을 그대로 둔다(운영 민감도).
사용법: python3 scripts/lab/loop109.py   → data/lab/loop109.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K

FC, SC = K.COSTS["기본"]
SEEDS = 300


def held(target, miss):
    """빠진 날에는 전날 실행한 값을 그대로."""
    out = np.asarray(target, float).copy()
    for i in range(1, len(out)):
        if miss[i]:
            out[i] = out[i - 1]
    return out


def main():
    P = FK.load()
    idx = P["BTC"][0].index.union(P["ETH"][0].index)
    days = idx[idx >= pd.Timestamp(K.START) - pd.Timedelta(days=1)]
    T = {}
    for s, pk in P.items():
        d = pk[0]
        e = d.ens.fillna(0.0).to_numpy()
        T[s] = dict(e=e, sh=(1 - e) * (d.g.to_numpy() < 0))

    def run(miss_days, short):
        eqs = []
        for s, pk in P.items():
            d = pk[0]
            m = d.index.isin(miss_days)
            sp = held(T[s]["e"], m)
            sh = held(T[s]["sh"], m) if short else np.zeros(len(d))
            eqs.append(K.sim(pk, FC, SC, spot_t=sp, short_t=sh)[0])
        eq = sum(eqs) / 2
        st = K.stats(eq)
        return st["배"], st["샤프"], st["MDD"]

    def shifted(k, short):
        eqs = []
        for s, pk in P.items():
            d = pk[0]
            sp = np.concatenate([np.zeros(k), T[s]["e"][:-k]])
            sh = np.concatenate([np.zeros(k), T[s]["sh"][:-k]]) if short else np.zeros(len(d))
            eqs.append(K.sim(pk, FC, SC, spot_t=sp, short_t=sh)[0])
        st = K.stats(sum(eqs) / 2)
        return st["배"], st["샤프"], st["MDD"]

    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    reads = {}
    for bn, short in (("숏 없음", False), ("지금 봇", True)):
        base = run(pd.DatetimeIndex([]), short)
        print(f"[{bn}] 바탕 {base[0]:.1f}배 · 샤프 {base[1]:.2f} · 낙폭 {base[2] * 100:.0f}%")
        res = {"바탕": dict(배=base[0], 샤프=base[1], MDD=base[2])}

        def mc(name, gen):
            R = np.array([run(gen(np.random.default_rng(1000 + k)), short) for k in range(SEEDS)])
            rel = R[:, 0] / base[0]
            row = dict(평가액가운데=float(np.median(rel)), 평가액아래5=float(np.percentile(rel, 5)), 평가액위5=float(np.percentile(rel, 95)), 샤프가운데=float(np.median(R[:, 1])), 샤프아래5=float(np.percentile(R[:, 1], 5)),
                       낙폭가운데=float(np.median(R[:, 2])), 낙폭나쁜5=float(np.percentile(R[:, 2], 5)), 바탕이상=float((rel >= 1).mean()))
            res[name] = row
            print(f"[{bn}] {name:22s} | 평가액(바탕 대비) 가운데 {row['평가액가운데'] * 100:.0f}% · 아래 5% {row['평가액아래5'] * 100:.0f}% · 위 5% {row['평가액위5'] * 100:.0f}% · 바탕 이상인 비율 {row['바탕이상'] * 100:.0f}% | 샤프 가운데 {row['샤프가운데']:.2f} · 아래 5% {row['샤프아래5']:.2f} | 낙폭 가운데 {row['낙폭가운데'] * 100:.0f}% · 나쁜 쪽 5% {row['낙폭나쁜5'] * 100:.0f}%", flush=True)
            return row

        for p_ in (0.05, 0.10, 0.20, 0.50):
            mc(f"날마다 {p_ * 100:.0f}% 빠짐", lambda g, p_=p_: days[g.random(len(days)) < p_])
        years = sorted(set(days.year))

        def outage(g, n):
            miss = []
            for y in years:
                dy = days[days.year == y]
                if len(dy) > n:
                    a = g.integers(0, len(dy) - n)
                    miss += list(dy[a:a + n])
            return pd.DatetimeIndex(miss)
        mc("한 해에 한 번 7일 내리", lambda g: outage(g, 7))
        mc("한 해에 한 번 30일 내리", lambda g: outage(g, 30))
        for k in (1, 2):
            s_ = shifted(k, short)
            res[f"모두 {k}일 늦음"] = dict(배=s_[0], 샤프=s_[1], MDD=s_[2], 대비=s_[0] / base[0])
            print(f"[{bn}] 모든 판단이 {k}일 늦음 | {s_[0]:.1f}배(바탕의 {s_[0] / base[0] * 100:.0f}%) · 샤프 {s_[1]:.2f} · 낙폭 {s_[2] * 100:.0f}%")
        out["rows"][bn] = res
        a, b = res["날마다 10% 빠짐"], res["한 해에 한 번 7일 내리"]
        reads[bn] = dict(하루=("가끔 하루 빠지는 것은 괜찮다" if a["평가액가운데"] >= 0.95 and a["평가액아래5"] >= 0.85 else "가동률이 수익을 가른다"), 이레=("한 해 한 번 이레 빠지는 것은 괜찮다" if b["평가액가운데"] >= 0.95 and b["평가액아래5"] >= 0.85 else "이레 내리 빠지면 수익이 갈린다"))
    print(f"읽기: {reads}")
    out["읽기"] = reads
    (C.OUT / "loop109.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
