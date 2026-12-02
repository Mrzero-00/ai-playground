"""LOOP.md 87회차: USDT 마진 지갑의 다중 자산 모드로 '코인 담보 + 쉬는 몫만 숏' — 구조의 셈.
사용법: python3 scripts/lab/loop87.py   → data/lab/loop87.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop79 as L79
import loopkit as K

HAIR, MM = 0.95, 0.005


def multi(pack, x, fc, start=K.START, neg_rate=0.0, sweep=None):
    """코인 B 개를 담보로 두고 USDT 무기한을 q = B − x × 평가액 ÷ 값 만큼 숏(음수면 롱). 손익 · 펀딩 · 수수료는 USDT 잔고 U 에.
    q 를 '평가액 × (1 − x)' 로 잡으면 U 가 쌓일수록 순 노출이 목표에서 벗어난다(첫 실행의 잘못 — 계산기 확인에서 드러남). 순 노출 = B − q = x × 평가액 ÷ 값.
    → (평가액 곡선, 덧붙임, 청산 날짜)"""
    d = pack[0]
    F, S, fund, shi = (d[k].to_numpy() for k in ("close", "s_close", "fund", "s_high"))
    i0 = int(np.searchsorted(d.index, pd.Timestamp(start))) - 1
    B, q, U, x_last = 1.0 / S[i0], 0.0, 0.0, None
    eq, liqs = [1.0], []
    cnt = dict(펀딩=0.0, 수수료=0.0, 이자=0.0, 음수날=0, 가장깊은음수=0.0, 날=0, 롱인날=0, 가장큰양수=0.0)
    for i in range(i0, len(d) - 1):
        swept = False
        if sweep is not None and U != 0 and d.index[i].day == 1:      # 달 첫날: USDT 잔고를 코인으로 바꿔 0 으로(현물 환전 비용 sweep)
            B += (U - sweep * abs(U)) / S[i]
            U, swept = 0.0, True
        E = B * S[i] + U
        if E > 0 and (x_last is None or x[i] != x_last or swept):
            qn = B - x[i] * E / F[i]
            fee = fc * abs(qn - q) * F[i]
            U -= fee
            cnt["수수료"] += fee / E
            q, x_last = qn, x[i]
        j = i + 1
        if q != 0:
            if q * F[i] > B * S[i] * 1.0001:           # 순 숏: 그날 현물 고가에서
                H = shi[j]
                if HAIR * B * H + U - q * (H - F[i]) <= MM * q * H:
                    liqs.append(str(d.index[j].date()))
                    eq += [0.0] * (len(d) - 1 - i)
                    break
            U -= q * (F[j] - F[i])
            f = q * F[j] * fund[j]                     # 숏은 펀딩이 + 면 받는다
            U += f
            cnt["펀딩"] += f / (B * S[j] + U) if B * S[j] + U > 0 else 0.0
        if U < 0:
            it = -U * neg_rate / 365
            U -= it
            cnt["이자"] += it / (B * S[j] + U) if B * S[j] + U > 0 else 0.0
            cnt["음수날"] += 1
            cnt["가장깊은음수"] = min(cnt["가장깊은음수"], U / (B * S[j] + U))
        cnt["날"] += 1
        cnt["롱인날"] += q < -1e-12
        cnt["가장큰양수"] = max(cnt["가장큰양수"], U / (B * S[j] + U) if B * S[j] + U > 0 else 0.0)
        eq.append(B * S[j] + U)
    return pd.Series(eq, index=d.index[i0:]), cnt, liqs


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    e = {s: pk[0].ens.fillna(0.0).to_numpy() for s, pk in P.items()}
    # 계산기 확인: 비용 · 펀딩 0 이고 선물 값 = 현물 값이면 비용 0 의 현물 봇
    for s, pk in P.items():
        d2 = pk[0].copy()
        d2["close"], d2["fund"] = d2.s_close, 0.0
        a = multi((d2,) + pk[1:], e[s], 0.0)[0]
        b = K.sim(pk, 0.0, 0.0, short_t=np.zeros(len(pk[0])))[0]
        print(f"계산기 확인 {s}: 다중 자산 꼴(비용 · 펀딩 0, 같은 값) {a.iloc[-1]:.4f}배 대 비용 0 의 현물 봇 {b.iloc[-1]:.4f}배 → {(a.iloc[-1] / b.iloc[-1] - 1) * 100:+.3f}%")

    def rows(cost, start=K.START, neg=0.0):
        fc, sc = K.COSTS[cost]
        R = {}
        R["(i) 현물 봇"] = {s: K.sim(pk, fc, sc, start=start, short_t=np.zeros(len(pk[0]))) for s, pk in P.items()}
        R["(ii) USDT 마진 롱만"] = {s: FK.simf(pk, e[s], fc, start=start) for s, pk in P.items()}
        R["(iii′) 다중 자산 꼴"] = {s: multi(pk, e[s], fc, start, neg) for s, pk in P.items()}
        R["(iv) 지금 봇 V0"] = {s: K.sim(pk, fc, sc, start=start) for s, pk in P.items()}
        R["(v) USDT 마진 F1"] = {s: FK.simf(pk, FK.target(pk[0]), fc, start=start) for s, pk in P.items()}
        R["(vi′) 다중 자산 꼴 + 숏"] = {s: multi(pk, FK.target(pk[0]), fc, start, neg) for s, pk in P.items()}
        return R

    base, hard = rows("기본"), rows("견고성")
    yrs = None
    for name, res in base.items():
        port = sum(r[0] for r in res.values()) / len(res)
        hport = sum(r[0] for r in hard[name].values()) / len(res)
        yrs = yrs or (port.index[-1] - port.index[0]).days / 365
        ev, hv = K.evaluate(port), K.evaluate(hport)
        liq = {s: r[2] for s, r in res.items() if r[2]}
        ex = ""
        if "다중" in name:
            c = {s: r[1] for s, r in res.items()}
            ex = " | 받은 펀딩(연) " + " · ".join(f"{s} {c[s]['펀딩'] / yrs * 100:+.1f}%" for s in c) + " · 음수 잔고인 날 " + " · ".join(f"{s} {c[s]['음수날'] / c[s]['날'] * 100:.0f}%" for s in c) + " · 가장 깊은 음수(평가액 대비) " + " · ".join(f"{s} {c[s]['가장깊은음수'] * 100:.0f}%" for s in c) + " · 가장 큰 양수 " + " · ".join(f"{s} {c[s]['가장큰양수'] * 100:.0f}%" for s in c) + " · 무기한 롱을 든 날 " + " · ".join(f"{s} {c[s]['롱인날'] / c[s]['날'] * 100:.0f}%" for s in c)
            out["rows"][name + " 덧붙임"] = c
        print(f"{name:20s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}% | 견고성: 전체 {hv['전체']['배']:5.1f}배 · 확인 {hv['확인 기간']['샤프']:.2f} | 청산 {liq or '없음'} | 해 " + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()) + ex, flush=True)
        out["rows"][name] = dict(기본={sp: {k: ev[sp][k] for k in ("배", "샤프", "MDD")} for sp in ("전체", "찾는 기간", "확인 기간")}, 견고성확인샤프=hv["확인 기간"]["샤프"], 견고성전체=hv["전체"]["배"], 청산=liq, 해=ev["해"])
    # 음수 잔고 이자 연 10%
    neg = rows("기본", neg=0.10)
    for name in ("(iii′) 다중 자산 꼴", "(vi′) 다중 자산 꼴 + 숏"):
        port = sum(r[0] for r in neg[name].values()) / 2
        ev = K.evaluate(port)
        c = {s: r[1] for s, r in neg[name].items()}
        print(f"{name} · 음수 잔고 이자 연 10% | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} · 확인 {ev['확인 기간']['샤프']:.2f} | 낸 이자(연) " + " · ".join(f"{s} {c[s]['이자'] / yrs * 100:.2f}%" for s in c))
        out["rows"][name + " 이자10"] = dict(전체=ev["전체"]["배"], 샤프=ev["전체"]["샤프"], 확인샤프=ev["확인 기간"]["샤프"])
    # 진단: 달마다 USDT 잔고를 코인으로 바꿔 0 으로(잔고가 쌓여 생기는 캐리를 뺀 꼴)
    sc = K.COSTS["기본"][1]
    for name, tg in (("(iii″) 다중 자산 꼴 · 달마다 잔고 비움", lambda s, pk: e[s]), ("(vi″) 다중 자산 꼴 + 숏 · 달마다 잔고 비움", lambda s, pk: FK.target(pk[0]))):
        res = {s: multi(pk, tg(s, pk), K.COSTS["기본"][0], sweep=sc) for s, pk in P.items()}
        ev = K.evaluate(sum(r[0] for r in res.values()) / 2)
        c = {s: r[1] for s, r in res.items()}
        print(f"{name} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} | 받은 펀딩(연) " + " · ".join(f"{s} {c[s]['펀딩'] / yrs * 100:+.1f}%" for s in c) + " · 가장 깊은 음수 " + " · ".join(f"{s} {c[s]['가장깊은음수'] * 100:.0f}%" for s in c) + " | 해 " + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()))
        out["rows"][name] = dict(전체=ev["전체"]["배"], 샤프=ev["전체"]["샤프"], MDD=ev["전체"]["MDD"], 찾는샤프=ev["찾는 기간"]["샤프"], 확인샤프=ev["확인 기간"]["샤프"], 확인배=ev["확인 기간"]["배"])
    # 2020-09 ~ 창: 코인 마진 꼴과 나란히
    S0 = L79.S0
    FR = {s: L79.coinm_frame(s, pk[0]) for s, pk in P.items()}
    fc = K.COSTS["기본"][0]
    cm = sum(L79.coinm(FR[s], e[s], fc)[0] for s in P) / 2
    ma = sum(multi(pk, e[s], fc, S0)[0] for s, pk in P.items()) / 2
    cm6 = sum(L79.coinm(FR[s], FK.target(pk[0]), fc)[0] for s, pk in P.items()) / 2
    ma6 = sum(multi(pk, FK.target(pk[0]), fc, S0)[0] for s, pk in P.items()) / 2
    f = lambda eq: L79.spans(eq)
    print(f"2020-09 ~ : 숏 없이 — 코인 마진 꼴 {f(cm)['전체']['배']:.2f}배 {f(cm)['전체']['샤프']:.2f} · 다중 자산 꼴 {f(ma)['전체']['배']:.2f}배 {f(ma)['전체']['샤프']:.2f} | 숏과 함께 — 코인 마진 {f(cm6)['전체']['배']:.1f}배 {f(cm6)['전체']['샤프']:.2f} · 다중 자산 {f(ma6)['전체']['배']:.1f}배 {f(ma6)['전체']['샤프']:.2f}")
    out["2020-09"] = dict(코인마진=f(cm)["전체"], 다중자산=f(ma)["전체"], 코인마진숏=f(cm6)["전체"], 다중자산숏=f(ma6)["전체"])
    r = out["rows"]
    i, ii, iii, v, vi = r["(i) 현물 봇"], r["(ii) USDT 마진 롱만"], r["(iii′) 다중 자산 꼴"], r["(v) USDT 마진 F1"], r["(vi′) 다중 자산 꼴 + 숏"]
    c1 = iii["기본"]["전체"]["배"] >= 0.95 * i["기본"]["전체"]["배"] and iii["기본"]["확인 기간"]["샤프"] >= i["기본"]["확인 기간"]["샤프"] - 0.05
    better = lambda a, b: a["기본"]["전체"]["배"] > b["기본"]["전체"]["배"] and a["기본"]["확인 기간"]["샤프"] > b["기본"]["확인 기간"]["샤프"] and a["견고성확인샤프"] > b["견고성확인샤프"] and not a["청산"]
    c2 = better(iii, ii) and better(vi, v)
    c3 = r["(iii′) 다중 자산 꼴 이자10"]["전체"] >= 0.95 * i["기본"]["전체"]["배"]
    print(f"판정: ① 현물 봇을 따라잡는다 {c1} · ② 선물만 가운데 낫다 {c2} · ③ 음수 잔고 이자 10% 에서도 {c3}")
    out["판정"] = dict(따라잡는다=bool(c1), 선물만가운데=bool(c2), 이자에도=bool(c3))
    (C.OUT / "loop87.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
