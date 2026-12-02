"""LOOP.md 119회차: BTC 추세 거르개의 이웃 꼴 열넷을 긴 표본(ETH 2016 ~ 2026, Coin Metrics 값)에 — 깎은 샤프 · 과최적화 확률.
사용법: python3 scripts/lab/loop119.py   → data/lab/loop119.json
"""
import json
from datetime import datetime

import numpy as np

import common as C
import loop93 as L93
import loop118 as L8
from loop104 import NS, ens, mdd, sh

SPANS = {"(가) 2016-03 ~ 2019-12": ("2016-03-01", "2019-12-31"), "(나) 2020-01 ~ 2026-11-22": ("2020-01-01", "2026-11-22"), "(다) 전체 2016-03 ~ 2026-11-22": ("2016-03-01", "2026-11-22")}
M1 = "min · BTC 기간 ×1"


def main():
    eth = L8.px("ETH")
    btc = L8.px("BTC").reindex(eth.index).ffill()
    eN = ens(eth)
    var = {}
    for k in (0.5, 0.75, 1.0, 1.5, 2.0):
        f = ens(btc, k)
        var[f"min · BTC 기간 ×{k:g}"] = np.minimum(eN, f)
        var[f"곱 · BTC 기간 ×{k:g}"] = eN * f
    for n in NS:
        var[f"min · BTC SMA {n}"] = np.minimum(eN, (btc > btc.rolling(n, min_periods=n).mean()).astype(float))
    rN = L8.bot(eth, eN)
    R = {name: L8.bot(eth, w) for name, w in var.items()}
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    for sn, (a, b) in SPANS.items():
        m = (eth.index >= a) & (eth.index <= b)
        base, cols, names, above, rows = sh(rN[m]), [], [], 0, {}
        for name, r in R.items():
            s = sh(r[m])
            above += s > base
            rows[name] = dict(샤프=s, 덤=s - base, 낙폭=mdd(r[m]), 배=float((1 + r[m]).prod()))
            cols.append((r[m] - rN[m]).to_numpy())
            names.append(name)
        X = np.column_stack(cols)
        d = L93.dsr(X[:, names.index(M1)], X.mean(axis=0) / X.std(axis=0))
        pb = L93.cscv(X)
        best = max(rows, key=lambda k: rows[k]["샤프"])
        worst = min(rows, key=lambda k: rows[k]["샤프"])
        out["rows"][sn] = dict(N=dict(샤프=base, 낙폭=mdd(rN[m]), 배=float((1 + rN[m]).prod())), 꼴=rows, 높은꼴=int(above), DSR=d, PBO=pb["PBO"], 안쪽=pb["안쪽샤프"], 바깥=pb["바깥샤프"], 바깥음수=pb["바깥에서음수"])
        print(f"[{sn}] N 샤프 {base:.3f} · 낙폭 {mdd(rN[m]) * 100:.0f}% | N 보다 높은 꼴 {above}/14(샤프 {rows[worst]['샤프']:.3f}({worst}) ~ {rows[best]['샤프']:.3f}({best})) · 낙폭 {min(v['낙폭'] for v in rows.values()) * 100:.0f} ~ {max(v['낙폭'] for v in rows.values()) * 100:.0f}%")
        print(f"   M1 샤프 {rows[M1]['샤프']:.3f} · 덤의 샤프 {d['샤프']:+.2f} · 깎은 샤프 {d['DSR'] * 100:.0f}%(넘어야 할 값 {d['넘어야할샤프']:+.2f}) · 깎지 않으면 {d['PSR0'] * 100:.1f}% | 과최적화 확률 {pb['PBO'] * 100:.0f}% · 안쪽 1등 {pb['안쪽샤프']:+.2f} → 바깥 {pb['바깥샤프']:+.2f} · 바깥에서 음수 {pb['바깥에서음수'] * 100:.0f}%", flush=True)
        print("   " + " · ".join(f"{k} {v['샤프']:.2f}" for k, v in rows.items()))
    A, G = out["rows"]["(다) 전체 2016-03 ~ 2026-11-22"], out["rows"]["(가) 2016-03 ~ 2019-12"]
    if A["높은꼴"] >= 12 and A["DSR"]["DSR"] > 0.95:
        read = "꼴 고르기 편향을 넘는다"
    elif A["높은꼴"] >= 12:
        read = "방향은 넓지만 고르기를 깎으면 아직 못 박지 못한다"
    else:
        read = "이웃 꼴에서 넓지 않다"
    read += f" · 쓰지 않은 구간의 깎지 않은 값 {G['DSR']['PSR0'] * 100:.1f}%({'95% 넘음' if G['DSR']['PSR0'] > 0.95 else '95% 아래'})"
    print("읽기: " + read)
    out["읽기"] = read
    (C.OUT / "loop119.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
