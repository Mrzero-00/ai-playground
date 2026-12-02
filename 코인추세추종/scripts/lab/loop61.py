"""LOOP.md 61회차: 입금을 봇이 다루는 방식 — 바로 목표 비중으로 / 그 코인의 신호가 다음에 바뀔 때까지 현금으로 기다림. 지금 봇 V0, 측정만.
사용법: python3 scripts/lab/loop61.py   → data/lab/loop61.json
"""
import json
from datetime import datetime

import numpy as np

import common as C
import loopkit as K

HS = (30, 90, 180, 365)


def summ(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return dict(n=int(len(x)), 가운데=float(np.median(x)), 평균=float(x.mean()), p10=float(np.quantile(x, 0.1)), p90=float(np.quantile(x, 0.9)), 손실=float((x < 0).mean()), 최저=float(x.min()))


def main():
    P = K.load()
    fc, sc = K.COSTS["기본"]
    eqs = {s: K.sim(p, fc, sc)[0] for s, p in P.items()}
    idx = eqs["BTC"].index
    n = len(idx)
    E, NXT, ST = {}, {}, {}
    for s, p in P.items():
        d = p[0]
        E[s] = eqs[s].reindex(idx).to_numpy()
        e = d.ens.fillna(0.0).reindex(idx).to_numpy()
        bear = d.g.reindex(idx).to_numpy() < 0
        ST[s] = (e, bear)
        chg = np.zeros(n, bool)
        chg[1:] = (e[1:] != e[:-1]) | (bear[1:] != bear[:-1])
        nxt = np.full(n, n, int)  # 그날 뒤 신호가 처음 바뀌는 날
        last = n
        for t in range(n - 1, -1, -1):
            nxt[t] = last
            if chg[t]:
                last = t
        NXT[s] = nxt
    now_like = (ST["BTC"][0] == 0) & ST["BTC"][1] & (ST["ETH"][0] == 0) & ST["ETH"][1]
    none = ~ST["BTC"][1] & ~ST["ETH"][1]
    groups = {"모든 날": np.ones(n, bool), "지금과 같은 날(둘 다 비중 0 · 하락장)": now_like, "둘 다 하락장 아님": none}
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    wait_days = np.array([np.mean([NXT[s][t] - t for s in P]) for t in range(n)])
    print("기다린 날 수(두 코인 평균)의 가운데: " + " · ".join(f"{g} {np.median(wait_days[m]):.0f}일" for g, m in groups.items()))
    for H in HS:
        now_r, wait_r = np.full(n, np.nan), np.full(n, np.nan)
        for t in range(n - H):
            a, b = [], []
            for s in P:
                a.append(E[s][t + H] / E[s][t] - 1)
                tau = NXT[s][t]
                b.append(E[s][t + H] / E[s][tau] - 1 if tau <= t + H else 0.0)
            now_r[t], wait_r[t] = np.mean(a), np.mean(b)
        for g, m in groups.items():
            a, b = summ(now_r[m]), summ(wait_r[m])
            d = (wait_r - now_r)[m]
            d = d[np.isfinite(d)]
            out["rows"][f"{H}|{g}"] = dict(바로=a, 기다림=b, 차이평균=float(d.mean()), 기다림이높음=float((d > 0).mean()))
            print(f"{H:3d}일 · {g:22s} | 바로: 가운데 {a['가운데'] * 100:+5.1f}% 평균 {a['평균'] * 100:+5.1f}% 10~90% {a['p10'] * 100:+5.1f} ~ {a['p90'] * 100:+5.1f}% 손실 {a['손실'] * 100:3.0f}% 최저 {a['최저'] * 100:+5.1f}%"
                  f" | 기다림: 가운데 {b['가운데'] * 100:+5.1f}% 평균 {b['평균'] * 100:+5.1f}% 10~90% {b['p10'] * 100:+5.1f} ~ {b['p90'] * 100:+5.1f}% 손실 {b['손실'] * 100:3.0f}% 최저 {b['최저'] * 100:+5.1f}%"
                  f" | 기다림 − 바로 평균 {d.mean() * 100:+.1f}%p · 기다림이 높은 비율 {(d > 0).mean() * 100:.0f}%", flush=True)
    (C.OUT / "loop61.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
