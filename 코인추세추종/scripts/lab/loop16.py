"""LOOP.md 16회차: 기대의 폭 — 구간 굴리기 · 낙폭 · 다시 뽑기. 사용법: python3 scripts/lab/loop16.py → data/lab/loop16.json"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K
from loop15 import GRID, NOW
from regime3 import hyst, ztrail


def sleeves(packs, cell=None, noshort=False, **kw):
    fc, sc = K.COSTS["기본"]
    out = {}
    for s, p in packs.items():
        d = p[0]
        k2 = dict(kw)
        if noshort:
            k2["short_t"] = np.zeros(len(d))
        elif cell:
            k2["short_t"] = (1 - d.ens.fillna(0.0).to_numpy()) * (hyst(ztrail(d.close, cell[0]).to_numpy(), cell[1], cell[2]) < 0)
        out[s] = K.sim(p, fc, sc, **k2)[0]
    return out


def roll(sl, H):
    """날마다 시작해 H 일 뒤 평가액(시작할 때 반반)."""
    return sum(0.5 * (e.shift(-H) / e) for e in sl.values()).dropna().to_numpy()


def summ(x):
    x = np.asarray(x)
    return {"손실 비율": float((x < 1).mean()), "가장 나쁨": float(x.min()), "아래 10%": float(np.percentile(x, 10)), "가운데": float(np.median(x)), "위 10%": float(np.percentile(x, 90)), "수": int(len(x))}


def under_water(eq):
    peak, longest, cur = eq.cummax(), 0, 0
    for a, b in zip(eq.to_numpy(), peak.to_numpy()):
        cur = cur + 1 if a < b else 0
        longest = max(longest, cur)
    return float((eq / peak - 1).min()), int(longest)


def boot(sl, start, n=2000, H=1095, block=20, seed=7):
    r = pd.DataFrame({s: e.pct_change() for s, e in sl.items()}).dropna()
    r = r[r.index >= start].to_numpy()
    rng, T = np.random.default_rng(seed), len(r)
    fin, mdd = np.empty(n), np.empty(n)
    for i in range(n):
        idx, t = np.empty(H, int), rng.integers(T)
        for j in range(H):
            if rng.random() < 1 / block:
                t = rng.integers(T)
            idx[j] = t
            t = (t + 1) % T
        eq = (0.5 * np.cumprod(1 + r[idx], axis=0)).sum(axis=1)
        fin[i], mdd[i] = eq[-1], (eq / np.maximum.accumulate(eq) - 1).min()
    q = lambda x: {"아래 5%": float(np.percentile(x, 5)), "아래 25%": float(np.percentile(x, 25)), "가운데": float(np.median(x)), "위 25%": float(np.percentile(x, 75))}
    return {"3년 뒤 평가액": dict(q(fin), **{"손실 비율": float((fin < 1).mean())}), "3년 최대 낙폭": {"가운데": float(np.median(mdd)), "나쁜 쪽 10%": float(np.percentile(mdd, 10)), "나쁜 쪽 1%": float(np.percentile(mdd, 1))}}


def main():
    P = K.load()
    M = {s: K.intraday_pack(P[s][0], K.spot1m(s)) for s in P}
    hold = {s: (p[0].s_close[p[0].index >= "2019-12-31"] / p[0].s_close.asof(pd.Timestamp("2019-12-31"))) for s, p in P.items()}
    base = {"그냥 보유": hold, "현물 봇(숏 없음)": sleeves(P, noshort=True), "V0 지금 봇": sleeves(P), "추적 7%": sleeves(M, trail=0.07)}
    out = {"made": datetime.now().isoformat(timespec="seconds"), "구간": {}, "낙폭": {}, "다시 뽑기": {}}
    print("== (가) 구간 굴리기 — 지금 값: 손실 비율 · 가장 나쁨 · 아래 10% · 가운데 · 위 10% (배)")
    for H, hn in ((365, "1년"), (730, "2년")):
        for n, sl in base.items():
            s = summ(roll(sl, H))
            out["구간"][f"{hn} · {n}"] = s
            print(f"   {hn} {n:14s} 손실 {s['손실 비율'] * 100:4.0f}% · {s['가장 나쁨']:.2f} · {s['아래 10%']:.2f} · {s['가운데']:.2f} · {s['위 10%']:.2f}  ({s['수']}구간)", flush=True)
    grid = {"V0": [sleeves(P, c) for c in GRID], "추적 7%": [sleeves(M, c, trail=0.07) for c in GRID]}
    print("== (가) 구간 굴리기 — 판별기 값 36칸을 모두 모음")
    for H, hn in ((365, "1년"), (730, "2년")):
        for n, lst in grid.items():
            s = summ(np.concatenate([roll(sl, H) for sl in lst]))
            out["구간"][f"{hn} · {n} · 36칸"] = s
            print(f"   {hn} {n:8s} 36칸 손실 {s['손실 비율'] * 100:4.0f}% · {s['가장 나쁨']:.2f} · {s['아래 10%']:.2f} · {s['가운데']:.2f} · {s['위 10%']:.2f}", flush=True)
    print("== (나) 낙폭 — 전체 기간 최대 낙폭 · 앞 고점을 되찾기까지 가장 긴 날 수")
    for n, sl in base.items():
        m, lw = under_water(sum(sl.values()) / 2)
        out["낙폭"][n] = {"최대 낙폭": m, "가장 긴 회복(일)": lw}
        print(f"   {n:14s} {m * 100:.0f}% · {lw}일")
    for n, lst in grid.items():
        mm = [under_water(sum(sl.values()) / 2) for sl in lst]
        out["낙폭"][f"{n} · 36칸"] = {"최대 낙폭 가운데": float(np.median([a for a, _ in mm])), "최대 낙폭 가장 나쁨": float(min(a for a, _ in mm)), "가장 긴 회복 가운데(일)": float(np.median([b for _, b in mm])), "가장 긴 회복 최악(일)": int(max(b for _, b in mm))}
        print(f"   {n:8s} 36칸: 최대 낙폭 가운데 {np.median([a for a, _ in mm]) * 100:.0f}% · 가장 나쁨 {min(a for a, _ in mm) * 100:.0f}% · 가장 긴 회복 가운데 {np.median([b for _, b in mm]):.0f}일 · 최악 {max(b for _, b in mm)}일")
    print("== (다) 다시 뽑기(3년, 2,000길): 마지막 평가액 아래 5% · 아래 25% · 가운데 · 위 25% · 손실 비율 | 최대 낙폭 가운데 · 나쁜 쪽 10% · 1%")
    for sn, st in (("전체(2020 ~)", "2020-01-01"), ("2022 뒤", "2022-01-01")):
        for n, sl in base.items():
            b = boot(sl, st)
            out["다시 뽑기"][f"{sn} · {n}"] = b
            f, m = b["3년 뒤 평가액"], b["3년 최대 낙폭"]
            print(f"   {sn} {n:14s} {f['아래 5%']:.2f} · {f['아래 25%']:.2f} · {f['가운데']:.2f} · {f['위 25%']:.2f}배 · 손실 {f['손실 비율'] * 100:.0f}% | {m['가운데'] * 100:.0f}% · {m['나쁜 쪽 10%'] * 100:.0f}% · {m['나쁜 쪽 1%'] * 100:.0f}%", flush=True)
    (C.OUT / "loop16.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
