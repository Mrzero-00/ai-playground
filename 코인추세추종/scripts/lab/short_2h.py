"""숏 다리만 2시간마다 확인 (RESEARCH.md 같은 이름, 2026-12-01 등록). short_tp.py 의 틀에 '갚은 뒤 다시 잡는 때' 만 바꾼다.
현물은 하루 한 번(00:00 UTC). 숏은 익절 · 손절 주문 + 02 · 04 · … · 22시 UTC 확인에서 다시 잡는다.
cad: D 다음 하루 판단 때 · H1 일봉 신호 그대로 2시간마다 · H2 그 시각 가격으로 장을 다시 계산 · H3 익절 뒤 2시간마다 · 손절 뒤 다음 하루 판단까지 쉼.
사용법: python3 scripts/lab/short_2h.py   → data/lab/short_2h.json
"""
import json
import math
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import short_tp as T

START, END, PERIODS, COSTS, LIQ = T.START, T.END, T.PERIODS, T.COSTS, T.LIQ
ENTER, LEAVE, N = 1.0, 0.5, 30
CELLS = [("V0 기준 (B1, 익절 · 손절 없음)", None, None, "D"),
         ("A 익절 3% + 손절 5% · 다음 날 다시", 0.03, 0.05, "D"), ("A 익절 3% + 손절 5% · H1 2시간마다(일봉 신호)", 0.03, 0.05, "H1"),
         ("A 익절 3% + 손절 5% · H2 2시간마다(장 다시 계산)", 0.03, 0.05, "H2"), ("A 익절 3% + 손절 5% · H3 익절 뒤 2시간 · 손절 뒤 다음 날", 0.03, 0.05, "H3"),
         ("B 손절 5% 만 · 다음 날 다시", None, 0.05, "D"), ("B 손절 5% 만 · H1 2시간마다(일봉 신호)", None, 0.05, "H1"), ("B 손절 5% 만 · H2 2시간마다(장 다시 계산)", None, 0.05, "H2")]
BASE, REF = CELLS[0][0], CELLS[5][0]


def bear_now(lr, j, st, p):
    """일봉 로그종가 lr[: j] 에 지금 가격 p 를 j 일 종가처럼 붙여 판별기 (나)를 한 걸음. st = j−1 일의 상태 부호."""
    d = np.diff(np.r_[lr[j - N: j], math.log(p)])
    sd = d.std(ddof=1)
    if not sd > 0:
        return False
    v = (math.log(p) - lr[j - N]) / (sd * math.sqrt(N))
    if v >= ENTER:
        st = 1
    elif v <= -ENTER:
        st = -1
    elif (st == 1 and v < LEAVE) or (st == -1 and v > -LEAVE):
        st = 0
    return st == -1


def sim(pack, tp, sl, cad, fc, sc, basis, step=2):
    """step = 장중 확인 간격(시간). short_sl.py 가 4 로 부른다."""
    d, ho, hh, hl, lo, hi = pack
    F, S, e, g, fund, shi = (d[k].to_numpy() for k in ("close", "s_close", "ens", "g", "fund", "s_high"))
    lr = np.log(F)
    i0 = int(np.searchsorted(d.index, pd.Timestamp(START))) - 1
    cash, sq, hq, entry, e_last, m_last, wait = 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, False
    eq, cnt, liqs = [1.0], dict(익절=0, 손절=0, 신호정리=0, 청산=0, 숏인날=0, 장중진입=0), []
    for i in range(i0, len(d) - 1):
        E = cash + sq * S[i] + hq * (entry - F[i])
        bear, wait = g[i] < 0, False
        want = (1 - e[i]) if bear else 0.0
        if e[i] != e_last or want != m_last or (hq == 0 and want > 0) or (hq > 0 and want == 0):  # 장중에 먼저 잡았는데 하루 판단이 하락장이 아니면 여기서 갚는다
            diff = e[i] * E - sq * S[i]
            if abs(diff) > 1e-12:
                cash -= diff + sc * abs(diff)
                sq = e[i] * E / S[i]
            Nn, cur = want * E, hq * F[i]
            if Nn == 0:
                if hq > 0:
                    cash += hq * (entry - F[i]) - fc * cur
                    hq, cnt["신호정리"] = 0.0, cnt["신호정리"] + 1
            elif hq == 0:
                hq, entry = Nn / F[i], F[i]
                cash -= fc * Nn
            elif Nn < cur - 1e-12:
                cash += hq * (entry - F[i]) - fc * (cur + Nn)
                hq, entry = Nn / F[i], F[i]
            elif Nn > cur + 1e-12:
                add = (Nn - cur) / F[i]
                entry = (entry * hq + F[i] * add) / (hq + add)
                hq += add
                cash -= fc * (Nn - cur)
            e_last, m_last = e[i], want
        j = i + 1
        frac, st = 1 - e[i], int(np.sign(g[i]))
        for n, k in enumerate(range(lo[j], hi[j])):
            if hq == 0 and cad != "D" and n > 0 and n % step == 0 and frac > 0 and not wait:  # 장중 확인: 잡기만
                if (bear if cad in ("H1", "H3") else bear_now(lr, j, st, ho[k])):
                    Ek = cash + sq * S[i]  # 현물은 전날 종가로 어림(숏 크기만 정한다)
                    hq, entry = frac * Ek / ho[k], ho[k]
                    cash -= fc * frac * Ek
                    m_last, cnt["장중진입"] = frac, cnt["장중진입"] + 1
            if hq > 0:
                px = None
                if sl and hh[k] >= entry * (1 + sl):
                    px, why = max(ho[k], entry * (1 + sl)), "손절"
                elif hh[k] >= entry * LIQ and (basis == "가" or shi[j] >= entry * LIQ):
                    px, why = entry * LIQ, "청산"
                elif tp and hl[k] <= entry * (1 - tp):
                    px, why = min(ho[k], entry * (1 - tp)), "익절"
                if px is not None:
                    cash += hq * (entry - px) - (fc * hq * px if why != "청산" else 0.0)
                    cnt[why] += 1
                    if why == "청산":
                        liqs.append(str(d.index[j].date()))
                    wait = cad == "H3" and why != "익절"
                    hq, m_last = 0.0, 0.0
        if hq > 0:
            cash += hq * F[j] * fund[j]
            cnt["숏인날"] += 1
        eq.append(cash + sq * S[j] + hq * (entry - F[j]))
    return pd.Series(eq, index=d.index[i0:]), cnt, liqs


def main():
    P = T.load()
    rows = {}
    for name, tp, sl, cad in CELLS:
        row = rows.setdefault(name, {})
        for cn, (fc, sc) in COSTS.items():
            for basis in ("가", "나"):
                res = {s: sim(p, tp, sl, cad, fc, sc, basis) for s, p in P.items()}
                port = sum(r[0] for r in res.values()) / len(res)
                ends = {y: float(port[port.index.year == y].iloc[-1]) for y in range(2020, 2027)}
                row.setdefault(cn, {})[basis] = dict(
                    T.stats(port), 기간={pn: T.stats(port[(port.index >= pd.Timestamp(a) - pd.Timedelta(days=1)) & (port.index <= b)]) for pn, (a, b) in PERIODS.items()},
                    해={str(y): ends[y] / (ends[y - 1] if y > 2020 else 1.0) - 1 for y in ends}, 코인={s: float(r[0].iloc[-1]) for s, r in res.items()},
                    횟수={k: int(sum(r[1][k] for r in res.values())) for k in ("익절", "손절", "신호정리", "청산", "장중진입")},
                    숏인날={s: r[1]["숏인날"] / (len(r[0]) - 1) for s, r in res.items()}, 청산날짜={s: r[2] for s, r in res.items() if r[2]})
    b = rows[BASE]
    for name, r in rows.items():
        if name == BASE:
            continue
        crit = {"1 샤프 · MDD (두 기간)": all(r["기본"]["나"]["기간"][p]["샤프"] > b["기본"]["나"]["기간"][p]["샤프"] and r["기본"]["나"]["기간"][p]["MDD"] >= b["기본"]["나"]["기간"][p]["MDD"] - 0.05 for p in PERIODS),
                "2 견고성 비용": all(r["견고성"]["나"]["기간"][p]["샤프"] > b["견고성"]["나"]["기간"][p]["샤프"] for p in PERIODS),
                "3 마지막 평가액 ≥ V0": r["기본"]["나"]["배"] >= b["기본"]["나"]["배"]}
        r["판정"], r["통과"] = crit, all(crit.values())
        r["B 다음 날 다시보다 나음"] = bool(r["기본"]["나"]["배"] > rows[REF]["기본"]["나"]["배"] and r["기본"]["나"]["샤프"] > rows[REF]["기본"]["나"]["샤프"])
    (C.OUT / "short_2h.json").write_text(json.dumps({"made": datetime.now().isoformat(timespec="seconds"), "기간": [START, END], "rows": rows}, ensure_ascii=False, indent=1))
    print(f"== {START} → {END} · USDT · 기본 비용 · 청산 기준 (나) | (가)")
    for name, r in rows.items():
        a, k, h = r["기본"]["나"], r["기본"]["가"], r["견고성"]["나"]
        p1, p2 = a["기간"]["2020~2021"], a["기간"]["2022~2026"]
        print(f"   {name:40s} {a['배']:6.1f}배 연 {a['연복리'] * 100:+5.1f}% 샤프 {a['샤프']:.2f} MDD {a['MDD'] * 100:4.0f}% | 앞 {p1['샤프']:.2f}/{p1['MDD'] * 100:.0f}% 뒤 {p2['샤프']:.2f}/{p2['MDD'] * 100:.0f}% 뒤연 {p2['연복리'] * 100:+.1f}%"
              f" | 견고성 {h['배']:5.1f}배 {h['샤프']:.2f} (앞 {h['기간']['2020~2021']['샤프']:.2f} 뒤 {h['기간']['2022~2026']['샤프']:.2f}) | (가) {k['배']:5.1f}배 청산 {k['청산날짜'] or '-'}"
              f" | 익절 {a['횟수']['익절']} 손절 {a['횟수']['손절']} 신호 {a['횟수']['신호정리']} 장중 진입 {a['횟수']['장중진입']} · 숏인 날 BTC {a['숏인날']['BTC'] * 100:.0f}% ETH {a['숏인날']['ETH'] * 100:.0f}% · BTC {a['코인']['BTC']:.1f}배 ETH {a['코인']['ETH']:.1f}배"
              f" | {'기준' if name == BASE else ('통과' if r['통과'] else '기각 ' + ''.join('O' if v else 'X' for v in r['판정'].values()))}")
    print("== 해마다 수익 (기본 비용, (나))")
    for name, r in rows.items():
        print(f"   {name:40s} " + " ".join(f"{v * 100:+6.0f}%" for v in r["기본"]["나"]["해"].values()))


if __name__ == "__main__":
    main()
