"""선물만 틀(LOOP.md '방향' 의 F 틀). 코인마다 부호 있는 무기한 포지션 하나를 목표 배수 x × 평가액으로 들고, x 가 바뀐 날에만 거래한다.
격리 마진 · 실제 펀딩 · 무기한 1시간봉 경로로 청산과 손절을 본다. 주문 · 장부와 무관한 계산만 한다.
"""
import numpy as np
import pandas as pd

import common as C
import loopkit as K

MM = 0.005  # 유지증거금률(어림)


def load():
    """loopkit 꾸러미 + 현물 저가(s_low — 롱 청산을 (나) 기준으로 볼 때 쓴다)."""
    P = K.load()
    for sym, p in P.items():
        sp = pd.read_csv(C.ML / f"spot_{sym}.csv", parse_dates=["date"], index_col="date")
        p[0]["s_low"] = sp.low.astype(float).reindex(p[0].index)
    return P


def target(d, L=1.0, S=1.0):
    """지금 봇의 판단을 순 포지션으로: x = L × e − S × (1 − e) × 하락장."""
    e = d.ens.fillna(0.0).to_numpy()
    return L * e - S * np.where(d.g.to_numpy() < 0, 1 - e, 0.0)


def simf(pack, x, fc, basis="나", start=K.START, sl_long=None, sl_short=None, reopen=False, trail_long=None, fund_long=None, roll=None, lot=None):
    """x 날마다의 목표 배수(일봉 색인과 같은 길이, 부호 있음). fc 선물 편도 비용.
    |x| ≤ 1 이면 1배 격리(증거금 = 포지션 금액), |x| > 1 이면 몫 전부가 증거금 — 진입가에서 1/배수 − MM 불리하면 청산.
    sl_long · sl_short 진입가에서 그만큼 불리하면 손절(다음 하루 판단 때 다시). 청산 · 손절 뒤에는 다음 판단 때 남은 돈으로 다시 잡는다.
    trail_long 롱 진입 뒤 가장 높았던 값에서 그만큼 내리면 손절(높은 값은 그 봉을 본 뒤에 고친다).
    fund_long 롱일 때 펀딩 대신 쓰는 하루 보유 비용(분기물로 든다고 볼 때 — 그날 무기한 수익 − 분기물 수익). roll 그날 롱이면 갈아타는 비용 2 × fc 를 내는 날(참 · 거짓 배열).
    lot 실전의 주문 단위: (몫의 처음 USDT, 수량 단위, 최소 수량, 최소 금액). 포지션이 바뀌는 날 목표 수량을 단위로 내리고 최소에 못 미치면 0.
    reopen 같은 방향으로 줄일 때 다 갚고 다시 잡는 것으로 수수료를 센다(실전 봇의 숏 · loopkit.sim 과 같은 셈 — 계산기 확인용).
    (평가액 곡선, 횟수, 청산 날짜)."""
    d, ho, hh, hl, lo, hi = pack
    F, fund, shi, slo = (d[k].to_numpy() for k in ("close", "fund", "s_high", "s_low"))
    i0 = int(np.searchsorted(d.index, pd.Timestamp(start))) - 1
    cash, q, entry, x_last, liqp, highm = 1.0, 0.0, 0.0, 0.0, 0.0, 0.0
    eq, liqs = [1.0], []
    cnt = dict(거래=0, 청산=0, 손절=0, 롱인날=0, 숏인날=0, 펀딩=0.0, 회전=0.0, 배수합=0.0, 날=0)
    for i in range(i0, len(d) - 1):
        E = cash + q * (F[i] - entry)
        if x[i] != x_last:
            qn = x[i] * E / F[i] if E > 0 else 0.0
            if lot is not None:
                u = np.floor(abs(qn) * lot[0] / lot[1] + 1e-9) * lot[1]
                if u < lot[2] or u * F[i] < lot[3]:
                    u = 0.0
                qn = np.sign(qn) * u / lot[0]
            moved = abs(q) + abs(qn) if (reopen and q * qn > 0 and abs(qn) < abs(q) - 1e-15) else abs(qn - q)
            cash = E - fc * moved * F[i]
            cnt["거래"] += 1
            cnt["회전"] += abs(qn - q) * F[i] / E if E > 0 else 0.0
            q, entry, x_last, highm = qn, F[i], x[i], F[i]
            lev = max(1.0, abs(x[i]))
            liqp = entry * (1 - np.sign(q) * (1 / lev - MM)) if q else 0.0
        j = i + 1
        if q != 0:
            for k in range(lo[j], hi[j]):
                px, why = None, None
                if q > 0:
                    low = hl[k] if basis == "가" else max(hl[k], slo[j])
                    stop = entry * (1 - sl_long) if sl_long else None
                    if trail_long and (stop is None or highm * (1 - trail_long) > stop):
                        stop = highm * (1 - trail_long)
                    if stop is not None and stop > liqp and low <= stop:
                        px, why = min(ho[k], stop), "손절"
                    elif low <= liqp:
                        px, why = liqp, "청산"
                    else:
                        highm = max(highm, hh[k] if basis == "가" else min(hh[k], shi[j]))
                else:
                    top = hh[k] if basis == "가" else min(hh[k], shi[j])
                    stop = entry * (1 + sl_short) if sl_short else None
                    if stop is not None and stop < liqp and top >= stop:
                        px, why = max(min(ho[k], top), stop), "손절"
                    elif top >= liqp:
                        px, why = liqp, "청산"
                if px is not None:
                    cash += q * (px - entry) - (fc * abs(q) * px if why == "손절" else 0.0)
                    cnt[why] += 1
                    if why == "청산":
                        liqs.append(str(d.index[j].date()))
                    q, x_last = 0.0, 0.0
                    break
        Ej = cash + q * (F[j] - entry)
        if q != 0:
            f = q * F[j] * (fund_long[j] if (fund_long is not None and q > 0) else fund[j])  # 롱은 양수 펀딩을 내고 숏은 받는다
            if roll is not None and q > 0 and roll[j]:
                f += 2 * fc * q * F[j]
            cash -= f
            cnt["펀딩"] += f / Ej if Ej > 0 else 0.0
            cnt["롱인날" if q > 0 else "숏인날"] += 1
            cnt["배수합"] += abs(q) * F[j] / Ej if Ej > 0 else 0.0
        cnt["날"] += 1
        if x_last != 0 and Ej > 0:
            cnt["목표날"] = cnt.get("목표날", 0) + 1
            cnt["크기비합"] = cnt.get("크기비합", 0.0) + abs(q) * F[j] / (abs(x_last) * Ej)
            cnt["빈날"] = cnt.get("빈날", 0) + (1 if q == 0 else 0)
        eq.append(cash + q * (F[j] - entry))
    return pd.Series(eq, index=d.index[i0:]), cnt, liqs


def runf(P, xs, cost="기본", basis="나", **kw):
    """두 코인 반반 묶음. xs 코인 → 목표 배수 배열. (평가, 덧붙임, 청산 날짜)."""
    fc = K.COSTS[cost][0]
    res = {s: simf(p, xs[s], fc, basis, **kw) for s, p in P.items()}
    port = sum(r[0] for r in res.values()) / len(res)
    ev = K.evaluate(port)
    yrs = (port.index[-1] - port.index[0]).days / 365
    n = sum(r[1]["날"] for r in res.values())
    extra = dict(청산=sum(r[1]["청산"] for r in res.values()), 손절=sum(r[1]["손절"] for r in res.values()),
                 펀딩연=float(np.mean([r[1]["펀딩"] for r in res.values()]) / yrs), 회전연=float(np.mean([r[1]["회전"] for r in res.values()]) / yrs),
                 평균배수=float(sum(r[1]["배수합"] for r in res.values()) / n), 롱인날=float(sum(r[1]["롱인날"] for r in res.values()) / n),
                 숏인날=float(sum(r[1]["숏인날"] for r in res.values()) / n),
                 칼마=float(ev["전체"]["연복리"] / abs(ev["전체"]["MDD"])) if ev["전체"]["MDD"] else 0.0,
                 한해손실=float((port.pct_change(365).dropna() < 0).mean()), 코인=dict((s, float(r[0].iloc[-1])) for s, r in res.items()))
    return ev, extra, {s: r[2] for s, r in res.items() if r[2]}
