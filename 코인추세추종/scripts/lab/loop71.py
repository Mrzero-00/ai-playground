"""LOOP.md 71회차: 여러 자산에 추세 걸기 — 코인(F1) + 미국 지수 · 금 · 원유(기초 자산 값으로 어림, 펀딩은 가정).
사용법: python3 scripts/lab/loop71.py   → data/lab/loop71.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K

START, SPLIT, END = "2021-04-01", "2024-01-01", "2026-11-18"
NS = (20, 50, 100, 200)


def assets():
    m = pd.read_csv(C.ML / "macro.csv", parse_dates=["date"], index_col="date")
    a = pd.read_csv(C.ML / "assets.csv", parse_dates=["date"], index_col="date")
    g = pd.read_csv(C.ML / "spot_PAXG.csv", parse_dates=["date"], index_col="date").close.astype(float)
    return {"S&P": m["S&P 500"].dropna(), "나스닥": m["나스닥"].dropna(), "금": g, "원유": a["유가"].dropna()}


def sleeve(px, fund, fc):
    """거래일 종가 px → 달력 날의 하루 수익(롱 e, 펀딩 가정 fund(연), 비용 fc)."""
    px = px[px > 0]
    e = sum((px > px.rolling(n, min_periods=n).mean()).astype(float) for n in NS) / len(NS)
    days = pd.date_range(px.index[0], END)
    p, e = px.reindex(days).ffill(), e.reindex(days).ffill().fillna(0.0)
    es = e.shift(1).fillna(0.0)
    r = es * (p.pct_change().fillna(0.0) - fund / 365) - fc * (e - es).abs().shift(1).fillna(0.0)
    return r, float(es[START:].mean())


def st(r):
    r = r.dropna()
    eq = (1 + r).cumprod()
    yrs = len(r) / 365
    mdd = float((eq / eq.cummax() - 1).min())
    cagr = float(eq.iloc[-1] ** (1 / yrs) - 1)
    return dict(배=float(eq.iloc[-1]), 연=cagr, 샤프=float(r.mean() / r.std() * np.sqrt(365)) if r.std() > 0 else 0.0, 낙폭=mdd, 칼마=cagr / abs(mdd) if mdd else 0.0, 변동성=float(r.std() * np.sqrt(365)))


def spans(r):
    r = r[(r.index >= START) & (r.index <= END)]
    return {"전체": st(r), "찾는 기간": st(r[r.index < SPLIT]), "확인 기간": st(r[r.index >= SPLIT])}


def blend(R, mode, cost=0.001):
    """R 몫의 하루 수익 표. 달마다 목표 비중으로(같은 비중 또는 지난 60일 변동성 반비례)."""
    R = R[(R.index >= pd.Timestamp(START) - pd.Timedelta(days=90)) & (R.index <= END)]
    X, idx, n = R.to_numpy(), R.index, R.shape[1]
    sd = R.rolling(60).std().to_numpy()
    w, eq, out, ws = np.full(n, 1 / n), 1.0, [], np.zeros(n)
    for t in range(len(idx)):
        if t > 0 and idx[t].day == 1:
            tg = np.full(n, 1 / n)
            if mode == "변동성 반비례" and np.all(np.isfinite(sd[t - 1])) and (sd[t - 1] > 0).all():
                tg = (1 / sd[t - 1]) / (1 / sd[t - 1]).sum()
            fee = cost * np.abs(tg - w).sum()
            w = tg
        else:
            fee = 0.0
        ws += w
        g = w * (1 + X[t])
        out.append(g.sum() * (1 - fee) - 1)
        w = g / g.sum()
    s = pd.Series(out, index=idx)[START:]
    s.attrs["비중"] = dict(zip(R.columns, (ws / len(idx)).round(3).tolist()))
    return s


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}

    def build(fund, fc, crypto_cost):
        S, expo = {}, {}
        for s, p in P.items():
            eq = FK.simf(p, FK.target(p[0], 1.0, 1.0), K.COSTS[crypto_cost][0])[0]
            S[s] = eq.pct_change().fillna(0.0)
        for name, px in assets().items():
            S[name], expo[name] = sleeve(px, fund[name], fc)
        return pd.DataFrame(S).fillna(0.0), expo

    base_f = {"S&P": 0.0, "나스닥": 0.0, "금": 0.12, "원유": 0.0}
    hard_f = {"S&P": 0.03, "나스닥": 0.03, "금": 0.12, "원유": 0.05}
    R, expo = build(base_f, 0.001, "기본")
    Rh, _ = build(hard_f, 0.0025, "견고성")
    print("몫마다(기본 가정): " + " | ".join(f"{c} 연 {v['전체']['연'] * 100:+.0f}% 샤프 {v['전체']['샤프']:.2f} 낙폭 {v['전체']['낙폭'] * 100:.0f}% (찾는 {v['찾는 기간']['샤프']:.2f} · 확인 {v['확인 기간']['샤프']:.2f})" for c, v in ((c, spans(R[c])) for c in R.columns)))
    print("몫 사이 상관(하루 수익, 2021-04 ~): " + " ".join(f"{a}-{b} {R[a][START:].corr(R[b][START:]):+.2f}" for a, b in (("BTC", "ETH"), ("BTC", "S&P"), ("BTC", "나스닥"), ("BTC", "금"), ("BTC", "원유"), ("S&P", "금"), ("S&P", "원유"), ("금", "원유"))))
    print("코인 아닌 몫의 평균 비중: " + " ".join(f"{k} {v:.2f}" for k, v in expo.items()))
    res = {}

    def add(name, r, rh):
        res[name] = dict(기본=spans(r), 견고성=spans(rh))
        b, h = res[name]["기본"], res[name]["견고성"]
        print(f"{name:26s} | 전체 {b['전체']['배']:5.2f}배 연 {b['전체']['연'] * 100:+5.1f}% 샤프 {b['전체']['샤프']:.2f} 낙폭 {b['전체']['낙폭'] * 100:.0f}% 변동성 {b['전체']['변동성'] * 100:.0f}% | 찾는 {b['찾는 기간']['연'] * 100:+5.1f}% {b['찾는 기간']['샤프']:.2f}"
              f" | 확인 {b['확인 기간']['연'] * 100:+5.1f}% {b['확인 기간']['샤프']:.2f} 낙폭 {b['확인 기간']['낙폭'] * 100:.0f}% 칼마 {b['확인 기간']['칼마']:.2f} | 견고성 확인 {h['확인 기간']['연'] * 100:+5.1f}% {h['확인 기간']['샤프']:.2f}", flush=True)

    coins, others = ["BTC", "ETH"], ["S&P", "나스닥", "금", "원유"]
    p0, p0h = blend(R[coins], "같은 비중"), blend(Rh[coins], "같은 비중", 0.0025)
    add("P0 코인만(F1)", p0, p0h)
    add("코인 아닌 넷(같은 비중)", blend(R[others], "같은 비중"), blend(Rh[others], "같은 비중", 0.0025))
    p1, p1h = blend(R, "같은 비중"), blend(Rh, "같은 비중", 0.0025)
    add("P1 여섯 몫 같은 비중", p1, p1h)
    p2, p2h = blend(R, "변동성 반비례"), blend(Rh, "변동성 반비례", 0.0025)
    add("P2 변동성 반비례", p2, p2h)
    k = float(p0[p0.index < SPLIT].std() / p2[p2.index < SPLIT].std())
    add(f"P3 = P2 × {k:.2f}(위험 맞춤)", p2 * k, p2h * k)
    out["배수"] = k
    cand = {n: r for n, r in res.items() if n.startswith(("P1", "P2", "P3"))}
    pick = max(cand, key=lambda n: cand[n]["기본"]["찾는 기간"]["샤프"])
    r, b0 = cand[pick], res["P0 코인만(F1)"]
    conds = dict(확인샤프=r["기본"]["확인 기간"]["샤프"] > b0["기본"]["확인 기간"]["샤프"], 확인칼마=r["기본"]["확인 기간"]["칼마"] > b0["기본"]["확인 기간"]["칼마"],
                 낙폭=r["기본"]["전체"]["낙폭"] > -0.60, 견고성=r["견고성"]["확인 기간"]["샤프"] > b0["견고성"]["확인 기간"]["샤프"])
    verdict = "선물만 가운데 낫다(여러 자산)" if all(conds.values()) else "기각"
    print(f"고른 것: {pick} (찾는 기간 샤프 {r['기본']['찾는 기간']['샤프']:.2f} · P0 {b0['기본']['찾는 기간']['샤프']:.2f}) → {conds} → {verdict}")
    # 진단(판정을 바꾸지 않는다): 해마다 · 가장 나쁜 날 · 평균 비중 · 지금 봇(V0)과 같은 기간
    v0 = (sum(K.sim(pk, *K.COSTS["기본"])[0] for pk in P.values()) / len(P)).pct_change().fillna(0.0)
    v0 = v0[(v0.index >= START) & (v0.index <= END)]
    sv = spans(v0)
    print(f"(견줌) 지금 봇 V0 같은 기간 | 전체 {sv['전체']['배']:.2f}배 연 {sv['전체']['연'] * 100:+.1f}% 샤프 {sv['전체']['샤프']:.2f} 낙폭 {sv['전체']['낙폭'] * 100:.0f}% | 찾는 {sv['찾는 기간']['샤프']:.2f} | 확인 {sv['확인 기간']['연'] * 100:+.1f}% {sv['확인 기간']['샤프']:.2f} 낙폭 {sv['확인 기간']['낙폭'] * 100:.0f}%")
    series = {"P0": p0, "P1": p1, "P2": p2, "P3": p2 * k, "V0": v0}
    yr = {n: {str(y): float((1 + g).prod() - 1) for y, g in s.groupby(s.index.year)} for n, s in series.items()}
    for n, s in series.items():
        m30 = (1 + s).rolling(30).apply(np.prod, raw=True).min() - 1
        print(f"{n} 해마다(%): " + " ".join(f"{y} {v * 100:+.0f}" for y, v in yr[n].items()) + f" | 가장 나쁜 하루 {s.min() * 100:.1f}% · 30일 {m30 * 100:.1f}%")
    print("P2 평균 비중: " + " ".join(f"{c} {v:.2f}" for c, v in p2.attrs["비중"].items()))
    print(f"P2 와 P0 의 하루 수익 상관 {p2.corr(p0):+.2f} · 코인 아닌 넷과 P0 {blend(R[others], '같은 비중').corr(p0):+.2f}")
    # 사 두기만(추세 없이) 한 코인 아닌 넷 — 추세 규칙의 몫인지 오른 장의 몫인지
    bh = {}
    for name, px in assets().items():
        days = pd.date_range(px.index[0], END)
        bh[name] = px.reindex(days).ffill().pct_change().fillna(0.0) - base_f[name] / 365
    B = pd.DataFrame({**{c: R[c] for c in coins}, **bh}).fillna(0.0)
    b2 = blend(B, "변동성 반비례")
    sb = spans(b2)
    print(f"(견줌) 코인은 F1 · 넷은 사 두기만, 변동성 반비례 | 전체 연 {sb['전체']['연'] * 100:+.1f}% 샤프 {sb['전체']['샤프']:.2f} 낙폭 {sb['전체']['낙폭'] * 100:.0f}% | 찾는 {sb['찾는 기간']['샤프']:.2f} | 확인 {sb['확인 기간']['연'] * 100:+.1f}% {sb['확인 기간']['샤프']:.2f}")
    out.update(rows=res, 고른것=pick, 조건=conds, 판정=verdict, 해마다=yr, V0=sv, 사두기=sb, 비중=p2.attrs["비중"])
    (C.OUT / "loop71.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
