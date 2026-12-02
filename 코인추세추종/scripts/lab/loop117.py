"""LOOP.md 117회차: 원화로 본 수익 — 암묵 환율(업비트 ÷ 바이낸스) · 웃돈 · 봇 평가액을 원화로.
사용법: python3 scripts/lab/loop117.py   → data/lab/loop117.json   (자료: data/KRW-*.csv · fetch_fx.py)
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K

FC, SC = K.COSTS["기본"]
DATA = C.ML.parent
END = "2026-11-22"


def krw(sym):
    return pd.read_csv(DATA / f"KRW-{sym}.csv", parse_dates=["date"], index_col="date").close.astype(float)


def q(x):
    return dict(가운데=float(x.median()), p5=float(x.quantile(0.05)), p95=float(x.quantile(0.95)), 최저=float(x.min()), 최고=float(x.max()))


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    now = sum(K.sim(pk, FC, SC)[0] for pk in P.values()) / 2
    spot = sum(K.sim(pk, FC, SC, short_t=np.zeros(len(pk[0])))[0] for pk in P.values()) / 2
    idx = now.index
    S = {s: P[s][0].s_close.reindex(idx) for s in ("BTC", "ETH")}
    hold = sum(0.5 * S[s] / S[s].iloc[0] for s in S)
    # 1. 암묵 환율
    I = {s: (krw(s).reindex(idx) / S[s]) for s in S}
    c = {s: float(np.corrcoef(krw(s).reindex(idx).pct_change().dropna(), S[s].pct_change().reindex(krw(s).reindex(idx).pct_change().dropna().index))[0, 1]) for s in S}
    lag = float(krw("BTC").reindex(idx).pct_change().corr(S["BTC"].pct_change().shift(1)))
    gap = (I["ETH"] / I["BTC"] - 1).dropna()
    print(f"① 하루가 같은가: 업비트 · 바이낸스 하루 수익의 상관 BTC {c['BTC']:.3f} · ETH {c['ETH']:.3f}(하루 밀어 본 상관 {lag:+.3f}) | ETH 로 본 암묵 환율 ÷ BTC 로 본 것 − 1: 가운데 {gap.median() * 100:+.2f}% · 5 ~ 95% {gap.quantile(0.05) * 100:+.2f} ~ {gap.quantile(0.95) * 100:+.2f}%")
    Ib = I["BTC"].ffill()
    u = krw("USDT").reindex(idx).dropna()
    g2 = (Ib.reindex(u.index) / u - 1)
    print(f"   업비트 KRW-USDT({u.index[0].date()} ~ {u.index[-1].date()})와 견줌: 암묵 환율 ÷ USDT 값 − 1 가운데 {g2.median() * 100:+.2f}% · 5 ~ 95% {g2.quantile(0.05) * 100:+.2f} ~ {g2.quantile(0.95) * 100:+.2f}%")
    out["맞춤"] = dict(상관=c, 밀린상관=lag, ETH대BTC=q(gap), USDT대=q(g2))
    # 2. 웃돈
    fx = pd.read_csv(C.ML / "fx" / "DEXKOUS.csv", parse_dates=["observation_date"], index_col="observation_date").iloc[:, 0]
    fx = pd.to_numeric(fx, errors="coerce").dropna().reindex(idx, method="ffill")
    prem = (Ib / fx - 1).dropna()
    yr = {str(y): float(g.median()) for y, g in prem.groupby(prem.index.year)}
    print(f"② 웃돈(암묵 환율 ÷ 달러/원 − 1): 가운데 {prem.median() * 100:+.2f}% · 5 ~ 95% {prem.quantile(0.05) * 100:+.2f} ~ {prem.quantile(0.95) * 100:+.2f}% · 끝 {prem.min() * 100:+.1f}%({prem.idxmin().date()}) ~ {prem.max() * 100:+.1f}%({prem.idxmax().date()}) · 지금 {prem.iloc[-1] * 100:+.2f}% | 해마다 가운데 " + " ".join(f"{y} {v * 100:+.1f}%" for y, v in yr.items()))
    print(f"   달러/원 {fx.iloc[0]:,.0f} → {fx.iloc[-1]:,.0f}({(fx.iloc[-1] / fx.iloc[0] - 1) * 100:+.1f}%) · 암묵 환율 {Ib.iloc[0]:,.0f} → {Ib.iloc[-1]:,.0f}({(Ib.iloc[-1] / Ib.iloc[0] - 1) * 100:+.1f}%)")
    out["웃돈"] = dict(q(prem), 지금=float(prem.iloc[-1]), 해=yr, 달러원=[float(fx.iloc[0]), float(fx.iloc[-1])], 암묵=[float(Ib.iloc[0]), float(Ib.iloc[-1])])
    # 3. 원화로 본 평가액
    r3 = {}
    dI = Ib.pct_change()
    for name, eq in (("사서 들고 있기", hold), ("숏 없는 봇", spot), ("지금 봇", now)):
        ek = eq * Ib / Ib.iloc[0]
        a, b = K.evaluate(eq), K.evaluate(ek)
        SP = ("전체", "찾는 기간", "확인 기간")
        r3[name] = {"USDT": {sp: {k: a[sp][k] for k in ("배", "샤프", "MDD")} for sp in SP}, "원화": {sp: {k: b[sp][k] for k in ("배", "샤프", "MDD")} for sp in SP}, "상관": float(eq.pct_change().corr(dI))}
        print(f"③ {name}: USDT {a['전체']['배']:.1f}배 · {a['전체']['샤프']:.2f} · {a['전체']['MDD'] * 100:.0f}% → 원화 {b['전체']['배']:.1f}배 · {b['전체']['샤프']:.2f} · {b['전체']['MDD'] * 100:.0f}% | 확인 기간 {a['확인 기간']['배']:.2f}배 · {a['확인 기간']['샤프']:.2f} → {b['확인 기간']['배']:.2f}배 · {b['확인 기간']['샤프']:.2f} | 하루 수익과 암묵 환율 변화의 상관 {r3[name]['상관']:+.2f}")
    cb = float(S["BTC"].pct_change().corr(dI))
    wk = float(S["BTC"].resample("W").last().pct_change().corr(Ib.resample("W").last().pct_change()))
    wf = float(S["BTC"].resample("W").last().pct_change().corr(fx.resample("W").last().pct_change()))
    wp = float(S["BTC"].resample("W").last().pct_change().corr(prem.resample("W").last().diff()))
    print(f"   BTC 하루 수익과 암묵 환율 변화의 상관 {cb:+.2f} · 주 단위 {wk:+.2f}(달러/원과 {wf:+.2f} · 웃돈 변화와 {wp:+.2f}) | 암묵 환율의 연 변동성 {dI.std() * np.sqrt(365) * 100:.0f}%")
    out["원화"] = r3
    out["상관"] = dict(BTC하루=cb, BTC주=wk, 달러원주=wf, 웃돈주=wp, 암묵변동성=float(dI.std() * np.sqrt(365)))
    # 4. 들어가고 나오는 때
    ch, pc, fc_ = (Ib.shift(-365) / Ib - 1).dropna(), (prem.shift(-365) - prem).dropna(), (fx.shift(-365) / fx - 1).dropna()
    print(f"④ 1년 사이 암묵 환율 변화: 가운데 {ch.median() * 100:+.1f}% · 5 ~ 95% {ch.quantile(0.05) * 100:+.1f} ~ {ch.quantile(0.95) * 100:+.1f}% · 끝 {ch.min() * 100:+.1f} ~ {ch.max() * 100:+.1f}% | 그 가운데 달러/원 {fc_.median() * 100:+.1f}%({fc_.quantile(0.05) * 100:+.1f} ~ {fc_.quantile(0.95) * 100:+.1f}%) · 웃돈 {pc.median() * 100:+.1f}%p({pc.quantile(0.05) * 100:+.1f} ~ {pc.quantile(0.95) * 100:+.1f}%p)")
    out["한해"] = dict(암묵=q(ch), 달러원=q(fc_), 웃돈=q(pc))
    # 5. 웃돈의 되돌아옴
    med = prem.rolling(365, min_periods=180).median()
    fwd = prem.shift(-90) - prem
    hi, lo = fwd[prem > med].dropna(), fwd[prem <= med].dropna()
    dev = (prem - med).dropna()
    ac = float(dev.autocorr(90))
    print(f"⑤ 웃돈이 지난 1년 가운데보다 높던 날 뒤 90일 변화 평균 {hi.mean() * 100:+.2f}%p({len(hi)}일) · 낮던 날 뒤 {lo.mean() * 100:+.2f}%p({len(lo)}일) · 벗어남의 90일 자기상관 {ac:+.2f}")
    out["되돌아옴"] = dict(높던날=float(hi.mean()), 낮던날=float(lo.mean()), 자기상관90=ac)
    a, b = r3["지금 봇"]["USDT"]["전체"], r3["지금 봇"]["원화"]["전체"]
    same = abs(a["샤프"] - b["샤프"]) <= 0.05 and abs(a["MDD"] - b["MDD"]) <= 0.03
    wide = ch.quantile(0.95) > 0.10 or ch.quantile(0.05) < -0.10
    read = ("기준 통화는 봇의 모양을 바꾸지 않는다" if same else f"원화로 보면 봇의 모양이 달라진다(샤프 {a['샤프']:.2f} → {b['샤프']:.2f} · 낙폭 {a['MDD'] * 100:.0f} → {b['MDD'] * 100:.0f}%)") + " · " + ("들어가고 나오는 때의 환율 · 웃돈이 한 해 수익의 눈에 띄는 몫" if wide else "들어가고 나오는 때의 몫은 작다")
    print("읽기: " + read)
    out["읽기"] = read
    (C.OUT / "loop117.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
