"""단타 기법 조사 2차 — 아직 안 본 것들 (RESEARCH.md 같은 이름, 2026-12-01 등록). 틀은 scalp_all.py 와 같다.
봉마다(5분 · 15분 · 1시간 · 4시간): N1 EMA 9/21 · N2 MACD · N3 슈퍼트렌드 · N4 스토캐스틱 · N5 VWAP 추세 · N6 VWAP 밴드 되돌림 · N7 피벗 편향 · N8 피벗 되돌림 · N9 BTC/ETH 비율 되돌림.
하루 단위(1분봉): N10 시가 범위 돌파 · N11 장중 모멘텀 · N12 시간대 효과. 봇: N13 그리드.
사용법: python3 scripts/lab/scalp_more.py   → data/lab/scalp_more.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
from scalp_all import COSTS, SYMS, YEARS, bench, state

TFS = {"5분": "5min", "15분": "15min", "1시간": "1h", "4시간": "4h"}
BAR = ["N1 EMA 9/21", "N2 MACD", "N3 슈퍼트렌드", "N4 스토캐스틱", "N5 VWAP 추세", "N6 VWAP 밴드 되돌림", "N7 피벗 편향", "N8 피벗 되돌림"]
BIG = np.iinfo(np.int64).max


def load(sym):
    d = pd.read_csv(C.ML / f"spot1m_{sym}.csv", parse_dates=["time"], index_col="time")[["open", "high", "low", "close", "volume"]]
    return d[~d.index.duplicated()].sort_index().astype(float)


def bars(m, rule):
    return m.resample(rule, label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()


def evaluate(idx, ret, pv):
    """scalp_all.evaluate 와 같은 셈: 봉 t 종가 포지션으로 t+1 수익, 비용 = 편도 × 바뀐 양."""
    pv = np.nan_to_num(np.asarray(pv, float))
    gross = np.r_[0.0, pv[:-1]] * ret
    turn = np.abs(np.r_[pv[0], np.diff(pv)])
    yrs = (idx[-1] - idx[0]).days / 365
    out = {"거래(연)": float(turn.sum() / 2 / yrs), "손익분기 편도": float(gross.sum() / turn.sum()) if turn.sum() > 0 else None,
           "거래당 비용 전": float(gross.sum() / (turn.sum() / 2)) if turn.sum() > 0 else None}
    year = idx.year.to_numpy()
    for cn, cost in COSTS.items():
        lg = np.log1p(np.maximum(gross - cost * turn, -0.999999))
        out[cn] = {"연 수익": float(np.exp(lg.sum() / yrs) - 1), "해마다": {str(y): float(np.exp(lg[year == y].sum()) - 1) for y in YEARS}}
        if cn == "0.05%":
            eq = np.exp(np.cumsum(lg))
            out["MDD 0.05%"] = float((eq / np.maximum.accumulate(eq) - 1).min())
    return out


def judge(r):
    a = r["0.05%"]
    return bool(a["연 수익"] > 0 and sum(v > 0 for v in a["해마다"].values()) >= 4)


def rets(c):
    c = np.asarray(c, float)
    return np.r_[0.0, c[1:] / c[:-1] - 1]


def supertrend(b, n=10, k=3.0):
    h, l, c = b.high.to_numpy(), b.low.to_numpy(), b.close.to_numpy()
    pc = np.r_[c[0], c[:-1]]
    atr = pd.Series(np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc)))).ewm(alpha=1 / n, adjust=False).mean().to_numpy()
    ub, lb = ((h + l) / 2 + k * atr).tolist(), ((h + l) / 2 - k * atr).tolist()
    cl, d = c.tolist(), [1.0] * len(c)
    fu, fl = ub[0], lb[0]
    for i in range(1, len(cl)):
        fu = ub[i] if (ub[i] < fu or cl[i - 1] > fu) else fu
        fl = lb[i] if (lb[i] > fl or cl[i - 1] < fl) else fl
        d[i] = (-1.0 if cl[i] < fl else 1.0) if d[i - 1] > 0 else (1.0 if cl[i] > fu else -1.0)
    return pd.Series(d, index=b.index)


def day_levels(m):
    """1분봉에서: 그날 VWAP · 거래량 가중 표준편차(누적), 전날 고 · 저 · 종으로 피벗."""
    day = m.index.normalize()
    tp = (m.high + m.low + m.close) / 3
    cv, cpv, cpv2 = m.volume.groupby(day).cumsum(), (tp * m.volume).groupby(day).cumsum(), (tp * tp * m.volume).groupby(day).cumsum()
    vwap = cpv / cv
    sd = np.sqrt((cpv2 / cv - vwap ** 2).clip(lower=0))
    d = m.groupby(day).agg(high=("high", "max"), low=("low", "min"), close=("close", "last")).shift()
    p = (d.high + d.low + d.close) / 3
    return vwap, sd, pd.DataFrame({"P": p, "R1": 2 * p - d.low, "S1": 2 * p - d.high})


def positions(b, name, ls, lv):
    c, h, l = b.close, b.high, b.low
    sgn = lambda x: (np.sign(x) if ls else (x > 0).astype(float)).fillna(0.0)
    if name == "N1 EMA 9/21":
        return sgn(c.ewm(span=9, adjust=False).mean() - c.ewm(span=21, adjust=False).mean())
    if name == "N2 MACD":
        macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
        return sgn(macd - macd.ewm(span=9, adjust=False).mean())
    if name == "N3 슈퍼트렌드":
        d = supertrend(b)
        return d if ls else (d > 0).astype(float)
    if name == "N4 스토캐스틱":
        ll, hh = l.rolling(14).min(), h.rolling(14).max()
        k = (100 * (c - ll) / (hh - ll)).rolling(3).mean()
        up20, dn80 = (k > 20) & (k.shift() <= 20), (k < 80) & (k.shift() >= 80)
        p = state(up20, dn80)
        return p - state(dn80, up20) if ls else p
    vwap, sd, piv = lv
    day = pd.Series(b.index.normalize(), index=b.index)
    last = (day != day.shift(-1))
    vw, s = vwap.resample(b.index.freq or pd.infer_freq(b.index[:10])).last().reindex(b.index), sd.resample(b.index.freq or pd.infer_freq(b.index[:10])).last().reindex(b.index)
    if name == "N5 VWAP 추세":
        return sgn(c - vw)
    if name == "N6 VWAP 밴드 되돌림":
        p = state((c < vw - 2 * s) & ~last, (c >= vw) | last)
        return p - state((c > vw + 2 * s) & ~last, (c <= vw) | last) if ls else p
    P, R1, S1 = (piv[x].reindex(day.to_numpy()).set_axis(b.index) for x in ("P", "R1", "S1"))
    if name == "N7 피벗 편향":
        return sgn(c - P)
    if name == "N8 피벗 되돌림":
        p = state((c <= S1) & ~last, (c >= P) | last)
        return p - state((c >= R1) & ~last, (c <= P) | last) if ls else p
    raise ValueError(name)


def sessions(m):
    """(이름, 세션 번호, 세션 안 분, 세션 안인가, 세션 길이) — UTC 하루 · 뉴욕 09:30 ~ 16:00(평일)."""
    idx = m.index
    utc = ("UTC", pd.factorize(idx.normalize())[0], (idx.hour * 60 + idx.minute).to_numpy(), np.ones(len(idx), bool), 1440)
    ny = idx.tz_localize("UTC").tz_convert("America/New_York")
    lm = np.asarray(ny.hour * 60 + ny.minute)
    ok = (lm >= 570) & (lm < 960) & np.asarray(ny.dayofweek < 5)
    return [utc, ("뉴욕", pd.factorize(ny.normalize())[0], lm - 570, ok, 390)]


def orb(m, sess, mins, ok, W, ls):
    c, h, l = m.close.to_numpy(), m.high.to_numpy(), m.low.to_numpy()
    key = np.where(ok, sess, -1)
    inw = ok & (mins < W)
    S = pd.Series
    orh = S(np.where(inw, h, np.nan)).groupby(key).transform("max").to_numpy()
    orl = S(np.where(inw, l, np.nan)).groupby(key).transform("min").to_numpy()
    after, pos = ok & (mins >= W), np.arange(len(c))
    fu = S(np.where(after & (c > orh), pos, BIG)).groupby(key).transform("min").to_numpy()
    fd = S(np.where(after & (c < orl), pos, BIG)).groupby(key).transform("min").to_numpy()
    p = np.where((fu < fd) & (pos >= fu) & (pos < fd), 1.0, np.where(ls & (fd < fu) & (pos >= fd) & (pos < fu), -1.0, 0.0))
    last = S(pos).groupby(key).transform("max").to_numpy() == pos
    p[last | ~ok] = 0.0
    return p


def idm(m, sess, mins, ok, L, ls):
    key = np.where(ok, sess, -1)
    S = pd.Series
    o0 = S(np.where(ok & (mins == 0), m.open.to_numpy(), np.nan)).groupby(key).transform("max").to_numpy()
    c29 = S(np.where(ok & (mins == 29), m.close.to_numpy(), np.nan)).groupby(key).transform("max").to_numpy()
    sig = np.nan_to_num(np.sign(c29 / o0 - 1))
    hold = ok & (mins >= L - 31) & (mins <= L - 2)
    return np.where(hold, sig if ls else (sig > 0).astype(float), 0.0)


def grid(m, g, stop, N=20):
    """현물 그리드. 날마다 (평가액, 그날 체결 금액 ÷ 전날 평가액), 판 횟수, 다 들고 마감한 날 비율, 손절 횟수."""
    h, l, c = m.high.tolist(), m.low.tolist(), m.close.tolist()
    day = m.index.normalize()
    ends = set(np.flatnonzero(day[1:] != day[:-1]).tolist() + [len(c) - 1])
    cash, base, lot, j = 1.0, c[0], 1.0 / N, 0
    units = [0.0] * (N + 2)
    buy, sell, cutl = base * (1 - g), 0.0, base * (1 - g * (N + 1))
    eqs, turns, turn, prev, sells, full, stops = [], [], 0.0, 1.0, 0, 0, 0
    for i in range(len(c)):
        lo, hi = l[i], h[i]
        if j < N and lo <= buy:
            while j < N and lo <= base * (1 - g * (j + 1)):
                j += 1
                units[j] = lot / (base * (1 - g * j))
                cash -= lot
                turn += lot
            buy, sell = base * (1 - g * (j + 1)), base * (1 - g * (j - 1))
        elif j > 0 and hi >= sell:
            while j > 0 and hi >= base * (1 - g * (j - 1)):
                v = units[j] * base * (1 - g * (j - 1))
                cash += v
                turn += v
                j -= 1
                sells += 1
            buy, sell = base * (1 - g * (j + 1)), base * (1 - g * (j - 1))
        if stop and j == N and lo <= cutl:
            v = sum(units[1:N + 1]) * cutl
            cash += v
            turn += v
            j, base, lot, stops = 0, cutl, cash / N, stops + 1
            buy, sell, cutl = base * (1 - g), 0.0, base * (1 - g * (N + 1))
        if j == 0 and c[i] >= base * (1 + g):
            base, lot = c[i], cash / N
            buy, sell, cutl = base * (1 - g), 0.0, base * (1 - g * (N + 1))
        if i in ends:
            eq = cash + sum(units[1:j + 1]) * c[i]
            eqs.append(eq)
            turns.append(turn / prev)
            prev, turn = eq, 0.0
            full += j == N
    idx = pd.DatetimeIndex(sorted(set(day)))
    eq, tf = np.array(eqs), np.array(turns)
    gross = np.r_[eq[0] - 1, eq[1:] / eq[:-1] - 1]
    yrs = (idx[-1] - idx[0]).days / 365
    out = {"거래(연)": sells / yrs, "손익분기 편도": float(gross.sum() / tf.sum()) if tf.sum() > 0 else None, "거래당 비용 전": float(gross.sum() / sells) if sells else None,
           "다 들고 마감한 날": full / len(eq), "손절": stops}
    year = idx.year.to_numpy()
    for cn, cost in COSTS.items():
        lg = np.log1p(np.maximum(gross - cost * tf, -0.999999))
        e = np.exp(np.cumsum(lg))
        out[cn] = {"연 수익": float(np.exp(lg.sum() / yrs) - 1), "해마다": {str(y): float(np.exp(lg[year == y].sum()) - 1) for y in YEARS}, "MDD": float((e / np.maximum.accumulate(e) - 1).min())}
    out["MDD 0.05%"] = out["0.05%"]["MDD"]
    return out


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}, "bench": {}}
    rows, B = out["rows"], {}

    def put(key, r):
        r["통과"] = judge(r)
        rows[key] = r

    for s in SYMS:
        m = load(s)
        out["bench"][s] = bench(m)
        lv = day_levels(m)
        for tn, rule in TFS.items():
            b = bars(m, rule)
            b.index.freq = None
            B[(s, tn)] = b.close
            r = rets(b.close)
            for name in BAR:
                for ls in (False, True):
                    put(f"{s} · {tn} · {name} · {'롱숏' if ls else '롱만'}", evaluate(b.index, r, positions(b, name, ls, lv)))
            print(datetime.now().strftime("%H:%M:%S"), s, tn, "끝", flush=True)
        r1 = rets(m.close)
        for sn, sess, mins, ok, L in sessions(m):
            for W in (5, 15, 30, 60):
                for ls in (False, True):
                    put(f"{s} · 하루 · N10 시가 범위 돌파 {sn} {W}분 · {'롱숏' if ls else '롱만'}", evaluate(m.index, r1, orb(m, sess, mins, ok, W, ls)))
            for ls in (False, True):
                put(f"{s} · 하루 · N11 장중 모멘텀 {sn} · {'롱숏' if ls else '롱만'}", evaluate(m.index, r1, idm(m, sess, mins, ok, L, ls)))
        hr = m.index.hour.to_numpy()
        for nm, hs in (("21 ~ 23시", (21, 22)), ("22 ~ 24시", (22, 23))):
            hold = np.isin(hr, hs)
            put(f"{s} · 하루 · N12 시간대 {nm} UTC · 롱만", evaluate(m.index, r1, np.r_[hold[1:], False].astype(float)))
        print(datetime.now().strftime("%H:%M:%S"), s, "하루 단위 끝", flush=True)
        for g in (0.005, 0.01, 0.02):
            for stop in (False, True):
                put(f"{s} · 봇 · N13 그리드 {g * 100:g}% {'손절' if stop else '손절 없음'} · 롱만", grid(m, g, stop))
        print(datetime.now().strftime("%H:%M:%S"), s, "그리드 끝", flush=True)
    for tn in TFS:  # N9: 두 코인 한 묶음
        cb, ce = B[("BTC", tn)].align(B[("ETH", tn)], join="inner")
        ratio = np.log(cb / ce)
        z = (ratio - ratio.rolling(20).mean()) / ratio.rolling(20).std()
        p = state(z < -2, z >= 0) - state(z > 2, z <= 0)
        put(f"BTC+ETH · {tn} · N9 비율 되돌림 · 롱숏", evaluate(cb.index, (rets(cb) - rets(ce)) / 2, p))
    (C.OUT / "scalp_more.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))

    def cell(r):
        return f"{r['0']['연 수익'] * 100:+5.0f}/{r['0.05%']['연 수익'] * 100:+5.0f}{'★' if r['통과'] else ' '}"

    print(f"== 칸 {len(rows)}개 · 비용 전 연 수익 + {sum(r['0']['연 수익'] > 0 for r in rows.values())} · 손익분기 > 0.05% {sum((r['손익분기 편도'] or 0) > 0.0005 for r in rows.values())}"
          f" · 0.05% 연 수익 + {sum(r['0.05%']['연 수익'] > 0 for r in rows.values())} · 통과 {sum(r['통과'] for r in rows.values())}")
    print("== 봉마다 보는 것: 연 수익 비용 전 / 0.05% (★ 통과) — BTC | ETH, 열은 5분 · 15분 · 1시간 · 4시간")
    for name in BAR:
        for mode in ("롱만", "롱숏"):
            print(f"   {name:14s} {mode} | " + " ".join(cell(rows[f'BTC · {tn} · {name} · {mode}']) for tn in TFS) + " | " + " ".join(cell(rows[f'ETH · {tn} · {name} · {mode}']) for tn in TFS))
    print("   N9 비율 되돌림 롱숏 (BTC+ETH) | " + " ".join(cell(rows[f'BTC+ETH · {tn} · N9 비율 되돌림 · 롱숏']) for tn in TFS))
    print("== 하루 단위 · 봇: 손익분기 편도 · 거래당 비용 전 · 연 거래 · 연 수익 비용 전 / 0.05% / 0.10% · MDD(0.05%) · 0.05% 해마다")
    for k, r in rows.items():
        if " · 하루 · " in k or " · 봇 · " in k:
            extra = f" · 다 들고 마감 {r['다 들고 마감한 날'] * 100:.0f}% 손절 {r['손절']}" if "손절" in r else ""
            print(f"   {k:44s} {(r['손익분기 편도'] or 0) * 100:7.3f}% · {(r['거래당 비용 전'] or 0) * 100:6.3f}% · {r['거래(연)']:6.0f}회 · {r['0']['연 수익'] * 100:+5.0f}% / {r['0.05%']['연 수익'] * 100:+5.0f}% / {r['0.10%']['연 수익'] * 100:+5.0f}%"
                  f" · {r['MDD 0.05%'] * 100:4.0f}% · " + " ".join(f"{v * 100:+.0f}" for v in r["0.05%"]["해마다"].values()) + extra + (" ★" if r["통과"] else ""))
    print("== 손익분기가 가장 높은 칸 15개")
    for k, r in sorted(rows.items(), key=lambda kv: -(kv[1]["손익분기 편도"] or -1))[:15]:
        print(f"   {k:44s} {r['손익분기 편도'] * 100:6.3f}% · {r['거래(연)']:6.0f}회 · {r['0']['연 수익'] * 100:+5.0f}% / {r['0.05%']['연 수익'] * 100:+5.0f}% / {r['0.10%']['연 수익'] * 100:+5.0f}% · MDD {r['MDD 0.05%'] * 100:.0f}% · "
              + " ".join(f"{v * 100:+.0f}" for v in r["0.05%"]["해마다"].values()) + (" ★" if r["통과"] else ""))
    win = [k for k, r in rows.items() if r["통과"]]
    both = {}
    for k in win:
        both.setdefault(k.split(" · ", 1)[1], []).append(k.split(" · ", 1)[0])
    print("== 통과한 칸:", win or "없음")
    print("== 두 코인 모두 통과:", [k for k, v in both.items() if len(v) == 2 or v == ["BTC+ETH"]] or "없음")
    for s, b in out["bench"].items():
        print(f"== 비교 {s}: 일봉 봇 연 {b['일봉 봇 연 수익'] * 100:+.0f}% · 보유 연 {b['보유 연 수익'] * 100:+.0f}% · 봇 해마다 " + " ".join(f"{v * 100:+.0f}" for v in b["봇 해마다"].values()))


if __name__ == "__main__":
    main()
