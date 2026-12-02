"""LOOP.md 94회차: 굳은 몫(현물 추세)을 깎은 샤프 · 과최적화 확률로 — 신호 열여섯, 두 표본(2020 ~ 2026 BTC · ETH, BTC 2013 ~ 2019).
사용법: python3 scripts/lab/loop94.py   → data/lab/loop94.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop72 as L72
import loop76 as L76
import loop93 as L93
import loopkit as K

FC, SC = K.COSTS["기본"]
NS = (20, 50, 100, 200)


def signals(c):
    """현물 종가 c → 이름: 비중(0 ~ 1) Series."""
    sma = lambda n: c.rolling(int(n), min_periods=int(n)).mean()
    ens = lambda ns: sum((c > sma(n)).astype(float) for n in ns) / len(ns)
    out = {f"SMA {n}": (c > sma(n)).astype(float) for n in (20, 50, 100, 150, 200)}
    for k in (0.5, 0.75, 1.0, 1.5, 2.0):
        out["앙상블(지금)" if k == 1.0 else f"앙상블 × {k:g}"] = ens([n * k for n in NS])
    out["EMA 앙상블"] = sum((c > c.ewm(span=n, min_periods=n).mean()).astype(float) for n in NS) / 4
    out["수익 부호 앙상블"] = sum((c > c.shift(n)).astype(float) for n in NS) / 4
    out["긴 쪽만(100 · 200)"] = ens((100, 200))
    out["짧은 쪽만(20 · 50)"] = ens((20, 50))
    out["교차 50/200"] = (sma(50) > sma(200)).astype(float)
    out["교차 20/100"] = (sma(20) > sma(100)).astype(float)
    return out


def analyse(label, R, bh, expo, names):
    """R: 날 × 신호 의 봇 하루 수익, bh: 그냥 보유 하루 수익, expo: 신호마다 평균 비중."""
    inow = names.index("앙상블(지금)")
    T = R - bh[:, None] * np.array(expo)[None, :]                 # 때를 맞춘 몫
    sh = lambda M: M.mean(axis=0) / M.std(axis=0) * np.sqrt(365)
    sr, st = sh(R), sh(T)
    bhs = bh.mean() / bh.std() * np.sqrt(365)
    bd = L72.boot_diff(pd.Series(R[:, inow]), pd.Series(bh))
    res = dict(그냥보유샤프=float(bhs), 봇샤프=dict(zip(names, sr.tolist())), 때샤프=dict(zip(names, st.tolist())), 평균비중=dict(zip(names, expo)), 부트스트랩=bd)
    print(f"[{label}] 그냥 보유 샤프 {bhs:.2f} · 지금 신호 봇 {sr[inow]:.2f}(열여섯 가운데 {int((sr > sr[inow]).sum() + 1)}위, {sr.min():.2f} ~ {sr.max():.2f} · 가운데 {np.median(sr):.2f}) · 평균 비중 {expo[inow]:.2f}")
    print(f"    ① 봇 − 그냥 보유 샤프 차이 {bd['차이']:+.2f} [95% {bd['아래']:+.2f}, {bd['위']:+.2f}] · 양수 비율 {bd['양수비율'] * 100:.0f}% · 그냥 보유보다 샤프가 높은 신호 {int((sr > bhs).sum())}/16")
    for nm, M in (("때를 맞춘 몫", T), ("봇 수익 자체", R)):
        s = sh(M)
        pb = L93.cscv(M)
        d = L93.dsr(M[:, inow], M.mean(axis=0) / M.std(axis=0))
        res[nm] = dict(PBO=pb["PBO"], 안쪽샤프=pb["안쪽샤프"], 바깥샤프=pb["바깥샤프"], 바깥에서음수=pb["바깥에서음수"], DSR=d, 순위=int((s > s[inow]).sum() + 1), 양수인신호=int((s > 0).sum()))
        print(f"    {nm}: 지금 신호 샤프 {s[inow]:+.2f}({res[nm]['순위']}위 · 열여섯 {s.min():+.2f} ~ {s.max():+.2f} · + 인 신호 {int((s > 0).sum())}/16) | 깎은 샤프 {d['DSR'] * 100:.0f}%(넘어야 할 값 {d['넘어야할샤프']:+.2f} · 깎지 않으면 {d['PSR0'] * 100:.0f}%) | 과최적화 확률 {pb['PBO'] * 100:.0f}% · 안쪽 1등의 샤프 {pb['안쪽샤프']:+.2f} → 바깥 {pb['바깥샤프']:+.2f} · 바깥에서 − {pb['바깥에서음수'] * 100:.0f}%", flush=True)
    d = res["때를 맞춘 몫"]
    res["읽기"] = "현물 추세의 값은 고른 운이 아니다" if (d["DSR"]["DSR"] > 0.95 and d["PBO"] < 0.2) else ("현물 추세의 때 맞추기도 운으로 설명될 수 있다" if d["DSR"]["DSR"] < 0.5 else "가를 수 없다")
    print(f"    읽기: {res['읽기']}")
    return res


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    # A. 2020 ~ 2026, BTC · ETH
    P = FK.load()
    eqs, expo, names = {}, {}, None
    bh = 0
    for s, pk in P.items():
        d = pk[0]
        sp = pd.read_csv(C.ML / f"spot_{s}.csv", parse_dates=["date"], index_col="date").close.astype(float)
        S = signals(sp)
        names = list(S)
        i0 = int(np.searchsorted(d.index, pd.Timestamp(K.START)))
        for n, e in S.items():
            ev = e.reindex(d.index).ffill().fillna(0.0).to_numpy()
            eqs[n, s] = K.sim(pk, FC, SC, spot_t=ev, short_t=np.zeros(len(d)))[0]
            expo[n, s] = float(ev[i0 - 1:-1].mean())
        c = d.s_close[d.index >= pd.Timestamp(K.START) - pd.Timedelta(days=1)]
        bh = bh + c / c.iloc[0] / 2
    R = np.column_stack([((eqs[n, "BTC"] + eqs[n, "ETH"]) / 2).pct_change().dropna().to_numpy() for n in names])
    bhr = bh.pct_change().dropna().to_numpy()[-len(R):]
    out["A"] = analyse("A 2020 ~ 2026 BTC · ETH", R, bhr, [float(np.mean([expo[n, s] for s in P])) for n in names], names)
    # B. BTC 2013 ~ 2019
    a, b = L76.WIN["BTC"]
    d0 = L76.series("BTC")
    pack = L76.mkpack(d0, 0.0)
    d = pack[0]
    S = signals(d0.close)
    i0 = int(np.searchsorted(d.index, pd.Timestamp(a)))
    cols, ex = [], []
    for n in names:
        ev = S[n].reindex(d.index).fillna(0.0).to_numpy()
        cols.append(K.sim(pack, FC, SC, start=a, spot_t=ev, short_t=np.zeros(len(d)))[0].pct_change().dropna().to_numpy())
        ex.append(float(ev[i0 - 1:-1].mean()))
    R = np.column_stack(cols)
    c = d.close[d.index >= pd.Timestamp(a) - pd.Timedelta(days=1)]
    bhr = c.pct_change().dropna().to_numpy()[-len(R):]
    out["B"] = analyse("B BTC 2013 ~ 2019", R, bhr, ex, names)
    (C.OUT / "loop94.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
