"""LOOP.md 55회차: 지금 같은 상태(둘 다 현물 비중 0 · 하락장)에서 새로 넣었을 때의 뒤 성과 분포 + 한 번에 넣기 대 4번 나눠 넣기.
지금 봇 V0, 측정만. 사용법: python3 scripts/lab/loop55.py   → data/lab/loop55.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K

HS = (30, 90, 180, 365)


def summ(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) < 5:
        return dict(n=int(len(x)))
    return dict(n=int(len(x)), 가운데=float(np.median(x)), 평균=float(x.mean()), p10=float(np.quantile(x, 0.1)), p90=float(np.quantile(x, 0.9)), 손실=float((x < 0).mean()), 최저=float(x.min()))


def main():
    P = K.load()
    fc, sc = K.COSTS["기본"]
    eqs = {s: K.sim(p, fc, sc)[0] for s, p in P.items()}
    idx = eqs["BTC"].index
    E = np.vstack([eqs[s].reindex(idx).to_numpy() for s in P])
    st = {s: (P[s][0].ens.fillna(0.0).reindex(idx).to_numpy(), P[s][0].g.reindex(idx).to_numpy() < 0) for s in P}
    bear_all = st["BTC"][1] & st["ETH"][1]
    now_like = bear_all & (st["BTC"][0] == 0) & (st["ETH"][0] == 0)
    none = ~st["BTC"][1] & ~st["ETH"][1]
    groups = {"모든 날": np.ones(len(idx), bool), "둘 다 하락장": bear_all, "지금과 같은 날(둘 다 비중 0 · 하락장)": now_like, "둘 다 하락장 아님": none}
    out = {"made": datetime.now().isoformat(timespec="seconds"), "날수": {k: int(v.sum()) for k, v in groups.items()}, "한번에": {}, "나눠": {}, "차이": {}}
    print("날 수:", out["날수"], "· 해마다 '지금과 같은 날':", {int(y): int(now_like[idx.year == y].sum()) for y in sorted(set(idx.year))})
    n = len(idx)
    for H in HS:
        lump = np.full(n, np.nan)
        stag = np.full(n, np.nan)
        for t in range(n - H):
            lump[t] = (E[:, t + H] / E[:, t]).mean() - 1
            if H > 21:
                stag[t] = np.mean([(E[:, t + H] / E[:, t + 7 * j]).mean() - 1 for j in range(4)])
        for g, m in groups.items():
            a, b = summ(lump[m]), summ(stag[m])
            out["한번에"][f"{H}|{g}"], out["나눠"][f"{H}|{g}"] = a, b
            d = lump[m] - stag[m]
            d = d[np.isfinite(d)]
            out["차이"][f"{H}|{g}"] = dict(평균=float(d.mean()) if len(d) else 0.0, 한번에가높음=float((d > 0).mean()) if len(d) else 0.0)
            if a["n"] >= 5:
                line = f"{H:3d}일 · {g:22s} | 한 번에: n {a['n']:4d} 가운데 {a['가운데'] * 100:+5.1f}% 평균 {a['평균'] * 100:+5.1f}% 10~90% {a['p10'] * 100:+5.1f} ~ {a['p90'] * 100:+5.1f}% 손실 {a['손실'] * 100:3.0f}% 최저 {a['최저'] * 100:+5.1f}%"
                if b.get("n", 0) >= 5:
                    line += f" | 4번 나눠: 가운데 {b['가운데'] * 100:+5.1f}% 10~90% {b['p10'] * 100:+5.1f} ~ {b['p90'] * 100:+5.1f}% 손실 {b['손실'] * 100:3.0f}% 최저 {b['최저'] * 100:+5.1f}% | 한 번에 − 나눠 평균 {out['차이'][f'{H}|{g}']['평균'] * 100:+.1f}%p · 한 번에가 높은 비율 {out['차이'][f'{H}|{g}']['한번에가높음'] * 100:.0f}%"
                print(line, flush=True)
    (C.OUT / "loop55.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
