"""LOOP.md 40회차: 펀딩 줄 세우기 굳기 2 — 코인 넓히기(2021-06-30 전에 상장된 USDT 무기한 전부).
규칙은 38회차 그대로(지난 14일 펀딩이 낮은 k 롱 · 높은 k 숏, 7일마다, 0.5 대 0.5), k = 그날 있는 코인 수의 4분의 1(최소 3).
사용법: python3 scripts/lab/loop40.py   → data/lab/loop40.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K
from loop38 import COINS as OLD
from loop39 import boot, spans, st


def panel(coins):
    """(종가 표, 하루 펀딩 표). 00:00 의 펀딩은 앞날 몫. 펀딩 내역이 끝난 날 뒤(상장 폐지)는 비운다. px.attrs['high'] 에 고가."""
    px, fd, hi = {}, {}, {}
    for s in coins:
        d = pd.read_csv(C.ML / f"perp_{s}.csv", parse_dates=["date"], index_col="date")
        f = pd.read_csv(C.ML / f"funding_{s}.csv")
        ts = pd.to_datetime(f.time, utc=True).dt.tz_localize(None) - pd.Timedelta(seconds=1)
        fd[s] = f.rate.astype(float).groupby(ts.dt.normalize()).sum()
        last = fd[s].index.max()
        px[s], hi[s] = d.close.astype(float)[d.index <= last], d.high.astype(float)[d.index <= last]
    px, fd, hi = pd.DataFrame(px), pd.DataFrame(fd), pd.DataFrame(hi)
    px = px[(px.index >= "2019-12-01") & (px.index <= K.END)]
    px.attrs["high"] = hi.reindex(px.index).to_numpy()
    return px, fd.reindex(px.index)


def sim(px, fd, sig, fc=0.001, offset=0, side="둘", market=False, kfrac=0.25, kmin=3, stat=None):
    r, f, P_, H_ = px.pct_change(fill_method=None).to_numpy(), fd.to_numpy(), px.to_numpy(), px.attrs["high"]
    n_days, n = r.shape
    pos, E, entry = np.zeros(n), 1.0, np.zeros(n)
    start = int(np.searchsorted(px.index, pd.Timestamp(K.START))) - 1
    out, idx = [], []
    for t in range(start, n_days - 1):
        E0 = E  # 비용을 빼기 전 — 그날 수익에 다시 맞춘 비용이 들어가게(39 · 40회차 첫 실행은 비용이 빠져 있었다)
        if (t - offset) % 7 == 0:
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
            if stat is not None:
                stat.append((px.index[t].year, len(ok), k))
            E -= fc * np.abs(tgt - pos).sum()
            pos, entry = tgt, P_[t].copy()
        rr, ff = np.nan_to_num(r[t + 1]), np.nan_to_num(f[t + 1])
        liq = (pos < 0) & (H_[t + 1] >= entry * 1.995)
        if liq.any():
            rr = rr.copy()
            rr[liq] = entry[liq] * 1.995 / P_[t][liq] - 1
            if stat is not None:
                stat.append((px.index[t + 1].year, -1, int(liq.sum())))
        E += float((pos * (rr - ff)).sum())
        pos = pos * (1 + rr)
        pos[liq] = 0.0
        out.append(E / E0 - 1)
        idx.append(px.index[t + 1])
    return pd.Series(out, index=idx)


def tranche(px, fd, sig, **kw):
    eqs = [(1 + sim(px, fd, sig, offset=o, **kw)).cumprod() for o in range(7)]
    return (sum(eqs) / 7).pct_change().fillna(sum(e.iloc[0] for e in eqs) / 7 - 1)


def report(name, r, out):
    row = {}
    for n, x in spans(r).items():
        s = st(x)
        lo, hi, pz = boot(x)
        row[n] = dict(s, lo=lo, hi=hi, 영아래=pz)
    yrs = {y: float((1 + r[r.index.year == y]).prod() - 1) for y in range(2020, 2027)}
    out[name] = dict(구간=row, 해=yrs)
    print(f"-- {name}")
    for n, v in row.items():
        print(f"   {n:16s} | 연 {v['연'] * 100:+6.1f}% · 샤프 {v['샤프']:+.2f} [{v['lo']:+.2f}, {v['hi']:+.2f}] · 0 아래 {v['영아래'] * 100:.0f}% · 낙폭 {v.get('낙폭', 0) * 100:.0f}%")
    print("   해마다: " + " ".join(f"{y} {v * 100:+.0f}%" for y, v in yrs.items()), flush=True)
    return row


def main():
    uni = json.loads((C.ML / "perps_universe.json").read_text())
    have = sorted(c for c in uni if (C.ML / f"perp_{c}.csv").exists() and (C.ML / f"funding_{c}.csv").exists())
    new = [c for c in have if c not in OLD]
    gone = [c for c in have if uni[c]["상태"] != "TRADING"]
    print(f"받은 코인 {len(have)}개(새 코인 {len(new)}개, 그 가운데 거래가 끝난 것 {len([c for c in gone if c in new])}개)")
    out = {"made": datetime.now().isoformat(timespec="seconds"), "코인": dict(전부=have, 새=new, 끝난것=gone)}
    res = {}
    for name, coins in (("새 코인들만", new), ("전부", have), ("12개만", [c for c in OLD if c in have])):
        px, fd = panel(coins)
        sig = fd.rolling(14, min_periods=14).mean().to_numpy()
        stat = []
        sim(px, fd, sig, stat=stat)
        cnt = pd.DataFrame([s for s in stat if s[1] >= 0], columns=["y", "n", "k"]).groupby("y").mean()
        liq = pd.DataFrame([s for s in stat if s[1] < 0], columns=["y", "x", "c"]).groupby("y").c.sum() if any(s[1] < 0 for s in stat) else {}
        print(f"== {name}: 해마다 평균 코인 수 " + " ".join(f"{y} {v.n:.0f}(k {v.k:.0f})" for y, v in cnt.iterrows()) + f" · 숏 청산(월요일 몫) {dict(liq)}")
        base = tranche(px, fd, sig)
        res[name] = report(name, base, out)
        rob = tranche(px, fd, sig, fc=0.0025)
        out[name]["견고성"] = {n: st(x) for n, x in spans(rob).items()}
        print("   견고성 비용: " + " | ".join(f"{n} 연 {v['연'] * 100:+.0f}% 샤프 {v['샤프']:+.2f}" for n, v in out[name]["견고성"].items()))
        mk, lg, sh = tranche(px, fd, sig, market=True), tranche(px, fd, sig, side="롱"), tranche(px, fd, sig, side="숏")
        out[name]["쪽"] = {}
        for nm, x in (("시장", mk), ("롱 쪽 − 시장", lg - mk), ("시장 − 높은 바구니", sh + mk)):
            row = {sp: st(v) for sp, v in spans(x).items()}
            out[name]["쪽"][nm] = row
            print(f"   {nm:14s} | " + " | ".join(f"{sp} 연 {v['연'] * 100:+.0f}% {v['샤프']:+.2f}" for sp, v in row.items()))
    nw = res["새 코인들만"]
    a, b, ci = nw["찾는 기간"]["샤프"] > 0.5, nw["확인 기간"]["샤프"] > 0.5, nw["전체"]["lo"] > 0
    read = "12개 밖에서도 선다" if (a and b and ci) else ("기간에 따라 다르다" if (a or b) else "12개의 운이었다")
    out["읽기"] = read
    print(f"읽기: {read} (새 코인들만 — 찾는 기간 샤프 0.5 넘음 {a} · 확인 기간 {b} · 전체 구간 0 위 {ci})")
    (C.OUT / "loop40.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
