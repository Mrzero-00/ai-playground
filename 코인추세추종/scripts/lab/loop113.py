"""LOOP.md 113회차: 손실 한도(고점 대비 −X 면 모두 정리하고 멈춤)가 헛되이 걸릴 확률 — 지나간 길 · 다시 뽑기 · 식.
사용법: python3 scripts/lab/loop113.py   → data/lab/loop113.json
"""
import json
from datetime import datetime
from statistics import NormalDist

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop76 as L76
import loop77 as L77
import loopkit as K
from loop15 import GRID, NOW
from regime3 import hyst, ztrail

FC, SC = K.COSTS["기본"]
LIMITS = (0.40, 0.50, 0.60)


def first_hit(eq, X):
    dd = eq / eq.cummax() - 1
    hit = dd[dd <= -X]
    if hit.empty:
        return None
    d = hit.index[0]
    after = eq[d:]
    nxt = float(after.iloc[min(365, len(after) - 1)] / after.iloc[0] - 1) if len(after) > 30 else None
    return dict(날=str(d.date()), 뒤1년=nxt, 뒤끝까지=float(after.iloc[-1] / after.iloc[0] - 1), 남은날=len(after) - 1)


def fmt(h):
    if h is None:
        return "안 걸림"
    nxt = "자료 짧음" if h["뒤1년"] is None else "{:+.0f}%".format(h["뒤1년"] * 100)
    return h["날"] + " (그 뒤 1년 " + nxt + ")"


def boot_hit(r, years, n=2000, block=20, seed=113):
    rng = np.random.default_rng(seed)
    x = np.asarray(r, float)
    T = int(365 * max(years))
    nb = int(np.ceil(T / block))
    hits = {(y, X): 0 for y in years for X in LIMITS}
    for _ in range(n):
        st = rng.integers(0, len(x) - block + 1, nb)
        path = x[(st[:, None] + np.arange(block)[None, :]).ravel()[:T]]
        eq = np.cumprod(1 + path)
        dd = eq / np.maximum.accumulate(eq) - 1
        for y in years:
            m = dd[:365 * y].min()
            for X in LIMITS:
                hits[y, X] += m <= -X
    return {f"{y}년 · −{int(X * 100)}%": hits[y, X] / n for y in years for X in LIMITS}


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    e = {s: pk[0].ens.fillna(0.0).to_numpy() for s, pk in P.items()}

    def v0(cell):
        return sum(K.sim(pk, FC, SC, short_t=(1 - e[s]) * (hyst(ztrail(pk[0].close, cell[0]).to_numpy(), cell[1], cell[2]) < 0))[0] for s, pk in P.items()) / 2

    now = v0(NOW)
    spot = sum(K.sim(pk, FC, SC, short_t=np.zeros(len(pk[0])))[0] for pk in P.values()) / 2
    cells = [v0(c) for c in GRID]
    # 1. 지나간 길
    r1 = {}
    for name, eq in (("지금 봇(지금 값)", now), ("숏 없는 봇", spot)):
        mdd = float((eq / eq.cummax() - 1).min())
        r1[name] = {f"−{int(X * 100)}%": first_hit(eq, X) for X in LIMITS}
        r1[name]["최대낙폭"] = mdd
        print(f"① {name}: 최대 낙폭 {mdd * 100:.1f}% | " + " · ".join("−{}%: {}".format(int(X * 100), fmt(r1[name]["−{}%".format(int(X * 100))])) for X in LIMITS))
    cellhit = {}
    for X in LIMITS:
        hs = [first_hit(c, X) for c in cells]
        got = [h for h in hs if h]
        nxt = [h["뒤1년"] for h in got if h["뒤1년"] is not None]
        cellhit[f"−{int(X * 100)}%"] = dict(걸린칸=len(got), 뒤1년가운데=float(np.median(nxt)) if nxt else None, 뒤1년양수=float(np.mean([v > 0 for v in nxt])) if nxt else None, 날=sorted({h["날"][:7] for h in got}))
        v = cellhit[f"−{int(X * 100)}%"]
        print(f"① 판별기 36칸(지금 봇 꼴) · 한도 −{int(X * 100)}%: 걸린 칸 {v['걸린칸']}/36" + (f" · 걸린 달 {v['날'][:6]} · 그 뒤 1년을 계속 돌렸다면 가운데 {v['뒤1년가운데'] * 100:+.0f}% · + 인 비율 {v['뒤1년양수'] * 100:.0f}%" if v["걸린칸"] else ""))
    r1["36칸"] = cellhit
    pb = L76.mkpack(L76.series("BTC"), 0.0)
    b13 = K.sim(pb, FC, SC, start="2013-01-01", short_t=np.zeros(len(pb[0])))[0]
    others = {"BTC 2013 ~ 2019": b13}
    for sym in L77.ALTS:
        pk = L77.perp_pack(sym)
        others[f"{sym} 2020-04 ~"] = K.sim(pk, FC, SC, start=L77.S20, short_t=np.zeros(len(pk[0])))[0]
    r1["다른길"] = {}
    for name, eq in others.items():
        h = first_hit(eq, 0.50)
        r1["다른길"][name] = dict(최대낙폭=float((eq / eq.cummax() - 1).min()), 걸림=h)
    hs = [v["걸림"] for v in r1["다른길"].values() if v["걸림"]]
    nx = [h["뒤1년"] for h in hs if h["뒤1년"] is not None]
    print("① 숏 없는 봇을 다른 길에 — 한도 −50%: " + " · ".join(k + " " + fmt(v["걸림"]) for k, v in r1["다른길"].items()))
    print(f"   걸린 길 {len(hs)}/{len(others)} · 그 뒤 1년 가운데 {np.median(nx) * 100:+.0f}% · + 인 비율 {np.mean([v > 0 for v in nx]) * 100:.0f}%")
    out["지나간길"] = r1
    # 2. 다시 뽑기
    rn = now.pct_change().dropna()
    pools = {"(가) 지금 봇 · 지금 값": rn.to_numpy(), "(나) 지금 봇 · 36칸 모음": np.concatenate([c.pct_change().dropna().to_numpy() for c in cells]),
             "(다) 숏 없는 봇": spot.pct_change().dropna().to_numpy(), "(라) 지금 봇 · 2022 ~": rn[rn.index >= "2022-01-01"].to_numpy()}
    r2 = {}
    for name, x in pools.items():
        if name.startswith("(나)"):       # 칸마다 길이가 같으니 칸 경계를 넘는 묶음을 피하려고 칸을 하나씩 뽑아 평균
            per = [boot_hit(c.pct_change().dropna().to_numpy(), (1, 3, 5), n=300, seed=113 + i) for i, c in enumerate(cells)]
            r2[name] = {k: float(np.mean([p[k] for p in per])) for k in per[0]}
        else:
            r2[name] = boot_hit(x, (1, 3, 5))
        v = r2[name]
        print(f"② {name:22s} | −40%: 1년 {v['1년 · −40%'] * 100:.0f}% · 3년 {v['3년 · −40%'] * 100:.0f}% · 5년 {v['5년 · −40%'] * 100:.0f}% | −50%: 1년 {v['1년 · −50%'] * 100:.1f}% · 3년 {v['3년 · −50%'] * 100:.1f}% · 5년 {v['5년 · −50%'] * 100:.1f}% | −60%: 1년 {v['1년 · −60%'] * 100:.1f}% · 3년 {v['3년 · −60%'] * 100:.1f}% · 5년 {v['5년 · −60%'] * 100:.1f}%", flush=True)
    out["다시뽑기"] = r2
    # 3. 식(정규 · 독립)
    z = NormalDist().inv_cdf(0.95)
    r3 = {}
    for name, x in (("지금 봇", rn), ("숏 없는 봇", spot.pct_change().dropna())):
        lr = np.log1p(x)
        mu, sd = float(lr.mean() * 365), float(lr.std() * np.sqrt(365))
        f = (z * sd) ** 2 / (4 * mu)
        ac = float(pd.Series(lr).autocorr(1))
        r3[name] = dict(평균=mu, 변동성=sd, 식낙폭=float(1 - np.exp(-f)), 자기상관=ac)
        print(f"③ {name}: 로그 수익 연 평균 {mu * 100:.0f}% · 변동성 {sd * 100:.0f}% → 정규 · 독립 가정의 95% 낙폭 {(1 - np.exp(-f)) * 100:.0f}% (실제 최대 {r1['지금 봇(지금 값)' if name == '지금 봇' else '숏 없는 봇']['최대낙폭'] * 100:.0f}%) · 하루 수익의 1일 자기상관 {ac:+.3f}")
    out["식"] = r3
    tight = r2["(나) 지금 봇 · 36칸 모음"]["3년 · −50%"] > 0.05 or r2["(라) 지금 봇 · 2022 ~"]["3년 · −50%"] > 0.05
    read = "한도가 빡빡하다 — 깨지지 않아도 걸릴 수 있다. 걸렸을 때 어떻게 할지 미리 정해 둘 만하다" if tight else "한도는 넉넉하다"
    print(f"읽기: {read}")
    out["읽기"] = read
    (C.OUT / "loop113.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
