"""LOOP.md 38회차: 선물만 — 펀딩 줄 세우기(낮은 k 개 롱 · 높은 k 개 숏, 7일마다, 시장 중립).
사용법: python3 scripts/lab/loop38.py   → data/lab/loop38.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K

COINS = ("BTC", "ETH", "BNB", "XRP", "ADA", "LTC", "TRX", "ETC", "LINK", "DOGE", "XLM", "SOL")
LS, KS = (3, 7, 14, 30), (2, 3, 4)


def panel():
    """(종가 표, 하루 펀딩 표) — 날짜 × 코인. 00:00 의 펀딩은 앞날 몫으로 친다(그 시각까지 든 포지션이 낸다)."""
    px, fd, hi = {}, {}, {}
    for s in COINS:
        d = pd.read_csv(C.ML / f"perp_{s}.csv", parse_dates=["date"], index_col="date")
        px[s], hi[s] = d.close.astype(float), d.high.astype(float)
        f = pd.read_csv(C.ML / f"funding_{s}.csv")
        ts = pd.to_datetime(f.time, utc=True).dt.tz_localize(None) - pd.Timedelta(seconds=1)
        fd[s] = f.rate.astype(float).groupby(ts.dt.normalize()).sum()
    px, fd, hi = pd.DataFrame(px), pd.DataFrame(fd), pd.DataFrame(hi)
    px = px[(px.index >= "2019-12-01") & (px.index <= K.END)]
    px.attrs["high"] = hi.reindex(px.index).to_numpy()
    return px, fd.reindex(px.index)


def sim(px, fd, L, k, fc, offset=0, sign=1.0, drop=(), contrib=None):
    """7일마다 지난 L 일 펀딩 평균으로 줄 세워 낮은 k 롱 · 높은 k 숏(sign −1 이면 반대). (평가액, 값 몫, 펀딩 몫, 회전).
    숏은 1배 격리로 본다: 그날 고가가 잡은 값의 1.995배에 닿으면 그 값에 청산되고 다음에 다시 맞출 때까지 비운다(첫 실행에는 이 처리가 없어 평가액이 음수가 된 칸이 있었다).
    drop 뺄 코인 · contrib 코인마다의 손익(평가액 대비 합)을 담을 dict."""
    r = px.pct_change().to_numpy()
    P_, H_ = px.to_numpy(), px.attrs["high"]
    banned = np.array([c in drop for c in px.columns])
    entry = np.zeros(px.shape[1])
    f = fd.to_numpy()
    sig = fd.rolling(L, min_periods=L).mean().to_numpy()
    n_days, n = r.shape
    pos, E = np.zeros(n), 1.0
    eq, pp, pf, turn = [], 0.0, 0.0, 0.0
    start = int(np.searchsorted(px.index, pd.Timestamp(K.START))) - 1
    eq_idx = []
    for t in range(start, n_days - 1):
        if (t - offset) % 7 == 0:
            s = sig[t]
            ok = np.where(np.isfinite(s) & np.isfinite(P_[t]) & ~banned)[0]
            tgt = np.zeros(n)
            if len(ok) > 2 * k:
                order = ok[np.argsort(s[ok], kind="stable")]
                tgt[order[:k]] = sign * 0.5 / k * E
                tgt[order[-k:]] = -sign * 0.5 / k * E
            cost = fc * np.abs(tgt - pos).sum()
            turn += np.abs(tgt - pos).sum() / E
            E -= cost
            pos = tgt
            entry = P_[t].copy()
        rr = np.nan_to_num(r[t + 1])
        liq = (pos < 0) & (H_[t + 1] >= entry * 1.995)
        if liq.any():
            rr = rr.copy()
            rr[liq] = entry[liq] * 1.995 / P_[t][liq] - 1
        ff = np.nan_to_num(f[t + 1])
        a, b = float((pos * rr).sum()), float(-(pos * ff).sum())
        pp += a / E
        pf += b / E
        E += a + b
        if contrib is not None:
            for i in np.nonzero(pos)[0]:
                contrib[px.columns[i]] = contrib.get(px.columns[i], 0.0) + float(pos[i] * (rr[i] - ff[i])) / E
        pos = pos * (1 + rr)
        pos[liq] = 0.0
        eq.append(E)
        eq_idx.append(px.index[t + 1])
    yrs = len(eq) / 365
    return pd.Series([1.0] + eq, index=[px.index[start]] + eq_idx), pp / yrs, pf / yrs, turn / yrs


def med(vals):
    return float(np.median(vals))


def main():
    px, fd = panel()
    P = FK.load()
    f1 = sum(FK.simf(p, FK.target(p[0], 1.0, 1.0), K.COSTS["기본"][0])[0] for p in P.values()) / len(P)
    rf1 = f1.pct_change()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    print(f"펀딩(연, 날 평균 × 365) 코인별: " + " ".join(f"{s} {fd[s].mean() * 365 * 100:+.0f}%" for s in COINS))
    R = {}
    for L in LS:
        for k in KS:
            evs, hvs, parts, cors = [], [], [], []
            for off in range(7):
                eq, pp, pf, turn = sim(px, fd, L, k, 0.001, off)
                evs.append(K.evaluate(eq))
                hvs.append(K.evaluate(sim(px, fd, L, k, 0.0025, off)[0]))
                parts.append((pp, pf, turn))
                cors.append(float(eq.pct_change().corr(rf1)))
            g = lambda sp, f, src=evs: med([e[sp][f] for e in src])
            row = dict(전체=dict(연복리=g("전체", "연복리"), 샤프=g("전체", "샤프"), MDD=g("전체", "MDD")), 찾는=dict(연복리=g("찾는 기간", "연복리"), 샤프=g("찾는 기간", "샤프")),
                       확인=dict(연복리=g("확인 기간", "연복리"), 샤프=g("확인 기간", "샤프"), MDD=g("확인 기간", "MDD"), 샤프폭=(min(e["확인 기간"]["샤프"] for e in evs), max(e["확인 기간"]["샤프"] for e in evs))),
                       견고성확인=dict(연복리=g("확인 기간", "연복리", hvs), 샤프=g("확인 기간", "샤프", hvs)), 값몫=med([p[0] for p in parts]), 펀딩몫=med([p[1] for p in parts]), 회전=med([p[2] for p in parts]),
                       상관=med(cors), 해={y: med([e["해"][y] for e in evs]) for y in evs[0]["해"]})
            R[f"L {L} · k {k}"] = row
            print(f"L {L:2d} · k {k} | 전체 연 {row['전체']['연복리'] * 100:+5.1f}% 샤프 {row['전체']['샤프']:+.2f} 낙폭 {row['전체']['MDD'] * 100:.0f}% | 찾는 {row['찾는']['연복리'] * 100:+5.1f}% {row['찾는']['샤프']:+.2f}"
                  f" | 확인 {row['확인']['연복리'] * 100:+5.1f}% {row['확인']['샤프']:+.2f} ({row['확인']['샤프폭'][0]:+.2f} ~ {row['확인']['샤프폭'][1]:+.2f}) 낙폭 {row['확인']['MDD'] * 100:.0f}%"
                  f" | 견고성 확인 {row['견고성확인']['연복리'] * 100:+5.1f}% | 값 몫 연 {row['값몫'] * 100:+5.1f}% · 펀딩 몫 {row['펀딩몫'] * 100:+5.1f}% · 회전 {row['회전']:.0f} · F1 상관 {row['상관']:+.2f} | 해 "
                  + " ".join(f"{v * 100:+.0f}" for v in row["해"].values()), flush=True)
    pick = max(R, key=lambda n: R[n]["찾는"]["샤프"])
    Lp, kp = (int(x) for x in pick.replace("L ", "").split(" · k "))
    con = {}
    eqp = sim(px, fd, Lp, kp, 0.001, 0, contrib=con)[0]
    yrs = (len(eqp) - 1) / 365
    print("고른 칸의 코인마다 손익(연, 평가액 대비 합): " + " ".join(f"{c} {v / yrs * 100:+.0f}%" for c, v in sorted(con.items(), key=lambda x: -x[1])))
    out["코인손익"] = {c: v / yrs for c, v in con.items()}
    out["빼고"] = {}
    for drop in (("BNB",), ("SOL",), ("BNB", "SOL"), ("BNB", "SOL", "TRX")):
        evs = [K.evaluate(sim(px, fd, Lp, kp, 0.001, off, drop=drop)[0]) for off in range(7)]
        g = lambda sp, f: med([e[sp][f] for e in evs])
        out["빼고"]["·".join(drop)] = dict(전체=g("전체", "샤프"), 전체연=g("전체", "연복리"), 찾는=g("찾는 기간", "샤프"), 확인=g("확인 기간", "샤프"), 확인연=g("확인 기간", "연복리"))
        print(f"{'·'.join(drop)} 빼고 | 전체 연 {g('전체', '연복리') * 100:+.1f}% 샤프 {g('전체', '샤프'):+.2f} | 찾는 {g('찾는 기간', '샤프'):+.2f} | 확인 연 {g('확인 기간', '연복리') * 100:+.1f}% 샤프 {g('확인 기간', '샤프'):+.2f} | 해 " + " ".join(f"{med([e['해'][y] for e in evs]) * 100:+.0f}" for y in evs[0]['해']))
    r = R[pick]
    ok = r["확인"]["샤프"] > 0.5 and r["견고성확인"]["연복리"] > 0
    verdict = "모의 검증 후보(시장 중립 다리)" if ok else "기각"
    pos = [n for n, x in R.items() if x["찾는"]["샤프"] > 0 and x["확인"]["샤프"] > 0]
    print(f"고른 칸: {pick} (찾는 기간 샤프 {r['찾는']['샤프']:+.2f}) → 확인 기간 샤프 {r['확인']['샤프']:+.2f} · 견고성 확인 연 {r['견고성확인']['연복리'] * 100:+.1f}% → {verdict}")
    print("두 기간 모두 샤프 > 0 인 칸:", pos or "없음")
    out.update(rows=R, 고른칸=pick, 판정=verdict, 두기간양수=pos)
    (C.OUT / "loop38.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
