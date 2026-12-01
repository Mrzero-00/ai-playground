"""수익화 탐색 루프(LOOP.md)의 공용 틀. 실전 B1 을 바뀐 날에만 거래하는 꼴로 재고(short_tp · short_2h 와 같은 셈), 회차마다 선택지를 더한다.
- sim(): 현물 e + 하락장이면 쉬는 (1 − e) 를 1배 숏. 숏은 무기한 1시간봉으로 고정 손절(sl) · 익절(tp) · 추적 손절(trail) · 본전 지키기(be)를 본다. 갚은 뒤에는 다음 하루 판단 때 다시.
- evaluate(): 전체 · 찾는 기간(2020-01 ~ 2023-12) · 확인 기간(2024-01 ~ 2026-11-22) · 해마다.
코인마다 따로(BTC · ETH 반반으로 시작), USDT, 실제 펀딩. 주문 · 장부와 무관한 계산만 한다.
"""
import numpy as np
import pandas as pd

import common as C
import short_tp as T
from indicators import sma
from regime3 import hyst, ztrail

START, END, COSTS, LIQ = T.START, T.END, T.COSTS, T.LIQ
SPANS = {"전체": (START, END), "찾는 기간": (START, "2023-12-31"), "확인 기간": ("2024-01-01", END)}


def add_atr(d, n=20):
    pc = d.close.shift()
    d["atr"] = np.maximum(d.high - d.low, np.maximum((d.high - pc).abs(), (d.low - pc).abs())).rolling(n).mean()
    return d


def load():
    """BTC · ETH 꾸러미(무기한 일봉 · 1시간봉 · 실제 펀딩) + ATR(20일)."""
    P = T.load()
    for pack in P.values():
        add_atr(pack[0])
    return P


def intraday_pack(d, m):
    """일봉 표 d 에 장중 봉 m(open · high · low, 시각 색인)을 붙인 꾸러미."""
    days = m.index.normalize()
    d.attrs["mod"] = np.asarray(m.index.hour * 60 + m.index.minute)  # 장중 봉마다 하루 안의 분(upd 에 쓴다)
    return (d, m.open.tolist(), m.high.tolist(), m.low.tolist(), np.searchsorted(days, d.index, "left"), np.searchsorted(days, d.index, "right"))


def spot1m(sym):
    """현물 1분봉(2022 ~). `spot1m_<코인>_2020.csv`(2020 ~ 2021, fetch_1m_range.py)가 있으면 앞에 붙인다."""
    files = [f for f in (C.ML / f"spot1m_{sym}_2020.csv", C.ML / f"spot1m_{sym}.csv") if f.exists()]
    m = pd.concat([pd.read_csv(f, parse_dates=["time"], index_col="time")[["open", "high", "low"]] for f in files]).astype(float)
    m = m[~m.index.duplicated()].sort_index()
    return m[m.index < pd.Timestamp(END) + pd.Timedelta(days=1)]


def spot_pack(sym, rule="1h"):
    """현물만으로 만든 꾸러미(알트용 어림): 현물 일봉이 선물을 대신하고 펀딩은 0. 장중 봉은 현물 1분봉을 rule 로 묶는다(2022-01 부터)."""
    sp = pd.read_csv(C.ML / f"spot_{sym}.csv", parse_dates=["date"], index_col="date")[["open", "high", "low", "close"]].astype(float)
    sp = sp[sp.index <= END]
    d = sp.copy()
    d["s_close"], d["s_high"], d["fund"] = sp.close, sp.high, 0.0
    d["ens"] = sum((sp.close > sma(sp.close, n)).astype(float) for n in (20, 50, 100, 200)) / 4
    d["g"] = hyst(ztrail(sp.close, 30))
    m = spot1m(sym)
    if rule:
        m = m.resample(rule).agg({"open": "first", "high": "max", "low": "min"}).dropna()
    return intraday_pack(add_atr(d), m)


def sim(pack, fc, sc, basis="나", sl=None, tp=None, trail=None, be=None, trail_atr=None, start=START, spot_t=None, short_t=None, short_px=None, short_fund=None, force=None, band=None, incr=False, upd=None, poll=False, entry_ok=None, lot=None, reenter=None):
    """sl 진입가 +sl 에 손절 · tp 진입가 −tp 에 익절 · trail 가장 낮았던 값에서 +trail 되오르면 정리 · be 이익이 be 를 넘은 뒤에는 진입가에 정리(본전).
    trail_atr 추적 폭을 ATR(20일) × trail_atr 로(마지막 하루 판단 때 값). start 그날 새로 시작.
    short_px · short_fund 숏을 잡는 물건의 값 지수와 하루 펀딩(다른 코인 · 바스켓). 주면 장중 경로가 없어 손절 · 청산은 보지 않는다.
    upd 추적 손절의 저가 기준을 고치는 시각(하루 안의 분, 예 (0, 240, 480, 720)). 없으면 봉마다. poll 이면 걸어 둔 주문 없이 그 시각의 값으로만 되오름을 본다. 꾸러미에 분 정보가 있어야 한다(intraday_pack).
    lot 실전의 주문 단위: (몫의 처음 USDT, 선물 수량 단위, 선물 최소 수량, 선물 최소 명목, 현물 최소 명목, 숏 여유 BUF). 숏 수량을 단위로 내리고 최소에 못 미치면 잡지 않는다(live_binance.rebalance 와 같은 셈).
    reenter 손절 · 추적으로 갚은 뒤 다시 잡는 시각(하루 안의 분). 주면 다음 하루 판단을 기다리지 않고 그 시각의 값에 다시 잡는다(신호가 그대로일 때). 꾸러미에 분 정보가 있어야 한다.
    entry_ok 숏이 없을 때 새로 잡아도 되는 날(참 · 거짓 배열). 든 숏에는 영향이 없다.
    force 그날에도 목표 비중으로 되돌리는 날(참 · 거짓 배열) · band 현물 비중이 목표에서 이만큼 벗어나면 되돌림 · incr 바뀐 날에도 바뀐 만큼만 거래(벌어진 것은 두기).
    spot_t · short_t 날마다의 현물 · 숏 목표 비중(일봉 색인과 같은 길이). 없으면 지금 봇(현물 e, 하락장이면 숏 1 − e).
    청산 기준 (나)에서는 손절 · 추적 · 본전 주문도 그날 현물 고가를 넘는 선물 체결가(순간 급등)로는 발동하지 않는다고 본다(2회차에서 고침).
    같은 1시간봉에서는 정리(손절 쪽)를 먼저 본다. 추적 · 본전의 기준 저가는 그 봉을 본 뒤에 고친다."""
    d, ho, hh, hl, lo, hi = pack
    F, S, e, g, fund, shi = (d[k].to_numpy() for k in ("close", "s_close", "ens", "g", "fund", "s_high"))
    atr = d["atr"].to_numpy() if trail_atr else None
    intraday = short_px is None
    slots = np.searchsorted(np.asarray(upd), d.attrs["mod"], "right").tolist() if upd is not None else None
    if short_px is not None:
        F, fund = np.asarray(short_px, float), np.asarray(short_fund, float)
    i0 = int(np.searchsorted(d.index, pd.Timestamp(start))) - 1
    cash, sq, hq, entry, lowm, e_last, m_last = 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
    eq, cnt, liqs = [1.0], dict(익절=0, 손절=0, 추적=0, 본전=0, 신호정리=0, 청산=0, 숏인날=0, 숏목표날=0, 크기비합=0.0), []
    lot_block, hold_off = False, False
    mods = d.attrs["mod"].tolist() if reenter is not None else None
    for i in range(i0, len(d) - 1):
        E = cash + sq * S[i] + hq * (entry - F[i])
        es = e[i] if spot_t is None else spot_t[i]
        want = ((1 - e[i]) if g[i] < 0 else 0.0) if short_t is None else short_t[i]
        if entry_ok is not None and hq == 0 and want > 0 and not entry_ok[i]:
            want = 0.0
        changed = es != e_last or want != m_last
        if changed:
            lot_block, hold_off = False, False
        base = changed or (hq == 0 and want > 0 and not lot_block and not hold_off)
        forced = (force is not None and force[i]) or (band is not None and E > 0 and abs(sq * S[i] / E - es) > band)
        if forced and not base:  # 신호는 그대로인데 비중만 되돌리는 날: 현물은 목표로, 숏은 차이만큼만
            diff = es * E - sq * S[i]
            if abs(diff) > 1e-12:
                cash -= diff + sc * abs(diff)
                sq = es * E / S[i]
            N, cur = want * E, hq * F[i]
            if hq > 0 and N > cur + 1e-12:
                add = (N - cur) / F[i]
                entry = (entry * hq + F[i] * add) / (hq + add)
                hq += add
                cash -= fc * (N - cur)
            elif hq > 0 and 0 < N < cur - 1e-12:
                part = (cur - N) / cur
                cash += part * hq * (entry - F[i]) - fc * (cur - N)
                hq *= 1 - part
        if base:
            if incr:
                tv = sq * S[i] + (es - e_last) * E if es > e_last else (sq * S[i] * es / e_last if e_last > 0 else 0.0)
            else:
                tv = es * E
            diff = tv - sq * S[i]
            if abs(diff) > 1e-12 and not (lot and abs(diff) * lot[0] < lot[4]):
                cash -= diff + sc * abs(diff)
                sq = tv / S[i]
            N, cur = want * E, hq * F[i]
            if lot and N > 0:  # 수량을 단위로 내리고 최소에 못 미치면 0
                qr = int(N * lot[0] / (F[i] * (1 + lot[5])) / lot[1] + 1e-9) * lot[1]
                if qr < lot[2] or qr * F[i] < lot[3]:
                    qr = 0.0
                N = qr / lot[0] * F[i]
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
            elif N > cur + 1e-12 and not (lot and ((N - cur) / F[i] * lot[0] < lot[2] or (N - cur) * lot[0] < lot[3])):
                add = (N - cur) / F[i]
                entry = (entry * hq + F[i] * add) / (hq + add)
                hq += add
                cash -= fc * (N - cur)
                lowm = min(lowm, F[i])
            if lot and want > 0 and hq == 0:
                lot_block = True  # 못 잡았다: 신호가 바뀔 때까지 다시 시도하지 않는다
            e_last, m_last = es, want
        j = i + 1
        if (hq > 0 or hold_off) and intraday:
            last_slot = None
            for k in range(lo[j], hi[j]):
                if hq == 0:  # 갚은 뒤 다시 잡을 시각을 기다린다
                    if hold_off and want > 0 and (mods[k - 1] if k > lo[j] else -1) < reenter <= mods[k]:
                        En = cash + sq * S[i]
                        hq, entry, lowm = want * En / ho[k], ho[k], ho[k]
                        cash -= fc * want * En
                        hold_off = False
                    else:
                        continue
                stop, why = None, None
                if slots is not None and slots[k] != last_slot:  # 저가 기준을 고치는 시각(그 분의 시가로 본다)
                    last_slot = slots[k]
                    if poll and trail and ho[k] >= lowm * (1 + trail):
                        cash += hq * (entry - ho[k]) - fc * hq * ho[k]
                        cnt["추적"] += 1
                        hq, m_last = 0.0, 0.0
                        break
                    lowm = min(lowm, ho[k])
                if sl:
                    stop, why = entry * (1 + sl), "손절"
                if trail and not poll and (stop is None or lowm * (1 + trail) < stop):
                    stop, why = lowm * (1 + trail), "추적"
                if trail_atr and atr[i] > 0 and (stop is None or lowm + trail_atr * atr[i] < stop):
                    stop, why = lowm + trail_atr * atr[i], "추적"
                if be and lowm <= entry * (1 - be) and (stop is None or entry < stop):
                    stop, why = entry, "본전"
                px = None
                top = hh[k] if basis == "가" else min(hh[k], shi[j])  # (나): 정리 주문도 마크 가격(그날 현물 고가 안)으로 발동한다고 본다
                if stop is not None and top >= stop:
                    px = max(min(ho[k], top), stop)
                elif hh[k] >= entry * LIQ and (basis == "가" or shi[j] >= entry * LIQ):
                    px, why = entry * LIQ, "청산"
                elif tp and hl[k] <= entry * (1 - tp):
                    px, why = min(ho[k], entry * (1 - tp)), "익절"
                if px is not None:
                    cash += hq * (entry - px) - (fc * hq * px if why != "청산" else 0.0)
                    cnt[why] += 1
                    if why == "청산":
                        liqs.append(str(d.index[j].date()))
                    hq = 0.0
                    if reenter is None:
                        m_last = 0.0
                        break
                    hold_off = True
                    continue
                if slots is None:
                    lowm = min(lowm, hl[k])
        if want > 0:
            cnt["숏목표날"] += 1
            Ej = cash + sq * S[j] + hq * (entry - F[j])
            cnt["크기비합"] += hq * F[j] / (want * Ej) if Ej > 0 else 0.0
        if hq > 0:
            cash += hq * F[j] * fund[j]
            cnt["숏인날"] += 1
        eq.append(cash + sq * S[j] + hq * (entry - F[j]))
    return pd.Series(eq, index=d.index[i0:]), cnt, liqs


def box_targets(d, n=20, k=2.0, side="양쪽"):
    """횡보(g = 0)일 때 쉬는 돈 (1 − e) 로 박스권: 종가 < n일 평균 − k·σ 면 롱(현물 비중 1), > 평균 + k·σ 면 숏, 평균선에서 정리. (현물 목표, 숏 목표)."""
    c, e, g = d.close.to_numpy(), d.ens.fillna(0.0).to_numpy(), d.g.to_numpy()
    m, sd = d.close.rolling(n).mean().to_numpy(), d.close.rolling(n).std().to_numpy()
    spot, short, pos = e.copy(), (1 - e) * (g < 0), 0
    for i in range(len(c)):
        if g[i] != 0 or np.isnan(sd[i]):
            pos = 0
            continue
        if (pos == 1 and c[i] >= m[i]) or (pos == -1 and c[i] <= m[i]):
            pos = 0
        if pos == 0:
            pos = 1 if (c[i] < m[i] - k * sd[i] and side != "숏만") else (-1 if (c[i] > m[i] + k * sd[i] and side != "롱만") else 0)
        if pos == 1:
            spot[i] = 1.0
        elif pos == -1:
            short[i] = 1 - e[i]
    return spot, short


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
