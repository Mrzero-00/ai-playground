"""LOOP.md 115회차: 세금 아래 꼴 견주기 — 코인 마진 꼴(코인을 들고 선물로 줄임)을 114회차의 세금 틀에.
사용법: python3 scripts/lab/loop115.py   → data/lab/loop115.json
세율 0 이면 loopkit.sim · loop79.coinm 과 같은 평가액이 나와야 한다(맞춰 본 뒤 쓴다).
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop79 as L79
import loop114 as L4
import loopkit as K

FC, SC = K.COSTS["기본"]
RATE, DED = L4.RATE, L4.DED
S0 = L79.S0
CAPS = {"1,400 USDT": 1400.0, "10,000 USDT": 1e4, "100,000 USDT": 1e5}
SYMS = ("BTC", "ETH")


class Spot(L4.Sleeve):
    def __init__(self, pack, cap, short, start=S0):
        super().__init__(pack, cap, short)
        self.i0 = int(np.searchsorted(self.idx, pd.Timestamp(start))) - 1

    def unreal(self, i, fut):
        return self.sq * (self.S[i] - self.avg) + (self.hq * (self.entry - self.F[i]) if fut else 0.0)


class CoinM:
    """loop79.coinm 을 하루씩 밟으면서 손익을 센다 — 들어온 코인은 그날 값에 산 것, 나간 코인은 그날 값에 판 것."""

    def __init__(self, fr, x, cap, start=S0, fc=FC, sc=SC):
        self.S, self.P, self.fd, self.idx = fr.S.to_numpy(), fr.P.to_numpy(), fr.fund.to_numpy(), fr.index
        self.i0 = int(np.searchsorted(fr.index, pd.Timestamp(start))) - 1
        self.x, self.fc, self.sc = x, fc, sc
        self.B, self.avg, self.N, self.x_last = cap / self.S[self.i0], self.S[self.i0], 0.0, None
        self.rs = self.rf = 0.0

    def eq(self, i):
        return self.B * self.S[i]

    def _coin(self, q, S):
        if q >= 0:
            self.avg = (self.avg * self.B + q * S) / (self.B + q) if self.B + q > 0 else 0.0
        else:
            self.rs += -q * (S - self.avg)
        self.B += q

    def decide(self, i):
        if self.x_last is None or self.x[i] != self.x_last:
            Nn = max(0.0, (1 - self.x[i]) * self.B * self.S[i])
            fee = self.fc * abs(Nn - self.N) / self.P[i]
            self.rf -= fee * self.S[i]
            self._coin(-fee, self.S[i])
            self.N, self.x_last = Nn, self.x[i]

    def accrue(self, j):
        if self.N > 0:
            q = self.N * (1 / self.P[j] - 1 / self.P[j - 1]) + self.N / self.P[j] * self.fd[j]
            self.rf += q * self.S[j]
            self._coin(q, self.S[j])

    def pay(self, amt, j):
        v = amt / (1 - self.sc)
        self.rs += (v / self.S[j]) * (self.S[j] - self.avg) - self.sc * v
        self.B -= v / self.S[j]

    def unreal(self, i, fut):
        return self.B * (self.S[i] - self.avg)


def portfolio(sl, cap0, fut_taxed, carry=0, rate=RATE, ded=DED):
    first = next(iter(sl.values()))
    dates = first.idx[first.i0:]
    for x in sl.values():
        assert (x.idx[x.i0:] == dates).all()
    tax, due, paid, eq = L4.Tax(rate, ded, carry), [], 0.0, [cap0]

    def total(k):
        return sum(x.eq(x.i0 + k) for x in sl.values())

    for k in range(len(dates) - 1):
        for x in sl.values():
            x.decide(x.i0 + k)
        if dates[k + 1].year != dates[k].year:
            G = sum(x.rs + (x.rf if fut_taxed else 0.0) for x in sl.values())
            for x in sl.values():
                x.rs = x.rf = 0.0
            t = tax.bill(G, dates[k].year)
            if t > 0:
                due.append((pd.Timestamp(dates[k].year + 1, 5, 31), t))
        for x in sl.values():
            x.accrue(x.i0 + k + 1)
        while due and dates[k + 1] >= due[0][0]:
            amt = due.pop(0)[1]
            T = total(k + 1)
            for x in sl.values():
                x.pay(amt * x.eq(x.i0 + k + 1) / T, x.i0 + k + 1)
            paid += amt
        eq.append(total(k + 1))
    last = len(dates) - 1
    G = sum(x.rs + (x.rf if fut_taxed else 0.0) + x.unreal(x.i0 + last, fut_taxed) for x in sl.values())
    final = tax.bill(G, dates[last].year) + sum(a for _, a in due)
    eq = pd.Series(eq, index=dates)
    return dict(eq=eq, 뒤=float(eq.iloc[-1] - final), 낸세금=float(paid + final), 해=dict(tax.log))


def main():
    P = FK.load()
    FR = {s: L79.coinm_frame(s, P[s][0]) for s in SYMS}
    X = {"e": {s: P[s][0].ens.fillna(0.0).to_numpy() for s in SYMS}, "숏": {s: FK.target(P[s][0]) for s in SYMS}}
    out = {"made": datetime.now().isoformat(timespec="seconds"), "공제_USDT": DED, "시작": S0}

    def spot(cap, short):
        return {s: Spot(P[s], cap / 2, short) for s in SYMS}

    def cm(cap, kind):
        return {s: CoinM(FR[s], X[kind][s], cap / 2) for s in SYMS}

    # 0. 맞춰 보기
    ref = {"숏 없는 봇": sum(K.sim(P[s], FC, SC, start=S0, short_t=np.zeros(len(P[s][0])))[0] for s in SYMS) / 2,
           "지금 봇": sum(K.sim(P[s], FC, SC, start=S0)[0] for s in SYMS) / 2,
           "코인 마진 꼴": sum(L79.coinm(FR[s], X["e"][s], FC)[0] for s in SYMS) / 2,
           "코인 마진 꼴 + 숏": sum(L79.coinm(FR[s], X["숏"][s], FC)[0] for s in SYMS) / 2,
           "선물만 F1": sum(FK.simf(P[s], FK.target(P[s][0]), FC, start=S0)[0] for s in SYMS) / 2}
    mine = {"숏 없는 봇": portfolio(spot(1.0, False), 1.0, False, rate=0.0)["eq"], "지금 봇": portfolio(spot(1.0, True), 1.0, True, rate=0.0)["eq"],
            "코인 마진 꼴": portfolio(cm(1.0, "e"), 1.0, True, rate=0.0)["eq"], "코인 마진 꼴 + 숏": portfolio(cm(1.0, "숏"), 1.0, True, rate=0.0)["eq"]}
    for k, v in mine.items():
        gap = float((v / ref[k] - 1).abs().max())
        print(f"맞춰 보기 {k}: 세금 0 의 평가액 {v.iloc[-1]:.4f}배 · 기준 {ref[k].iloc[-1]:.4f}배 · 가장 큰 차이 {gap:.2e}")
        assert gap < 1e-9, (k, gap)
    i0 = {s: int(np.searchsorted(P[s][0].index, pd.Timestamp(S0))) - 1 for s in SYMS}
    hold = sum(0.5 / (1 + SC) * P[s][0].s_close.iloc[-1] / P[s][0].s_close.iloc[i0[s]] for s in SYMS)
    pre = {k: float(v.iloc[-1]) for k, v in ref.items()}
    pre["사서 들고 있기"] = float(hold)
    yrs = (ref["지금 봇"].index[-1] - ref["지금 봇"].index[0]).days / 365.25
    print(f"세금 앞({S0} ~ , {yrs:.2f}년): " + " · ".join(f"{k} {v:.1f}배" for k, v in pre.items()))

    def once(cap, m):  # 끝에 한 번
        g = cap * (m - 1)
        return cap * m - RATE * max(0.0, g - DED)

    rows = {}
    for cn, cap in CAPS.items():
        for carry in (0, 3):
            R = {"사서 들고 있기": ("사서 들고 있기", once(cap, hold), once(cap, hold)),
                 "숏 없는 봇": ("숏 없는 봇",) + (portfolio(spot(cap, False), cap, False, carry)["뒤"],) * 2,
                 "코인 마진 꼴": ("코인 마진 꼴", once(cap, pre["코인 마진 꼴"]), portfolio(cm(cap, "e"), cap, True, carry)["뒤"]),
                 "선물만 F1": ("선물만 F1", cap * pre["선물만 F1"], L4.curve_tax(ref["선물만 F1"], cap, carry=carry)["뒤"]),
                 "지금 봇": ("지금 봇", portfolio(spot(cap, True), cap, False, carry)["뒤"], portfolio(spot(cap, True), cap, True, carry)["뒤"]),
                 "코인 마진 꼴 + 숏": ("코인 마진 꼴 + 숏", once(cap, pre["코인 마진 꼴 + 숏"]), portfolio(cm(cap, "숏"), cap, True, carry)["뒤"])}
            for name, (base, a, b) in R.items():
                rows[f"{cn} · 이월 {carry}년 · {name}"] = dict(앞=pre[base], 밖=float(a / cap), 합산=float(b / cap), 낮은쪽=float(min(a, b) / cap))
            print(f"[{cn} · 손실 이월 {carry}년] " + " | ".join(f"{name} {pre[base]:.1f} → 과세 밖 {a / cap:.1f} · 합산 {b / cap:.1f}배" for name, (base, a, b) in R.items()), flush=True)
    out["rows"] = rows
    # 해마다(10,000 USDT · 현행법 · 합산): 코인 마진 꼴과 숏 없는 봇의 그해 손익 · 세금
    a = portfolio(cm(1e4, "e"), 1e4, True, 0)
    b = portfolio(spot(1e4, False), 1e4, False, 0)
    for name, v in (("코인 마진 꼴 · 합산", a), ("숏 없는 봇", b)):
        ye = v["eq"].groupby(v["eq"].index.year).last()
        print(f"해마다 {name}(10,000 USDT): " + " · ".join(f"{y} 과세 손익 {g:+,.0f} · 세금 {t:,.0f} · 해 끝 평가액 {ye.get(y, float('nan')):,.0f}" for y, (g, t) in v["해"].items()))
    out["해마다"] = {"코인 마진 꼴 · 합산": {str(y): x for y, x in a["해"].items()}, "숏 없는 봇": {str(y): x for y, x in b["해"].items()}}
    key = "10,000 USDT · 이월 0년 · "
    low = {n: rows[key + n]["낮은쪽"] for n in ("사서 들고 있기", "숏 없는 봇", "코인 마진 꼴", "선물만 F1", "지금 봇", "코인 마진 꼴 + 숏")}
    best0 = max(("숏 없는 봇", "코인 마진 꼴"), key=low.get)
    best1 = max(("지금 봇", "코인 마진 꼴 + 숏", "선물만 F1"), key=low.get)
    eaten = rows[key + "코인 마진 꼴"]["합산"] < rows[key + "숏 없는 봇"]["합산"], rows[key + "코인 마진 꼴 + 숏"]["합산"] < rows[key + "지금 봇"]["합산"]
    print("읽기(10,000 USDT · 현행법) 두 해석 가운데 낮은 쪽: " + " · ".join(f"{k} {v:.1f}배" for k, v in low.items()))
    print(f"   해석에 덜 기대는 꼴 — 숏 없는 꼴끼리: {best0} · 숏 있는 꼴끼리: {best1} | 선물이 과세되면 코인 마진 꼴의 덤이 세금에 먹히는가: 숏 없음 {eaten[0]} · 숏 있음 {eaten[1]}")
    out.update(낮은쪽=low, 덜기대는=[best0, best1], 먹힘=[bool(eaten[0]), bool(eaten[1])])
    (C.OUT / "loop115.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
