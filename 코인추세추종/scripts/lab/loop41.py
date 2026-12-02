"""LOOP.md 41회차: 추세 바스켓 — 무기한 96개에 지금 봇의 추세 판단을 같은 비중으로(롱만 · 롱숏 · F1 꼴).
사용법: python3 scripts/lab/loop41.py   → data/lab/loop41.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K
from loop38 import COINS as OLD
from loop39 import spans, st
from loop40 import panel
from regime3 import hyst, ztrail

NS = (20, 50, 100, 200)


def signals(px):
    """(e, 코인마다의 하락장, BTC 하락장) — 날짜 × 코인 배열."""
    e = sum((px > px.rolling(n, min_periods=n).mean()).astype(float) for n in NS) / len(NS)
    bear = pd.DataFrame({c: pd.Series(hyst(ztrail(px[c].dropna(), 30).to_numpy()) < 0, index=px[c].dropna().index) for c in px}).reindex(px.index).fillna(False)
    return e.to_numpy(), bear.to_numpy().astype(bool)


def targets(px, kind, btc_bear):
    e, bear = signals(px)
    if kind == "A 롱만":
        x = e
    elif kind == "B 롱숏":
        x = 2 * e - 1
    elif kind == "C1 F1 꼴(제 판별기)":
        x = e - (1 - e) * bear
    else:
        x = e - (1 - e) * btc_bear.reindex(px.index).fillna(False).to_numpy()[:, None]
    return np.where(np.isfinite(px.to_numpy()), x, 0.0)


def sim(px, fd, X, fc=0.001, info=None):
    r, f, P_, H_ = px.pct_change(fill_method=None).to_numpy(), fd.to_numpy(), px.to_numpy(), px.attrs["high"]
    n_days, n = r.shape
    pos, E, entry, xl = np.zeros(n), 1.0, np.zeros(n), np.zeros(n)
    start = int(np.searchsorted(px.index, pd.Timestamp(K.START))) - 1
    out, idx, turn, fund, gross = [], [], 0.0, 0.0, 0.0
    for t in range(start, n_days - 1):
        E0 = E
        ch = X[t] != xl
        if ch.any():
            N = max(1, int(np.isfinite(P_[t]).sum()))
            tgt = pos.copy()
            tgt[ch] = X[t][ch] / N * E
            d = np.abs(tgt - pos).sum()
            E -= fc * d
            turn += d / E0
            entry[ch] = np.nan_to_num(P_[t][ch])
            pos, xl = tgt, np.where(ch, X[t], xl)
        rr, ff = np.nan_to_num(r[t + 1]), np.nan_to_num(f[t + 1])
        liq = (pos < 0) & (H_[t + 1] >= entry * 1.995) & (entry > 0)
        if liq.any():
            rr = rr.copy()
            rr[liq] = entry[liq] * 1.995 / P_[t][liq] - 1
        fund += float((pos * ff).sum()) / E
        gross += float(np.abs(pos).sum()) / E
        E += float((pos * (rr - ff)).sum())
        pos = pos * (1 + rr)
        pos[liq], xl[liq] = 0.0, 0.0
        out.append(E / E0 - 1)
        idx.append(px.index[t + 1])
    yrs = len(out) / 365
    if info is not None:
        info.update(회전=turn / yrs, 펀딩=fund / yrs, 노출=gross / len(out))
    return pd.Series(out, index=idx)


def main():
    uni = json.loads((C.ML / "perps_universe.json").read_text())
    have = sorted(c for c in uni if (C.ML / f"perp_{c}.csv").exists() and (C.ML / f"funding_{c}.csv").exists())
    sets = {"BTC · ETH": ["BTC", "ETH"], "12개": [c for c in OLD if c in have], "새 코인 84개": [c for c in have if c not in OLD], "96개 전부": have}
    pb, _ = panel(["BTC"])
    btc_bear = pd.Series(hyst(ztrail(pb["BTC"].dropna(), 30).to_numpy()) < 0, index=pb["BTC"].dropna().index)
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    R = {}
    for sn, coins in sets.items():
        px, fd = panel(coins)
        for kind in ("A 롱만", "B 롱숏", "C1 F1 꼴(제 판별기)", "C2 F1 꼴(BTC 판별기)"):
            X = targets(px, kind, btc_bear)
            info = {}
            r = sim(px, fd, X, info=info)
            rh = sim(px, fd, X, fc=0.0025)
            row = dict(기본={sp: st(x) for sp, x in spans(r).items()}, 견고성={sp: st(x) for sp, x in spans(rh).items()}, 해={y: float((1 + r[r.index.year == y]).prod() - 1) for y in range(2020, 2027)},
                       배=float((1 + r).prod()), **info)
            R[(sn, kind)] = row
            out["rows"][f"{sn} | {kind}"] = row
            b, h = row["기본"], row["견고성"]
            print(f"{sn:10s} {kind:16s} | 전체 {row['배']:6.1f}배 연 {b['전체']['연'] * 100:+5.0f}% 샤프 {b['전체']['샤프']:.2f} 낙폭 {b['전체']['낙폭'] * 100:.0f}% | 찾는 {b['찾는 기간']['샤프']:.2f} | 확인 연 {b['확인 기간']['연'] * 100:+4.0f}% 샤프 {b['확인 기간']['샤프']:.2f} 낙폭 {b['확인 기간']['낙폭'] * 100:.0f}%"
                  f" | 견고성 전체 {h['전체']['샤프']:.2f} 확인 {h['확인 기간']['샤프']:.2f} | 노출 {row['노출']:.2f} 회전 {row['회전']:.0f} 펀딩 {row['펀딩'] * 100:+.0f}% | 해 " + " ".join(f"{v * 100:+.0f}" for v in row["해"].values()), flush=True)
    kinds = ("A 롱만", "B 롱숏", "C1 F1 꼴(제 판별기)", "C2 F1 꼴(BTC 판별기)")
    pick = max(kinds, key=lambda k: R[("96개 전부", k)]["기본"]["찾는 기간"]["샤프"])
    a, b2 = R[("96개 전부", pick)], R[("BTC · ETH", pick)]
    cal = lambda s: s["연"] / abs(s["낙폭"]) if s.get("낙폭") else 0.0
    c1 = all(a["기본"][sp]["샤프"] > b2["기본"][sp]["샤프"] for sp in ("찾는 기간", "확인 기간"))
    c2 = a["기본"]["확인 기간"]["샤프"] > 1.06 and cal(a["기본"]["확인 기간"]) > 1.06
    c3 = a["기본"]["전체"]["낙폭"] > -0.60
    c4 = a["견고성"]["확인 기간"]["샤프"] > 0.95
    verdict = "선물만 가운데 낫다(나눠 담기가 보탠다)" if (c1 and c2 and c3 and c4) else ("나눠 담기는 보태지만 F1 에는 못 미친다" if c1 else "기각")
    print(f"고른 꼴(96개 · 찾는 기간 샤프): {pick} → 둘만보다 두 기간 위 {c1} · 확인 기간 F1 위 {c2} · 낙폭 {c3} · 견고성 {c4} → {verdict}")
    out.update(고른꼴=pick, 판정=verdict)
    (C.OUT / "loop41.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
