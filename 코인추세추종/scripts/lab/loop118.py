"""LOOP.md 118회차: BTC 추세 거르개(ETH 비중 = min(ETH 앙상블, BTC 앙상블))를 쓰지 않은 구간 — ETH 2016 ~ 2019 — 에.
사용법: python3 scripts/lab/loop118.py   → data/lab/loop118.json   (자료: data/ml/cmprice_*.csv)
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
from loop72 import boot_diff

COST, NS = 0.0015, (20, 50, 100, 200)
SPANS = {"(가) 2016-03 ~ 2019-12": ("2016-03-01", "2019-12-31"), "(가) 앞 절반 2016-03 ~ 2017-12": ("2016-03-01", "2017-12-31"), "(가) 뒤 절반 2018 ~ 2019": ("2018-01-01", "2019-12-31"),
         "(나) 2020-01 ~ 2026-11-22": ("2020-01-01", "2026-11-22"), "(다) 전체 2016-03 ~ 2026-11-22": ("2016-03-01", "2026-11-22")}


def px(sym):
    return pd.read_csv(C.ML / f"cmprice_{sym}.csv", parse_dates=["date"], index_col="date").close.astype(float)


def ens(c):
    return sum((c > c.rolling(n, min_periods=n).mean()).astype(float) for n in NS) / len(NS)


def bot(c, w):
    return (w.shift(1).fillna(0.0) * c.pct_change().fillna(0.0) - COST * w.diff().abs().fillna(0.0))


def st(r):
    eq = (1 + r).cumprod()
    return dict(배=float(eq.iloc[-1]), 샤프=float(r.mean() / r.std() * np.sqrt(365)) if r.std() > 0 else 0.0, 낙폭=float((eq / eq.cummax() - 1).min()))


def main():
    eth, btc = px("ETH"), px("BTC")
    btc = btc.reindex(eth.index).ffill()
    eN, eB = ens(eth), ens(btc)
    wN, wM = eN, np.minimum(eN, eB)
    rN, rM, rH = bot(eth, wN), bot(eth, wM), eth.pct_change().fillna(0.0)
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    for name, (a, b) in SPANS.items():
        m = (eth.index >= a) & (eth.index <= b)
        n, m1, h = st(rN[m]), st(rM[m]), st(rH[m])
        bd = boot_diff(rM[m], rN[m])
        press = (eN > eB).shift(1).fillna(False)[m]
        held = (wN.shift(1).fillna(0.0) > 0)[m]
        nxt = rH[m]
        p_day, o_day = nxt[press & held], nxt[~press & held]
        out["rows"][name] = dict(N=n, M1=m1, 보유=h, 차이=bd, 눌린날=int(press.sum()), 눌린날수익=float(p_day.mean() * 365) if len(p_day) else None, 그밖수익=float(o_day.mean() * 365) if len(o_day) else None,
                                 평균비중=[float(wN[m].mean()), float(wM[m].mean())])
        print(f"{name:30s} | 보유 {h['배']:7.1f}배 · {h['샤프']:.2f} · {h['낙폭'] * 100:.0f}% | N {n['배']:7.1f}배 · {n['샤프']:.3f} · {n['낙폭'] * 100:.0f}% | M1 {m1['배']:7.1f}배 · {m1['샤프']:.3f} · {m1['낙폭'] * 100:.0f}% | 샤프 차이 {bd['차이']:+.3f} [{bd['아래']:+.3f}, {bd['위']:+.3f}] (+ {bd['양수비율'] * 100:.0f}%) | 눌린 날 {int(press.sum())}일 — 다음 날 수익(연) 눌린 날 {p_day.mean() * 365 * 100:+.0f}% · 그 밖에 든 날 {o_day.mean() * 365 * 100:+.0f}% | 평균 비중 {wN[m].mean():.2f} → {wM[m].mean():.2f}", flush=True)
    R = out["rows"]
    g, a, b = R["(가) 2016-03 ~ 2019-12"], R["(가) 앞 절반 2016-03 ~ 2017-12"], R["(가) 뒤 절반 2018 ~ 2019"]
    if g["M1"]["샤프"] > g["N"]["샤프"] and g["M1"]["낙폭"] > g["N"]["낙폭"] and a["M1"]["샤프"] > a["N"]["샤프"] and b["M1"]["샤프"] > b["N"]["샤프"]:
        read = "쓰지 않은 구간에서도 같은 쪽"
    elif g["M1"]["샤프"] < g["N"]["샤프"]:
        read = "쓰지 않은 구간에서는 거꾸로 — 지켜볼 것의 무게를 낮춘다"
    else:
        read = "갈린다"
    if R["(다) 전체 2016-03 ~ 2026-11-22"]["차이"]["아래"] > 0:
        read += " · 전체로는 우연과 갈린다"
    for y, grp in rN["2016-03-01":"2019-12-31"].groupby(rN["2016-03-01":"2019-12-31"].index.year):
        mm = rM[grp.index]
        print(f"   {y}: N {((1 + grp).prod() - 1) * 100:+.0f}% · M1 {((1 + mm).prod() - 1) * 100:+.0f}% · 보유 {((1 + rH[grp.index]).prod() - 1) * 100:+.0f}%")
        out.setdefault("해", {})[str(y)] = dict(N=float((1 + grp).prod() - 1), M1=float((1 + mm).prod() - 1), 보유=float((1 + rH[grp.index]).prod() - 1))
    print("읽기: " + read)
    out["읽기"] = read
    (C.OUT / "loop118.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
