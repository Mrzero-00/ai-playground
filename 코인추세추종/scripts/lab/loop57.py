"""LOOP.md 57회차: 지금 봇 V0 의 숏 구간 — 길이 · 손익 · 가는 길의 가장 불리했던 값. 측정만.
사용법: python3 scripts/lab/loop57.py   → data/lab/loop57.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K


def episodes(sym, d):
    e = d.ens.fillna(0.0).to_numpy()
    s = np.where(d.g.to_numpy() < 0, 1 - e, 0.0)
    F, H, Lw, fund = d.close.to_numpy(), d.high.to_numpy(), d.low.to_numpy(), d.fund.to_numpy()
    i0 = int(np.searchsorted(d.index, pd.Timestamp(K.START)))
    rows, i, n = [], i0, len(d)
    while i < n:
        if s[i] > 0 and (i == i0 or s[i - 1] == 0):
            j = i
            while j + 1 < n and s[j + 1] > 0:
                j += 1
            end = j + 1 if j + 1 < n else None  # 목표가 0 이 된 날(그날 종가에 나온다)
            last = end if end is not None else n - 1
            pnl = sum(s[k] * (-(F[k + 1] / F[k] - 1) + fund[k + 1]) for k in range(i, last))
            hi = H[i + 1:last + 1].max() if last > i else F[i]
            lo = Lw[i + 1:last + 1].min() if last > i else F[i]
            rows.append(dict(sym=sym, 시작=d.index[i], 끝=d.index[last], 진행중=end is None, 길이=last - i, 값변화=F[last] / F[i] - 1, 손익=pnl, 불리=hi / F[i] - 1, 유리=lo / F[i] - 1,
                             시작비중=s[i], 평균비중=float(s[i:last].mean()) if last > i else s[i], 강한하락시작=bool(d.g.to_numpy()[i] == -2)))
            i = j + 1
        else:
            i += 1
    return rows


def summ(x, name):
    done = x[~x.진행중]
    if len(done) < 3:
        return dict(n=int(len(done)))
    q = lambda c, p: float(np.quantile(done[c], p))
    r = dict(n=int(len(done)), 길이=dict(가운데=q("길이", 0.5), q25=q("길이", 0.25), q75=q("길이", 0.75), 최대=int(done.길이.max())), 이긴비율=float((done.손익 > 0).mean()),
             손익=dict(가운데=q("손익", 0.5), 평균=float(done.손익.mean()), p10=q("손익", 0.1), p90=q("손익", 0.9), 최저=float(done.손익.min()), 합=float(done.손익.sum())),
             값변화=dict(가운데=q("값변화", 0.5), 평균=float(done.값변화.mean())), 불리=dict(가운데=q("불리", 0.5), p90=q("불리", 0.9), 최고=float(done.불리.max())), 유리=dict(가운데=q("유리", 0.5)))
    print(f"{name:26s} | 구간 {r['n']:3d} · 길이 가운데 {r['길이']['가운데']:.0f}일({r['길이']['q25']:.0f} ~ {r['길이']['q75']:.0f}, 최대 {r['길이']['최대']}) · 이긴 구간 {r['이긴비율'] * 100:.0f}%"
          f" | 숏 다리 손익(몫 대비): 가운데 {r['손익']['가운데'] * 100:+.1f}% 평균 {r['손익']['평균'] * 100:+.1f}% 10~90% {r['손익']['p10'] * 100:+.1f} ~ {r['손익']['p90'] * 100:+.1f}% 최저 {r['손익']['최저'] * 100:+.1f}% 합 {r['손익']['합'] * 100:+.0f}%"
          f" | 가는 길에 불리: 가운데 {r['불리']['가운데'] * 100:+.1f}% 90% {r['불리']['p90'] * 100:+.1f}% 최고 {r['불리']['최고'] * 100:+.1f}% · 유리 가운데 {r['유리']['가운데'] * 100:+.1f}%", flush=True)
    return r


def main():
    P = K.load()
    ep = pd.DataFrame([r for s, p in P.items() for r in episodes(s, p[0])])
    out = {"made": datetime.now().isoformat(timespec="seconds"), "묶음": {}}
    split = pd.Timestamp("2024-01-01")
    groups = {"전체": ep, "BTC": ep[ep.sym == "BTC"], "ETH": ep[ep.sym == "ETH"], "찾는 기간": ep[ep.시작 < split], "확인 기간": ep[ep.시작 >= split],
              "비중 0 으로 시작(몫 전부 숏)": ep[ep.시작비중 >= 0.999], "비중이 남은 채 시작": ep[ep.시작비중 < 0.999], "7일 넘게 간 구간": ep[ep.길이 > 7], "7일 안에 끝난 구간": ep[ep.길이 <= 7]}
    for n, x in groups.items():
        out["묶음"][n] = summ(x, n)
    cur = ep[ep.진행중]
    out["진행중"] = []
    for _, r in cur.iterrows():
        out["진행중"].append(dict(sym=r.sym, 시작=str(r.시작.date()), 길이=int(r.길이), 값변화=float(r.값변화), 손익=float(r.손익), 불리=float(r.불리)))
        print(f"진행 중 {r.sym}: {r.시작.date()} 종가에 시작 · {r.길이}일째(자료 끝 {r.끝.date()}) · 값 변화 {r.값변화 * 100:+.1f}% · 숏 다리 손익 {r.손익 * 100:+.1f}% · 가는 길에 불리 {r.불리 * 100:+.1f}%")
    done = ep[~ep.진행중]
    lens = done.길이.to_numpy()
    print("길이별: " + " · ".join(f"{a} ~ {b}일 {int(((lens >= a) & (lens <= b)).sum())}번(이긴 비율 {(done[(done.길이 >= a) & (done.길이 <= b)].손익 > 0).mean() * 100:.0f}%, 손익 합 {done[(done.길이 >= a) & (done.길이 <= b)].손익.sum() * 100:+.0f}%)" for a, b in ((1, 3), (4, 7), (8, 14), (15, 30), (31, 400))))
    out["길이별"] = {f"{a}~{b}": dict(n=int(((lens >= a) & (lens <= b)).sum()), 손익합=float(done[(done.길이 >= a) & (done.길이 <= b)].손익.sum())) for a, b in ((1, 3), (4, 7), (8, 14), (15, 30), (31, 400))}
    (C.OUT / "loop57.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
