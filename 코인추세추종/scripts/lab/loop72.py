"""LOOP.md 72회차: 여러 자산 추세 묶음(71회차 P2)의 굳기 — 긴 자료의 추세 대 사 두기 · 부트스트랩 · 자산/펀딩/창 · 실제 같은 배수.
사용법: python3 scripts/lab/loop72.py   → data/lab/loop72.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop71 as L
import loopkit as K

START, SPLIT, END = L.START, L.SPLIT, L.END
BASE_F = {"S&P": 0.0, "나스닥": 0.0, "금": 0.12, "원유": 0.0}
HARD_F = {"S&P": 0.03, "나스닥": 0.03, "금": 0.12, "원유": 0.05}
K71 = 4.87


def build(P, fund, fc, crypto_cost):
    S = {}
    for s, p in P.items():
        S[s] = FK.simf(p, FK.target(p[0], 1.0, 1.0), K.COSTS[crypto_cost][0])[0].pct_change().fillna(0.0)
    for name, px in L.assets().items():
        S[name] = L.sleeve(px, fund[name], fc)[0]
    return pd.DataFrame(S).fillna(0.0)


def levblend(R, k=1.0, win=60, cost=0.001, mm=0.01, mode="변동성 반비례"):
    """계좌 하나(교차 증거금). 달 첫날에만 몫마다 k × 비중 × 계좌로 맞춘다. → (하루 수익, 청산 날짜, 든 금액/계좌의 가장 큰 값)"""
    R = R[(R.index >= pd.Timestamp(START) - pd.Timedelta(days=90)) & (R.index <= END)]
    X, idx, n = R.to_numpy(), R.index, R.shape[1]
    sd = R.rolling(win).std().to_numpy()
    E, out, liq, peak = 1.0, [], None, 0.0
    A = k * np.full(n, 1 / n) * E
    for t in range(len(idx)):
        fee = 0.0
        if t > 0 and idx[t].day == 1:
            tg = np.full(n, 1 / n)
            if mode == "변동성 반비례" and np.all(np.isfinite(sd[t - 1])) and (sd[t - 1] > 0).all():
                tg = (1 / sd[t - 1]) / (1 / sd[t - 1]).sum()
            new = k * tg * E
            fee = cost * np.abs(new - A).sum()
            A = new
        E1 = E + (A * X[t]).sum() - fee
        A = A * (1 + X[t])
        out.append(E1 / E - 1 if E > 0 else 0.0)
        E = E1
        if idx[t] >= pd.Timestamp(START):
            peak = max(peak, float(np.abs(A).sum() / E) if E > 0 else np.inf)
        if E <= mm * np.abs(A).sum():
            liq = str(idx[t].date())
            out[-1] = -1.0
            out += [0.0] * (len(idx) - t - 1)
            break
    return pd.Series(out, index=idx)[START:], liq, peak


def sh(x):
    return float(x.mean() / x.std() * np.sqrt(365)) if x.std() > 0 else 0.0


def boot_diff(a, b, block=20, n=2000, seed=71):
    rng = np.random.default_rng(seed)
    x = np.column_stack([a.to_numpy(), b.to_numpy()])
    T = len(x)
    nb = int(np.ceil(T / block))
    d = []
    for _ in range(n):
        st = rng.integers(0, T - block + 1, nb)
        ix = (st[:, None] + np.arange(block)[None, :]).ravel()[:T]
        s = x[ix]
        d.append(sh(s[:, 0]) - sh(s[:, 1]))
    d = np.array(d)
    return dict(차이=sh(x[:, 0]) - sh(x[:, 1]), 아래=float(np.percentile(d, 2.5)), 위=float(np.percentile(d, 97.5)), 양수비율=float((d > 0).mean()))


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    R, Rh = build(P, BASE_F, 0.001, "기본"), build(P, HARD_F, 0.0025, "견고성")
    coins = ["BTC", "ETH"]
    p0, p0h = L.blend(R[coins], "같은 비중"), L.blend(Rh[coins], "같은 비중", 0.0025)
    p2 = L.blend(R, "변동성 반비례")
    v = lambda s: s[s.index >= SPLIT]
    ref, refh = sh(v(p0)), sh(v(p0h))
    print(f"기준: P0 확인 기간 샤프 {ref:.2f}(견고성 {refh:.2f}) · P2 {sh(v(p2)):.2f}")

    # 1. 긴 자료: 나스닥 추세 대 사 두기
    nq = L.assets()["나스닥"]
    days = pd.date_range(nq.index[0], END)
    long = {}
    wins = {"1973 ~ 74": ("1973-01-01", "1974-12-31"), "1987": ("1987-08-01", "1987-12-31"), "2000 ~ 02": ("2000-03-01", "2002-10-31"), "2007 ~ 09": ("2007-10-01", "2009-03-31"), "2020": ("2020-02-01", "2020-04-30"), "2022": ("2022-01-01", "2022-12-31")}
    for f in (0.0, 0.03):
        tr = L.sleeve(nq, f, 0.001)[0]
        bh = nq.reindex(days).ffill().pct_change().fillna(0.0) - f / 365
        row = {}
        for name, (a, b) in {"1972-01 ~ 2021-03(창 밖)": ("1972-01-01", "2021-03-31"), "1972-01 ~ 2026-11": ("1972-01-01", END)}.items():
            row[name] = dict(추세=L.st(tr[a:b]), 사두기=L.st(bh[a:b]))
        row["내린 장"] = {k: dict(추세=float((1 + tr[a:b]).prod() - 1), 사두기=float((1 + bh[a:b]).prod() - 1)) for k, (a, b) in wins.items()}
        long[f"펀딩 {f * 100:.0f}%"] = row
        o = row["1972-01 ~ 2021-03(창 밖)"]
        print(f"① 나스닥 펀딩 {f * 100:.0f}% | 창 밖: 추세 연 {o['추세']['연'] * 100:+.1f}% 샤프 {o['추세']['샤프']:.2f} 낙폭 {o['추세']['낙폭'] * 100:.0f}% · 사 두기 연 {o['사두기']['연'] * 100:+.1f}% 샤프 {o['사두기']['샤프']:.2f} 낙폭 {o['사두기']['낙폭'] * 100:.0f}%"
              f" | 내린 장(추세/사 두기 %): " + " ".join(f"{k} {x['추세'] * 100:+.0f}/{x['사두기'] * 100:+.0f}" for k, x in row["내린 장"].items()))
    o0, o3 = long["펀딩 0%"]["1972-01 ~ 2021-03(창 밖)"], long["펀딩 3%"]["1972-01 ~ 2021-03(창 밖)"]
    c1 = all(o["추세"]["샤프"] >= o["사두기"]["샤프"] and o["추세"]["낙폭"] > o["사두기"]["낙폭"] * 2 / 3 for o in (o0, o3))
    out["긴자료"] = long

    # 2. 부트스트랩
    bt = dict(확인=boot_diff(v(p2), v(p0)), 전체=boot_diff(p2, p0))
    for k_, b in bt.items():
        print(f"② {k_} 기간 샤프 차이(P2 − P0) {b['차이']:+.2f} [95% {b['아래']:+.2f}, {b['위']:+.2f}] · 양수 비율 {b['양수비율'] * 100:.0f}%")
    c2 = bt["확인"]["아래"] > 0
    out["부트스트랩"] = bt

    # 3. 자산 · 펀딩 · 창
    cells = {}
    for drop in (["S&P"], ["나스닥"], ["금"], ["원유"], ["S&P", "나스닥"]):
        cells["빼기 " + " · ".join(drop)] = L.blend(R[[c for c in R.columns if c not in drop]], "변동성 반비례")
    for name, f in (("지수 펀딩 5%", {**BASE_F, "S&P": 0.05, "나스닥": 0.05}), ("지수 펀딩 8%", {**BASE_F, "S&P": 0.08, "나스닥": 0.08}), ("금 펀딩 20%", {**BASE_F, "금": 0.20})):
        cells[name] = L.blend(build(P, f, 0.001, "기본"), "변동성 반비례")
    for w in (30, 90, 120):
        cells[f"창 {w}일"] = levblend(R, 1.0, w)[0]
    rows3 = {}
    for name, s in cells.items():
        sp = L.spans(s)
        rows3[name] = sp
        print(f"③ {name:14s} | 전체 연 {sp['전체']['연'] * 100:+5.1f}% 샤프 {sp['전체']['샤프']:.2f} 낙폭 {sp['전체']['낙폭'] * 100:.0f}% | 찾는 {sp['찾는 기간']['샤프']:.2f} | 확인 {sp['확인 기간']['연'] * 100:+5.1f}% {sp['확인 기간']['샤프']:.2f} {'○' if sp['확인 기간']['샤프'] > ref else '×'}")
    c3 = all(r["확인 기간"]["샤프"] > ref for r in rows3.values())
    out["칸"] = rows3

    # 4. 실제 같은 배수
    chk = levblend(R, 1.0)[0]
    print(f"계산기 확인: k = 1 달마다 묶음 대 71회차 P2 — 마지막 값 차이 {((1 + chk).prod() / (1 + p2).prod() - 1) * 100:+.3f}%")
    rows4 = {}
    for k in (1.0, 2.0, 3.0, K71):
        s, liq, peak = levblend(R, k)
        sh_, liqh, _ = levblend(Rh, k, cost=0.0025)
        ideal = L.spans(p2 * k)
        sp, sph = L.spans(s), L.spans(sh_)
        yr = {str(y): float((1 + g).prod() - 1) for y, g in s.groupby(s.index.year)}
        rows4[f"k {k:g}"] = dict(기본=sp, 견고성=sph, 청산=liq, 견고성청산=liqh, 가장큰배수=peak, 날마다맞춤=ideal, 해마다=yr, 나쁜하루=float(s.min()))
        print(f"④ k {k:4.2f} | 전체 {sp['전체']['배']:6.2f}배 연 {sp['전체']['연'] * 100:+5.1f}% 샤프 {sp['전체']['샤프']:.2f} 낙폭 {sp['전체']['낙폭'] * 100:.0f}% | 확인 {sp['확인 기간']['연'] * 100:+5.1f}% {sp['확인 기간']['샤프']:.2f} 낙폭 {sp['확인 기간']['낙폭'] * 100:.0f}% | 견고성 확인 {sph['확인 기간']['샤프']:.2f}"
              f" | 청산 {liq or '없음'} · 가장 큰 배수 {peak:.2f} · 가장 나쁜 하루 {s.min() * 100:.1f}% | (날마다 맞춤이면 {ideal['전체']['배']:.2f}배 낙폭 {ideal['전체']['낙폭'] * 100:.0f}%) | 해 " + " ".join(f"{v_ * 100:+.0f}" for v_ in yr.values()))
    r = rows4[f"k {K71:g}"]
    c4 = r["청산"] is None and r["견고성청산"] is None and r["기본"]["전체"]["낙폭"] > -0.60 and r["기본"]["확인 기간"]["샤프"] > ref and r["견고성"]["확인 기간"]["샤프"] > refh
    out["배수"] = rows4
    conds = {"① 긴 자료": bool(c1), "② 부트스트랩": bool(c2), "③ 열한 칸": bool(c3), "④ 배수": bool(c4)}
    n = sum(conds.values())
    verdict = "굳다 — 모의 검증 후보(기초 자산 어림)" if n == 4 else f"굳지 않다({n}/4)"
    print(f"조건: {conds} → {verdict}")
    out.update(조건=conds, 판정=verdict, 기준=dict(P0=ref, P0견고성=refh))
    (C.OUT / "loop72.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
