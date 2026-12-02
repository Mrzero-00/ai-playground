"""LOOP.md 81회차: 선물만 마무리 표 — 코인 마진 꼴 · USDT 마진 꼴에 변동성 줄이기 · 배수 k 를 얹어 나란히.
사용법: python3 scripts/lab/loop81.py   → data/lab/loop81.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop79 as L
import loopkit as K
from loop35 import kpath

S0 = L.S0


def frame(sym, d):
    fr = L.coinm_frame(sym, d)
    k = pd.read_csv(L.CM / f"perp_{sym}.csv", parse_dates=["date"], index_col="date").astype(float)
    fr["PL"], fr["SL"] = k.low.reindex(d.index), d.s_low
    return fr


def coinm2(fr, x, fc, basis="나", start=S0, mm=0.025):
    """코인 담보 + 부호 있는 숏 금액 N = 평가액 × (1 − x). N < 0 이면 코인 마진 롱을 더 든다. 청산이면 그 몫은 0."""
    S, P, fd = fr.S.to_numpy(), fr.P.to_numpy(), fr.fund.to_numpy()
    hi = fr.PH.to_numpy() if basis == "가" else np.minimum(fr.PH.to_numpy(), fr.SH.to_numpy())
    lo = fr.PL.to_numpy() if basis == "가" else np.maximum(fr.PL.to_numpy(), fr.SL.to_numpy())
    i0 = int(np.searchsorted(fr.index, pd.Timestamp(start))) - 1
    B, N, x_last = 1.0 / S[i0], 0.0, None
    eq, liqs, fund, fee = [1.0], [], 0.0, 0.0
    for i in range(i0, len(fr) - 1):
        E = B * S[i]
        if E > 0 and (x_last is None or x[i] != x_last):
            Nn = (1 - x[i]) * E
            f = fc * abs(Nn - N) / P[i]
            B -= f
            fee += f * S[i] / E
            N, x_last = Nn, x[i]
        j = i + 1
        if N != 0 and B > 0:
            dead = False
            if N > B * P[i]:                       # 순 숏: 고가에서
                dead = B + N * (1 / hi[j] - 1 / P[i]) <= mm * N / hi[j]
            elif N < 0:                            # 롱을 더 듦: 저가에서
                dead = B + N * (1 / lo[j] - 1 / P[i]) <= mm * abs(N) / lo[j]
            if dead:
                liqs.append(str(fr.index[j].date()))
                B, N, x_last = 0.0, 0.0, None
            else:
                B += N * (1 / P[j] - 1 / P[i])
                f = N / P[j] * fd[j]
                B += f
                fund += f * S[j] / (B * S[j]) if B > 0 else 0.0
        eq.append(B * S[j])
    return pd.Series(eq, index=fr.index[i0:]), dict(펀딩=fund, 수수료=fee), liqs


def main():
    P = FK.load()
    FR = {s: frame(s, p[0]) for s, p in P.items()}
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    yrs = None
    X = {}
    for s, pk in P.items():
        d = pk[0]
        e = d.ens.fillna(0.0).to_numpy()
        kt = kpath(d, 0.60, 30, kmax=1.0)
        X[s] = dict(롱=e, 숏과=FK.target(d), kt=kt)

    def target(s, short, k, vol):
        x = X[s]["숏과" if short else "롱"] * k
        return x * X[s]["kt"] if vol else x

    def run(kind, short, k, vol, cost, basis):
        fc = K.COSTS[cost][0]
        eqs, fund, liqs = [], [], {}
        for s, pk in P.items():
            x = target(s, short, k, vol)
            if kind == "USDT":
                eq, cnt, lq = FK.simf(pk, x, fc, basis, start=S0)
                fund.append(-cnt["펀딩"])        # simf 의 펀딩은 낸 값이 +
            else:
                eq, cnt, lq = coinm2(FR[s], x, fc, basis)
                fund.append(cnt["펀딩"])
            eqs.append(eq)
            if lq:
                liqs[s] = lq
        port = sum(eqs) / len(eqs)
        return L.spans(port), float(np.mean(fund)), liqs, port

    cases = [("숏 없음 · k 1", False, 1.0, False), ("숏 없음 · k 1 · 변동성 줄이기", False, 1.0, True), ("숏 없음 · k 1.5", False, 1.5, False), ("숏 없음 · k 2", False, 2.0, False),
             ("숏과 함께 · k 1", True, 1.0, False), ("숏과 함께 · k 1 · 변동성 줄이기", True, 1.0, True), ("숏과 함께 · k 1.25", True, 1.25, False), ("숏과 함께 · k 1.5", True, 1.5, False),
             ("숏과 함께 · k 1.5 · 변동성 줄이기", True, 1.5, True), ("숏과 함께 · k 2", True, 2.0, False)]
    better = []
    for name, short, k, vol in cases:
        pair = {}
        for kind in ("USDT", "코인"):
            ev, fund, lq, port = run(kind, short, k, vol, "기본", "나")
            hv = run(kind, short, k, vol, "견고성", "나")[0]
            ga = run(kind, short, k, vol, "기본", "가")
            if yrs is None:
                yrs = (port.index[-1] - port.index[0]).days / 365
            pair[kind] = dict(평가=ev, 견고성=hv, 펀딩연=fund / yrs, 청산나=lq, 청산가=ga[2], 가전체=ga[0]["전체"])
            print(f"{kind:4s} {name:26s} | 전체 {ev['전체']['배']:6.1f}배 연 {ev['전체']['연'] * 100:+4.0f}% 샤프 {ev['전체']['샤프']:.2f} 낙폭 {ev['전체']['낙폭'] * 100:.0f}% | 찾는 {ev['찾는 기간']['샤프']:.2f} · 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} · 견고성 확인 {hv['확인 기간']['샤프']:.2f}"
                  f" | 펀딩(연) {fund / yrs * 100:+.1f}% | 청산 (나) {lq or '없음'} · (가) {ga[2] or '없음'}" + (f" → (가) {ga[0]['전체']['배']:.1f}배" if ga[2] else ""), flush=True)
        out["rows"][name] = pair
        better.append(pair["코인"]["평가"]["전체"]["배"] > pair["USDT"]["평가"]["전체"]["배"] and pair["코인"]["평가"]["확인 기간"]["샤프"] > pair["USDT"]["평가"]["확인 기간"]["샤프"])
    r = out["rows"]
    s1 = r["숏과 함께 · k 1"]["코인"]["평가"]["전체"]["샤프"]
    knob = all(r[n]["코인"]["평가"]["전체"]["샤프"] <= s1 + 0.03 for n in ("숏과 함께 · k 1.5", "숏과 함께 · k 2"))
    ga = [f"{kind} {n}" for n, pr in r.items() for kind in pr if pr[kind]["청산가"]]
    print(f"읽기: ① 줄마다 코인 마진 > USDT 마진(전체 평가액 · 확인 샤프) {sum(better)}/{len(better)} · ② 배수는 손잡이 {knob} · ③ (가) 기준 청산이 나는 줄 {ga or '없음'}")
    out["읽기"] = dict(코인마진이나은줄=int(sum(better)), 줄=len(better), 손잡이=bool(knob), 가청산=ga)
    (C.OUT / "loop81.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
