"""LOOP.md 114회차: 국내 가상자산 과세 규칙(보도 기준)을 지나간 길에 얹은 가정 셈 — 세금 앞 · 뒤 평가액.
사용법: python3 scripts/lab/loop114.py   → data/lab/loop114.json
세율 · 공제 0 이면 loopkit.sim 과 같은 평가액이 나와야 한다(맞춰 본 뒤 쓴다).
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K

FC, SC = K.COSTS["기본"]
RATE, KRW, DED_KRW = 0.22, 1450.0, 2_500_000
DED = DED_KRW / KRW
CAPS = {"1,400 USDT": 1400.0, "10,000 USDT": 1e4, "100,000 USDT": 1e5, "아주 큰 돈(공제 무시)": 1e12}
SYMS = ("BTC", "ETH")


class Sleeve:
    """loopkit.sim 의 바탕 가지(손절 · 주문 단위 없음)를 하루씩 밟으면서 실현 손익을 센다."""

    def __init__(self, pack, cap, short, fc=FC, sc=SC):
        d = pack[0]
        self.F, self.S, self.e, self.g, self.fund = (d[k].to_numpy() for k in ("close", "s_close", "ens", "g", "fund"))
        self.idx = d.index
        self.i0 = int(np.searchsorted(d.index, pd.Timestamp(K.START))) - 1
        self.fc, self.sc, self.short = fc, sc, short
        self.cash, self.sq, self.hq, self.entry, self.avg = cap, 0.0, 0.0, 0.0, 0.0
        self.e_last = self.m_last = 0.0
        self.rs = self.rf = 0.0  # 그해 실현 손익: 현물 · 선물

    def eq(self, i):
        return self.cash + self.sq * self.S[i] + self.hq * (self.entry - self.F[i])

    def decide(self, i):
        E, S, F = self.eq(i), self.S[i], self.F[i]
        es = self.e[i]
        want = (1 - self.e[i]) if (self.short and self.g[i] < 0) else 0.0
        if not (es != self.e_last or want != self.m_last or (self.hq == 0 and want > 0)):
            return
        diff = es * E - self.sq * S
        if abs(diff) > 1e-12:
            if diff > 0:
                self.avg = (self.avg * self.sq + diff * (1 + self.sc)) / (self.sq + diff / S)
            else:
                self.rs += (-diff / S) * (S - self.avg) - self.sc * (-diff)
            self.cash -= diff + self.sc * abs(diff)
            self.sq = es * E / S
        N, cur = want * E, self.hq * F
        if N == 0:
            if self.hq > 0:
                pnl = self.hq * (self.entry - F) - self.fc * cur
                self.cash += pnl
                self.rf += pnl
                self.hq = 0.0
        elif self.hq == 0:
            self.hq, self.entry = N / F, F
            self.cash -= self.fc * N
            self.rf -= self.fc * N
        elif N < cur - 1e-12:
            pnl = self.hq * (self.entry - F) - self.fc * (cur + N)
            self.cash += pnl
            self.rf += pnl
            self.hq, self.entry = N / F, F
        elif N > cur + 1e-12:
            add = (N - cur) / F
            self.entry = (self.entry * self.hq + F * add) / (self.hq + add)
            self.hq += add
            self.cash -= self.fc * (N - cur)
            self.rf -= self.fc * (N - cur)
        self.e_last, self.m_last = es, want

    def accrue(self, j):
        if self.hq > 0:
            f = self.hq * self.F[j] * self.fund[j]
            self.cash += f
            self.rf += f

    def pay(self, amt, j):
        self.cash -= amt
        if self.cash < 0 and self.sq > 0:  # 현금이 모자라면 현물을 팔아 낸다
            S = self.S[j]
            v = min(-self.cash / (1 - self.sc), self.sq * S)
            self.rs += (v / S) * (S - self.avg) - self.sc * v
            self.sq -= v / S
            self.cash += v * (1 - self.sc)


class Tax:
    def __init__(self, rate, ded, carry):
        self.rate, self.ded, self.carry = rate, ded, carry
        self.losses, self.log = [], {}

    def bill(self, G, year):
        self.losses = [l for l in self.losses if year - l[0] <= self.carry and l[1] > 0]
        g0 = G
        if G <= 0:
            if self.carry:
                self.losses.append([year, -G])
            self.log[year] = (float(g0), 0.0)
            return 0.0
        for l in self.losses:
            use = min(l[1], G)
            l[1] -= use
            G -= use
        t = self.rate * max(0.0, G - self.ded)
        self.log[year] = (float(g0), float(t))
        return t


def run(P, cap0, short, fut_taxed=False, carry=0, rate=RATE, ded=DED):
    sl = {s: Sleeve(P[s], cap0 / 2, short) for s in SYMS}
    dates = sl["BTC"].idx[sl["BTC"].i0:]
    assert (dates == sl["ETH"].idx[sl["ETH"].i0:]).all()
    tax, due, paid, eq, ystart = Tax(rate, ded, carry), [], 0.0, [cap0], {dates[0].year: cap0}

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
            ystart[dates[k + 1].year] = total(k)
        for x in sl.values():
            x.accrue(x.i0 + k + 1)
        while due and dates[k + 1] >= due[0][0]:
            amt = due.pop(0)[1]
            tot = total(k + 1)
            for x in sl.values():
                x.pay(amt * x.eq(x.i0 + k + 1) / tot, x.i0 + k + 1)
            paid += amt
        eq.append(total(k + 1))
    eq = pd.Series(eq, index=dates)
    last = len(dates) - 1
    G = sum(x.rs + (x.rf if fut_taxed else 0.0) + x.sq * (x.S[x.i0 + last] - x.avg) + (x.hq * (x.entry - x.F[x.i0 + last]) if fut_taxed else 0.0) for x in sl.values())
    final = tax.bill(G, dates[last].year) + sum(a for _, a in due)
    return dict(eq=eq, 뒤=float(eq.iloc[-1] - final), 낸세금=float(paid + final), 해=tax.log, 해시작=ystart)


def curve_tax(unit, cap0, carry=0, rate=RATE, ded=DED):
    """평가액 곡선(1 에서 시작)에 '해마다 평가 손익 전부 과세' 를 얹는다 — 선물만 꼴의 어림."""
    tax, due, paid, v, pnl = Tax(rate, ded, carry), [], 0.0, cap0, 0.0
    r, dates = unit.pct_change().fillna(0.0).to_numpy(), unit.index
    for k in range(1, len(unit)):
        if dates[k].year != dates[k - 1].year:
            t = tax.bill(pnl, dates[k - 1].year)
            pnl = 0.0
            if t > 0:
                due.append((pd.Timestamp(dates[k - 1].year + 1, 5, 31), t))
        pnl += v * r[k]
        v *= 1 + r[k]
        while due and dates[k] >= due[0][0]:
            amt = due.pop(0)[1]
            v -= amt
            paid += amt
    final = tax.bill(pnl, dates[-1].year) + sum(a for _, a in due)
    return dict(뒤=float(v - final), 낸세금=float(paid + final), 해=tax.log)


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "공제_USDT": DED}
    # 0. 맞춰 보기: 세금 0 이면 loopkit.sim 과 같아야 한다
    ref = {False: sum(K.sim(pk, FC, SC, short_t=np.zeros(len(pk[0])))[0] for pk in P.values()) / 2, True: sum(K.sim(pk, FC, SC)[0] for pk in P.values()) / 2}
    for short in (False, True):
        mine = run(P, 1.0, short, rate=0.0)["eq"]
        gap = float((mine / ref[short] - 1).abs().max())
        print(f"맞춰 보기({'지금 봇' if short else '숏 없음'}): 세금 0 의 평가액 {mine.iloc[-1]:.4f}배 · loopkit {ref[short].iloc[-1]:.4f}배 · 가장 큰 차이 {gap:.2e}")
        assert gap < 1e-9, gap
    yrs = (ref[True].index[-1] - ref[True].index[0]).days / 365.25
    f1 = sum(FK.simf(pk, FK.target(pk[0]), FC)[0] for pk in P.values()) / 2
    S0 = {s: P[s][0].s_close.to_numpy()[int(np.searchsorted(P[s][0].index, pd.Timestamp(K.START))) - 1] for s in SYMS}
    hold_mult = sum(0.5 / (1 + SC) * P[s][0].s_close.iloc[-1] / S0[s] for s in SYMS)
    pre = {"사서 들고 있기": hold_mult, "숏 없는 봇": float(ref[False].iloc[-1]), "지금 봇": float(ref[True].iloc[-1]), "선물만 F1": float(f1.iloc[-1])}
    print("세금 앞: " + " · ".join(f"{k} {v:.1f}배" for k, v in pre.items()) + f" ({yrs:.2f}년) · 공제 {DED:,.0f} USDT")

    def cagr(m):
        return m ** (1 / yrs) - 1

    rows = {}
    for cn, cap in CAPS.items():
        for carry in (0, 3):
            R = {}
            g = cap * (hold_mult - 1)
            R["사서 들고 있기(끝에 한 번)"] = ("사서 들고 있기", dict(뒤=cap * hold_mult - RATE * max(0.0, g - DED), 낸세금=RATE * max(0.0, g - DED)))
            R["숏 없는 봇"] = ("숏 없는 봇", run(P, cap, False, carry=carry))
            R["지금 봇 · 선물 과세 밖"] = ("지금 봇", run(P, cap, True, fut_taxed=False, carry=carry))
            R["지금 봇 · 선물 합산"] = ("지금 봇", run(P, cap, True, fut_taxed=True, carry=carry))
            R["선물만 F1 · 과세 밖"] = ("선물만 F1", dict(뒤=cap * pre["선물만 F1"], 낸세금=0.0))
            R["선물만 F1 · 해마다 과세"] = ("선물만 F1", curve_tax(f1, cap, carry=carry))
            for name, (base, v) in R.items():
                m = v["뒤"] / cap
                rows[f"{cn} · 이월 {carry}년 · {name}"] = dict(앞=pre[base], 뒤=float(m), 깎인연=float(cagr(pre[base]) - cagr(m)), 세금몫=float(v["낸세금"] / (cap * (pre[base] - 1))), 해={str(y): x for y, x in v.get("해", {}).items()})
            print(f"[{cn} · 손실 이월 {carry}년] " + " | ".join(f"{name} {pre[base]:.1f} → {rows[f'{cn} · 이월 {carry}년 · {name}']['뒤']:.1f}배(연 −{rows[f'{cn} · 이월 {carry}년 · {name}']['깎인연'] * 100:.1f}%p · 세금 {rows[f'{cn} · 이월 {carry}년 · {name}']['세금몫'] * 100:.0f}%)" for name, (base, v) in R.items()), flush=True)
    out["rows"] = rows
    # 해마다(10,000 USDT · 현행법): 숏 없는 봇의 실현 손익과 세금
    v = run(P, 1e4, False, carry=0)
    ys = v["해시작"]
    print("숏 없는 봇 · 10,000 USDT · 이월 없음 — 해마다 실현 손익(해 처음 평가액 대비) · 세금: " + " · ".join(f"{y} {g / ys[y] * 100:+.0f}% · {t:,.0f}" for y, (g, t) in v["해"].items()))
    out["해마다"] = {str(y): dict(실현=g, 세금=t, 해처음=float(ys[y])) for y, (g, t) in v["해"].items()}
    drag = rows["10,000 USDT · 이월 0년 · 숏 없는 봇"]["깎인연"]
    below = rows["10,000 USDT · 이월 0년 · 숏 없는 봇"]["뒤"] < rows["10,000 USDT · 이월 0년 · 사서 들고 있기(끝에 한 번)"]["뒤"]
    read = ("세금이 거래 비용보다 큰 손잡이" if drag > 0.03 else "세금이 깎는 크기는 거래 비용(현물 10bp) 안쪽") + (" · 세금 뒤에는 숏 없는 봇이 사서 들고 있기보다 낮다" if below else " · 세금 뒤에도 숏 없는 봇이 사서 들고 있기보다 높다")
    print(f"읽기(10,000 USDT · 현행법): 숏 없는 봇의 연 수익 −{drag * 100:.2f}%p → {read}")
    out.update(읽기=read, 깎인연=float(drag))
    (C.OUT / "loop114.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
