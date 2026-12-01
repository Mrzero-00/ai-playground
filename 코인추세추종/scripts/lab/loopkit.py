"""수익화 탐색 루프(LOOP.md)의 공용 틀. 실전 B1 을 바뀐 날에만 거래하는 꼴로 재고(short_tp · short_2h 와 같은 셈), 회차마다 선택지를 더한다.
- sim(): 현물 e + 하락장이면 쉬는 (1 − e) 를 1배 숏. 숏은 무기한 1시간봉으로 고정 손절(sl) · 익절(tp) · 추적 손절(trail) · 본전 지키기(be)를 본다. 갚은 뒤에는 다음 하루 판단 때 다시.
- evaluate(): 전체 · 찾는 기간(2020-01 ~ 2023-12) · 확인 기간(2024-01 ~ 2026-11-22) · 해마다.
코인마다 따로(BTC · ETH 반반으로 시작), USDT, 실제 펀딩. 주문 · 장부와 무관한 계산만 한다.
"""
import numpy as np
import pandas as pd

import short_tp as T

START, END, COSTS, LIQ = T.START, T.END, T.COSTS, T.LIQ
SPANS = {"전체": (START, END), "찾는 기간": (START, "2023-12-31"), "확인 기간": ("2024-01-01", END)}
load = T.load


def sim(pack, fc, sc, basis="나", sl=None, tp=None, trail=None, be=None):
    """sl 진입가 +sl 에 손절 · tp 진입가 −tp 에 익절 · trail 가장 낮았던 값에서 +trail 되오르면 정리 · be 이익이 be 를 넘은 뒤에는 진입가에 정리(본전).
    같은 1시간봉에서는 정리(손절 쪽)를 먼저 본다. 추적 · 본전의 기준 저가는 그 봉을 본 뒤에 고친다."""
    d, ho, hh, hl, lo, hi = pack
    F, S, e, g, fund, shi = (d[k].to_numpy() for k in ("close", "s_close", "ens", "g", "fund", "s_high"))
    i0 = int(np.searchsorted(d.index, pd.Timestamp(START))) - 1
    cash, sq, hq, entry, lowm, e_last, m_last = 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
    eq, cnt, liqs = [1.0], dict(익절=0, 손절=0, 추적=0, 본전=0, 신호정리=0, 청산=0, 숏인날=0), []
    for i in range(i0, len(d) - 1):
        E = cash + sq * S[i] + hq * (entry - F[i])
        want = (1 - e[i]) if g[i] < 0 else 0.0
        if e[i] != e_last or want != m_last or (hq == 0 and want > 0):
            diff = e[i] * E - sq * S[i]
            if abs(diff) > 1e-12:
                cash -= diff + sc * abs(diff)
                sq = e[i] * E / S[i]
            N, cur = want * E, hq * F[i]
            if N == 0:
                if hq > 0:
                    cash += hq * (entry - F[i]) - fc * cur
                    hq, cnt["신호정리"] = 0.0, cnt["신호정리"] + 1
            elif hq == 0:
                hq, entry, lowm = N / F[i], F[i], F[i]
                cash -= fc * N
            elif N < cur - 1e-12:
                cash += hq * (entry - F[i]) - fc * (cur + N)
                hq, entry, lowm = N / F[i], F[i], F[i]
            elif N > cur + 1e-12:
                add = (N - cur) / F[i]
                entry = (entry * hq + F[i] * add) / (hq + add)
                hq += add
                cash -= fc * (N - cur)
                lowm = min(lowm, F[i])
            e_last, m_last = e[i], want
        j = i + 1
        if hq > 0:
            for k in range(lo[j], hi[j]):
                stop, why = None, None
                if sl:
                    stop, why = entry * (1 + sl), "손절"
                if trail and (stop is None or lowm * (1 + trail) < stop):
                    stop, why = lowm * (1 + trail), "추적"
                if be and lowm <= entry * (1 - be) and (stop is None or entry < stop):
                    stop, why = entry, "본전"
                px = None
                if stop is not None and hh[k] >= stop:
                    px = max(ho[k], stop)
                elif hh[k] >= entry * LIQ and (basis == "가" or shi[j] >= entry * LIQ):
                    px, why = entry * LIQ, "청산"
                elif tp and hl[k] <= entry * (1 - tp):
                    px, why = min(ho[k], entry * (1 - tp)), "익절"
                if px is not None:
                    cash += hq * (entry - px) - (fc * hq * px if why != "청산" else 0.0)
                    cnt[why] += 1
                    if why == "청산":
                        liqs.append(str(d.index[j].date()))
                    hq, m_last = 0.0, 0.0
                    break
                lowm = min(lowm, hl[k])
        if hq > 0:
            cash += hq * F[j] * fund[j]
            cnt["숏인날"] += 1
        eq.append(cash + sq * S[j] + hq * (entry - F[j]))
    return pd.Series(eq, index=d.index[i0:]), cnt, liqs


def stats(eq):
    r = eq.pct_change().iloc[1:].fillna(0.0)
    yrs = (eq.index[-1] - eq.index[0]).days / 365
    return {"배": float(eq.iloc[-1] / eq.iloc[0]), "연복리": float((eq.iloc[-1] / eq.iloc[0]) ** (1 / yrs) - 1), "샤프": float(r.mean() / r.std() * np.sqrt(365)) if r.std() > 0 else 0.0,
            "MDD": float((eq / eq.cummax() - 1).min())}


def evaluate(port):
    """묶음 평가액 곡선 → 전체 · 찾는 기간 · 확인 기간 · 해마다."""
    out = {n: stats(port[(port.index >= pd.Timestamp(a) - pd.Timedelta(days=1)) & (port.index <= b)]) for n, (a, b) in SPANS.items()}
    ends = {y: float(port[port.index.year == y].iloc[-1]) for y in range(2020, 2027)}
    out["해"] = {str(y): ends[y] / (ends[y - 1] if y > 2020 else float(port.iloc[0])) - 1 for y in ends}
    return out


def run(P, cost="기본", basis="나", **kw):
    """두 코인 반반 묶음. (평가, 횟수 합, 청산 날짜, 코인마다 마지막 평가액)."""
    fc, sc = COSTS[cost]
    res = {s: sim(p, fc, sc, basis, **kw) for s, p in P.items()}
    port = sum(r[0] for r in res.values()) / len(res)
    cnt = {k: int(sum(r[1][k] for r in res.values())) for k in next(iter(res.values()))[1]}
    return evaluate(port), cnt, {s: r[2] for s, r in res.items() if r[2]}, {s: float(r[0].iloc[-1]) for s, r in res.items()}
