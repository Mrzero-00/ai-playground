"""LOOP.md 70회차: 거래대금 줄 세우기(덜 거래되는 코인 롱 · 많이 거래되는 코인 숏)의 굳기.
사용법: python3 scripts/lab/loop70.py   → data/lab/loop70.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loop68 as L68
import loopkit as K
from loop39 import boot, st
from loop40 import panel

START, SPLIT = "2020-07-01", "2024-01-01"


def sim(px, fd, sig, fc=0.001, offset=0, side="둘", market=False, kfrac=0.2, kmin=3, period=7):
    r, f, P_, H_ = px.pct_change(fill_method=None).to_numpy(), fd.to_numpy(), px.to_numpy(), px.attrs["high"]
    n_days, n = r.shape
    pos, E, entry = np.zeros(n), 1.0, np.zeros(n)
    start = int(np.searchsorted(px.index, pd.Timestamp(K.START))) - 1
    out, idx = [], []
    for t in range(start, n_days - 1):
        E0 = E
        if (t - offset) % period == 0:
            ok = np.where(np.isfinite(P_[t]) & np.isfinite(sig[t]))[0]
            tgt = np.zeros(n)
            k = max(kmin, int(len(ok) * kfrac))
            if market and len(ok):
                tgt[ok] = 0.5 / len(ok) * E
            elif len(ok) > 2 * k:
                order = ok[np.argsort(sig[t][ok], kind="stable")]
                if side in ("둘", "롱"):
                    tgt[order[:k]] = 0.5 / k * E
                if side in ("둘", "숏"):
                    tgt[order[-k:]] = -0.5 / k * E
            E -= fc * np.abs(tgt - pos).sum()
            pos, entry = tgt, P_[t].copy()
        rr, ff = np.nan_to_num(r[t + 1]), np.nan_to_num(f[t + 1])
        liq = (pos < 0) & (H_[t + 1] >= entry * 1.995)
        if liq.any():
            rr = rr.copy()
            rr[liq] = entry[liq] * 1.995 / P_[t][liq] - 1
        E += float((pos * (rr - ff)).sum())
        pos = pos * (1 + rr)
        pos[liq] = 0.0
        out.append(E / E0 - 1)
        idx.append(px.index[t + 1])
    return pd.Series(out, index=idx)


def tr(px, fd, sig, **kw):
    period = kw.get("period", 7)
    offs = range(0, period, max(1, period // 7))
    eqs = [(1 + sim(px, fd, sig, offset=o, **kw)).cumprod() for o in offs]
    r = (sum(eqs) / len(eqs)).pct_change().fillna(sum(e.iloc[0] for e in eqs) / len(eqs) - 1)
    return r[r.index >= START]


def sp(r):
    return {"전체": r, "2021 빼고": r[r.index.year != 2021], "찾는 기간": r[r.index < SPLIT], "확인 기간": r[r.index >= SPLIT]}


def line(name, r, out):
    row = {k: st(x) for k, x in sp(r).items()}
    lo, hi, pz = boot(r)
    l2, h2, p2 = boot(r[r.index.year != 2021])
    row["부트"], row["부트2021빼고"] = dict(lo=lo, hi=hi), dict(lo=l2, hi=h2, 영아래=p2)
    out[name] = row
    print(f"{name:26s} | 전체 연 {row['전체']['연'] * 100:+6.1f}% {row['전체']['샤프']:+.2f} [{lo:+.2f}, {hi:+.2f}] | 2021 빼고 {row['2021 빼고']['연'] * 100:+6.1f}% {row['2021 빼고']['샤프']:+.2f} [{l2:+.2f}, {h2:+.2f}]"
          f" | 찾는 {row['찾는 기간']['연'] * 100:+6.1f}% {row['찾는 기간']['샤프']:+.2f} | 확인 {row['확인 기간']['연'] * 100:+6.1f}% {row['확인 기간']['샤프']:+.2f}", flush=True)
    return row


def main():
    px0, vol, _ = L68.load()
    coins = [c for c in px0.columns if c != "BTC"]
    px, fd = panel(coins)
    seen = px.notna().rolling(30).sum() >= 30
    V = vol[coins].reindex(px.index).replace(0, np.nan)
    dv = lambda n: np.log(V.rolling(n, min_periods=n).mean()).where(seen).to_numpy()
    s30 = dv(30)
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    print("== (가) 2021 빼고 · 롱 쪽 / 숏 쪽")
    base = line("DV30 5분위(기준)", tr(px, fd, s30), out)
    mk = tr(px, fd, s30, market=True)
    lg, sh = tr(px, fd, s30, side="롱"), tr(px, fd, s30, side="숏")
    line("롱 쪽(덜 거래) − 시장", lg - mk, out)
    line("시장 − 숏 쪽 바구니(많이 거래)", sh + mk, out)
    print("== (나) 코인을 홀 · 짝으로")
    halves = {}
    for lab, sel in (("홀", coins[0::2]), ("짝", coins[1::2])):
        p2, f2 = panel(sel)
        seen2 = p2.notna().rolling(30).sum() >= 30
        s2 = np.log(vol[sel].reindex(p2.index).replace(0, np.nan).rolling(30, min_periods=30).mean()).where(seen2).to_numpy()
        halves[lab] = line(f"{lab} 묶음({len(sel)}개)", tr(p2, f2, s2), out)
    print("== (다) 분위 수 · 창")
    alt = {"3분위": line("3분위", tr(px, fd, s30, kfrac=1 / 3), out), "10분위": line("10분위", tr(px, fd, s30, kfrac=0.1), out),
           "창 60일": line("창 60일", tr(px, fd, dv(60)), out), "창 90일": line("창 90일", tr(px, fd, dv(90)), out)}
    print("== (라) 비용")
    c30 = line("비용 0.30%", tr(px, fd, s30, fc=0.003), out)
    line("비용 0.50%", tr(px, fd, s30, fc=0.005), out)
    print("== (마) 28일마다")
    line("28일마다", tr(px, fd, s30, period=28), out)
    conds = dict(이천이십일빼고=base["2021 빼고"]["샤프"] > 0.5 and base["부트2021빼고"]["lo"] > 0,
                 홀짝=all(h[sp_]["샤프"] > 0 for h in halves.values() for sp_ in ("찾는 기간", "확인 기간")),
                 분위창=all(a["확인 기간"]["샤프"] > 0.3 for a in alt.values()), 비용=c30["확인 기간"]["연"] > 0)
    n = sum(conds.values())
    read = "굳다 — 모의 검증 후보로 둔다" if n == 4 else ("대체로 — 약한 후보" if n == 3 else "굳지 않다 — 후보에서 내린다")
    out["조건"], out["읽기"] = conds, read
    print(f"{conds} → {read}")
    (C.OUT / "loop70.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
