"""LOOP.md 48회차: 새로 상장된 무기한 숏(+ BTC 롱) — 상장 뒤 s 일째 종가에 숏을 잡아 H 일 든다. 7일마다 다시 맞춤, 요일 일곱 묶음.
자료: scripts/lab/fetch_perps.py 2021-07-01 2026-08-31 new  →  data/ml/perps_universe_new.json · perp_<코인>.csv · funding_<코인>.csv
사용법: python3 scripts/lab/loop48.py   → data/lab/loop48.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K
from loop39 import boot, st
from loop40 import panel

START = "2021-08-01"
SPLIT = "2024-01-01"


def spans(r):
    return {"전체": r, "찾는 기간": r[r.index < SPLIT], "확인 기간": r[r.index >= SPLIT]}


def sim(px, fd, act, hedge, fc=0.001, offset=0, btc=None):
    """act 날짜 × 코인 참 · 거짓(그날 숏으로 들 코인). 같은 비중 합 −0.5(들 코인이 3 보다 적으면 그만큼 줄인다), hedge 면 BTC +0.5 × (숏 합 ÷ 0.5).
    숏은 1배 격리 — 그날 고가가 잡은 값의 1.995배면 청산 뒤 그 코인은 다시 잡지 않는다. 하루 수익 Series."""
    r, f, P_, H_ = px.pct_change(fill_method=None).to_numpy(), fd.to_numpy(), px.to_numpy(), px.attrs["high"]
    rb, fb = btc
    n_days, n = r.shape
    pos, hb, E, entry = np.zeros(n), 0.0, 1.0, np.zeros(n)
    dead = np.zeros(n, bool)
    start = int(np.searchsorted(px.index, pd.Timestamp(START))) - 1
    out, idx, stat = [], [], dict(청산=0, 평균코인=0.0, 날=0, 회전=0.0, 펀딩=0.0)
    for t in range(start, n_days - 1):
        E0 = E
        if (t - offset) % 7 == 0:
            ok = np.where(act[t] & np.isfinite(P_[t]) & ~dead)[0]
            tgt = np.zeros(n)
            if len(ok):
                tot = 0.5 * min(1.0, len(ok) / 3)
                tgt[ok] = -tot / len(ok) * E
            hb_new = -tgt.sum() if hedge else 0.0
            d = np.abs(tgt - pos).sum() + abs(hb_new - hb)
            E -= fc * d
            stat["회전"] += d / E0
            entry = np.where(tgt != 0, np.where(pos != 0, entry, np.nan_to_num(P_[t])), 0.0)
            pos, hb = tgt, hb_new
        rr, ff = np.nan_to_num(r[t + 1]), np.nan_to_num(f[t + 1])
        liq = (pos < 0) & (entry > 0) & (H_[t + 1] >= entry * 1.995)
        if liq.any():
            rr = rr.copy()
            rr[liq] = entry[liq] * 1.995 / P_[t][liq] - 1
            dead |= liq
            stat["청산"] += int(liq.sum())
        b_r, b_f = (rb[t + 1] if np.isfinite(rb[t + 1]) else 0.0), (fb[t + 1] if np.isfinite(fb[t + 1]) else 0.0)
        stat["펀딩"] += float(-(pos * ff).sum() - hb * b_f) / E
        E += float((pos * (rr - ff)).sum()) + hb * (b_r - b_f)
        pos = pos * (1 + rr)
        pos[liq] = 0.0
        hb *= 1 + b_r
        stat["평균코인"] += int((pos != 0).sum())
        stat["날"] += 1
        out.append(E / E0 - 1)
        idx.append(px.index[t + 1])
    return pd.Series(out, index=idx), stat


def tranche(px, fd, act, hedge, btc, fc=0.001):
    res = [sim(px, fd, act, hedge, fc, o, btc) for o in range(7)]
    eqs = [(1 + r).cumprod() for r, _ in res]
    port = (sum(eqs) / 7).pct_change().fillna(sum(e.iloc[0] for e in eqs) / 7 - 1)
    stt = {k: float(np.mean([s[k] for _, s in res])) for k in res[0][1]}
    yrs = len(port) / 365
    return port, dict(청산=stt["청산"], 평균코인=stt["평균코인"] / stt["날"], 회전=stt["회전"] / yrs, 펀딩=stt["펀딩"] / yrs)


def window(px, s, H):
    """코인마다 첫 일봉 뒤 s 일째부터 H 일 동안 참."""
    act = np.zeros(px.shape, bool)
    P_ = px.to_numpy()
    for j in range(px.shape[1]):
        ok = np.where(np.isfinite(P_[:, j]))[0]
        if len(ok) and px.index[ok[0]] > px.index[0]:  # 표의 첫날부터 있던 코인은 상장일을 모른다 — 뺀다
            a = ok[0] + s
            act[a:a + H, j] = True
    return act


def main():
    uni = json.loads((C.ML / "perps_universe_new.json").read_text())
    have = sorted(c for c, u in uni.items() if u.get("종류") == "COIN" and (C.ML / f"perp_{c}.csv").exists() and (C.ML / f"funding_{c}.csv").exists())
    old_u = json.loads((C.ML / "perps_universe.json").read_text())
    old = sorted(c for c in old_u if c != "BTC" and (C.ML / f"perp_{c}.csv").exists() and (C.ML / f"funding_{c}.csv").exists())
    print(f"새 상장 코인 {len(have)}개(목록 {len(uni)}개) · 오래된 코인 {len(old)}개")
    pb, fb = panel(["BTC"])
    px, fd = panel(have)
    btc = (pb["BTC"].pct_change(fill_method=None).reindex(px.index).to_numpy(), fb["BTC"].reindex(px.index).to_numpy())
    out = {"made": datetime.now().isoformat(timespec="seconds"), "코인수": len(have), "rows": {}}
    R = {}

    def run(name, px_, fd_, act, hedge, btc_):
        r, stt = tranche(px_, fd_, act, hedge, btc_)
        rh, _ = tranche(px_, fd_, act, hedge, btc_, fc=0.0025)
        row = dict(기본={sp: st(x) for sp, x in spans(r).items()}, 견고성={sp: st(x) for sp, x in spans(rh).items()}, 덧=stt, 해={y: float((1 + r[r.index.year == y]).prod() - 1) for y in range(2021, 2027)})
        lo, hi, pz = boot(r)
        row["부트"] = dict(lo=lo, hi=hi, 영아래=pz)
        R[name] = row
        b, h = row["기본"], row["견고성"]
        print(f"{name:26s} | 전체 연 {b['전체']['연'] * 100:+6.1f}% 샤프 {b['전체']['샤프']:+.2f} [{lo:+.2f}, {hi:+.2f}] 낙폭 {b['전체'].get('낙폭', 0) * 100:.0f}% | 찾는 {b['찾는 기간']['연'] * 100:+6.1f}% {b['찾는 기간']['샤프']:+.2f} | 확인 {b['확인 기간']['연'] * 100:+6.1f}% {b['확인 기간']['샤프']:+.2f}"
              f" | 견고성 확인 {h['확인 기간']['연'] * 100:+6.1f}% {h['확인 기간']['샤프']:+.2f} | 평균 {stt['평균코인']:.0f}개 · 청산 {stt['청산']:.0f}번 · 회전 {stt['회전']:.0f} · 펀딩 연 {stt['펀딩'] * 100:+.1f}% | 해 " + " ".join(f"{v * 100:+.0f}" for v in row["해"].values()), flush=True)
        return row

    for s in (1, 7):
        for H in (30, 90, 180):
            act = window(px, s, H)
            run(f"새 상장 숏 + BTC 롱 s{s} H{H}", px, fd, act, True, btc)
    for s, H in ((1, 90), (7, 90)):
        run(f"(견줌) 숏만 s{s} H{H}", px, fd, window(px, s, H), False, btc)
    po, fo = panel(old)
    btc_o = (pb["BTC"].pct_change(fill_method=None).reindex(po.index).to_numpy(), fb["BTC"].reindex(po.index).to_numpy())
    base = run("(견줌) 오래된 코인 숏 + BTC 롱", po, fo, np.isfinite(po.to_numpy()), True, btc_o)
    cand = {n: r for n, r in R.items() if n.startswith("새 상장 숏 + BTC")}
    pick = max(cand, key=lambda n: cand[n]["기본"]["찾는 기간"]["샤프"])
    r = cand[pick]
    conds = dict(확인샤프=r["기본"]["확인 기간"]["샤프"] > 0.5, 견고성=r["견고성"]["확인 기간"]["연"] > 0,
                 오래된것보다=all(r["기본"][sp]["샤프"] > base["기본"][sp]["샤프"] for sp in ("찾는 기간", "확인 기간")))
    verdict = "모의 검증 후보(새 상장 숏)" if all(conds.values()) else "기각"
    print(f"고른 칸: {pick} (찾는 기간 샤프 {r['기본']['찾는 기간']['샤프']:+.2f}) → {conds} → {verdict}")
    out.update(rows=R, 고른칸=pick, 조건=conds, 판정=verdict)
    (C.OUT / "loop48.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
