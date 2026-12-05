# -*- coding: utf-8 -*-
"""지금 봇(V0 + BTC 추세 거르개)의 판단을 '실행할 때마다 그 시각 값으로' 다시 하면 어떻게 되나 — 읽기만 하는 계산.

돌리기 전에 정한 것(결과를 보고 바꾸지 않는다)
- 기간 2020-01-01 ~ 2026-11-22(평소 틀), USDT, BTC · ETH 반반(몫 사이는 되돌리지 않는다), 실제 펀딩.
- 줄:
  D      하루 한 번(00:00 UTC = 09:00 KST 마감 일봉) — 지금 봇. 평소 틀(loopkit.sim)의 값과 맞는지 먼저 본다.
  A      4시간마다(00 · 04 · 08 · 12 · 16 · 20시 UTC) 현물 비중 · 장 · 숏을 모두 다시 판단.
  A현물  현물 비중만 4시간마다(장은 하루 한 번).
  A숏    장 · 숏만 4시간마다(현물 비중은 하루 한 번).
  H12    12시간마다(00 · 12시 UTC) 모두.
  L      실전 일정 그대로: 00시 UTC(= 09:07 KST, 마감 일봉으로) + 03 · 07 · 11 · 15 · 19 · 23시 UTC(= 12 · 16 · 20 · 00 · 04 · 08시 KST, 지금 값으로).
         시각은 사용자가 정한 것이다(2026-12-05). A 의 결과를 본 뒤에 더한 줄이라 '고르지 않은 줄' 이 아니다 — 실전에 넣는 꼴의 값을 적으려고 잰다.
- '그 시각 값으로 다시 판단': 마감한 일봉들에 지금 값을 '오늘의 임시 종가' 로 붙여 같은 식을 쓴다.
  현물 비중 = 지금 현물 값이 위에 있는 이동평균(20 · 50 · 100 · 200일, 마지막 값이 지금 값) 수 ÷ 4.
  장 = 어제 마감까지의 상태에서 지금 값의 30일 z 로 한 걸음(|z| ≥ 1 로 들어가 |z| < 0.5 로 나온다). 값(30 · 1 · 0.5)은 그대로.
  ETH 현물 비중 = min(ETH, BTC) — 같은 시각의 값으로.
- 거래: 틀과 같다 — 현물 비중이나 숏 목표가 바뀐 때에만, 숏을 줄일 때는 다 갚고 다시 잡는다. 체결은 그 시각 값
  (00:00 은 일봉 종가, 그 밖은 현물 1분봉 · 무기한 1시간봉의 그 시각 시가). 격자는 1시간 — 판단은 줄마다 정한 시각에만 한다.
- 비용(편도, 선물 · 현물): 실제 0.05% · 0.10% / 기본 0.10% · 0.15% / 견고성 0.25% · 0.30%.
- 판정(기준 D, RESEARCH.md 의 앞 시험들과 같다): 찾는 기간(~2023-12) · 확인 기간(2024-01~) 모두 샤프 > D 이고 MDD 가 5%p 넘게
  나쁘지 않으며, 견고성 비용에서도 두 기간 샤프 > D, 마지막 평가액 ≥ D 이면 '바꿀 근거'.
사용법: python3 scripts/lab/fourhour_bot.py  → data/lab/fourhour_bot.json
"""
import json

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K

START, END, LIQ = K.START, K.END, K.LIQ
COSTS = {"실제": (0.0005, 0.001), "기본": (0.001, 0.0015), "견고성": (0.0025, 0.003)}
HOURS = tuple(range(1, 24))  # 1시간 격자(00시는 하루 걸음)
WHEN = {"D": (0,), "A": (0, 4, 8, 12, 16, 20), "A현물": (0, 4, 8, 12, 16, 20), "A숏": (0, 4, 8, 12, 16, 20), "H12": (0, 12), "L": (0, 3, 7, 11, 15, 19, 23)}
P = FK.load()


def steps(sym):
    """코인 하나의 걸음 표(1시간 격자): 시각 · 현물 값 S · 선물 값 F · 제 현물 비중 w · 장 상태 st(−1 · 0 · 1) · 하루 걸음인지 · 그 시각 펀딩 · 다음 1시간의 선물 고가."""
    d = P[sym][0]
    d = d[d.index <= END]
    sp = pd.read_csv(C.ML / f"spot_{sym}.csv", parse_dates=["date"], index_col="date").close.astype(float)
    ens = sum((sp > sp.rolling(n).mean()).astype(float) for n in (20, 50, 100, 200)) / 4
    assert np.allclose(ens.reindex(d.index).fillna(0).to_numpy()[200:], d.ens.fillna(0).to_numpy()[200:]), "현물 비중이 틀의 값과 다르다"
    part = {n: sp.rolling(n - 1).sum().reindex(d.index).to_numpy() for n in (20, 50, 100, 200)}  # 어제까지 n − 1 개의 합
    lr = np.log(d.close)
    d1 = lr.diff()
    s1, s2, lag = d1.rolling(29).sum().to_numpy(), (d1 ** 2).rolling(29).sum().to_numpy(), lr.shift(29).to_numpy()
    lrv, g = lr.to_numpy(), np.sign(d.g.to_numpy()).astype(int)
    h = pd.read_csv(C.ML / f"perp1h_{sym}.csv", parse_dates=["time"], index_col="time")[["open", "high"]].astype(float)
    h = h[~h.index.duplicated()].sort_index()
    m = pd.concat([pd.read_csv(f, usecols=["time", "open"], parse_dates=["time"], index_col="time") for f in (C.ML / f"spot1m_{sym}_2020.csv", C.ML / f"spot1m_{sym}.csv")]).open.astype(float)
    m = m[~m.index.duplicated()].sort_index()
    f = pd.read_csv(C.ML / f"funding_{sym}.csv")
    ft = pd.to_datetime(f.time, utc=True).dt.tz_localize(None).dt.round("h")
    fund = pd.Series(f.rate.astype(float).to_numpy(), index=ft).groupby(level=0).sum()
    hi4 = h.high  # 그 시각에 시작하는 1시간봉의 고가
    i0 = int(np.searchsorted(d.index, pd.Timestamp(START))) - 1
    F, S = d.close.to_numpy(), d.s_close.to_numpy()
    rows = []
    for i in range(i0, len(d)):
        t0 = d.index[i] + pd.Timedelta(days=1)
        rows.append((t0, S[i], F[i], d.ens.iloc[i], g[i], True, i))
        if i < len(d) - 1:
            rows += [(t0 + pd.Timedelta(hours=x), np.nan, np.nan, np.nan, 0, False, i) for x in HOURS]
    df = pd.DataFrame(rows, columns=["t", "S", "F", "w", "st", "daily", "i"]).set_index("t")
    intr = ~df.daily.to_numpy()
    df.loc[intr, "S"] = m.reindex(df.index[intr], method="ffill").to_numpy()
    df.loc[intr, "F"] = h.open.reindex(df.index[intr], method="ffill").to_numpy()
    w, st = df.w.to_numpy().copy(), df.st.to_numpy().copy()
    Sv, Fv, iv = df.S.to_numpy(), df.F.to_numpy(), df.i.to_numpy()
    for k in np.flatnonzero(intr):  # 지금 값을 오늘의 임시 종가로
        i = iv[k]
        w[k] = sum(Sv[k] > (part[n][i] + Sv[k]) / n for n in (20, 50, 100, 200)) / 4
        v = np.log(Fv[k]) - lrv[i]
        mean = (s1[i] + v) / 30
        sd = np.sqrt(max((s2[i] + v * v - 30 * mean * mean) / 29, 0.0))
        z = (np.log(Fv[k]) - lag[i]) / (sd * np.sqrt(30)) if sd > 0 else np.nan
        prev = g[i]
        if np.isnan(z):
            st[k] = 0
        elif z >= 1:
            st[k] = 1
        elif z <= -1:
            st[k] = -1
        elif (prev == 1 and z < 0.5) or (prev == -1 and z > -0.5):
            st[k] = 0
        else:
            st[k] = prev
    df["w"], df["st"] = w, st
    df["fund"] = fund.reindex(df.index).fillna(0.0).to_numpy()
    df["hi4"] = hi4.reindex(df.index).fillna(0.0).to_numpy()
    df["date"] = [d.index[i] for i in iv]
    shi = d.s_high.to_numpy()
    df["shi"] = [shi[min(i + 1, len(d) - 1)] for i in iv]  # 그 걸음 뒤 4시간이 든 날의 현물 고가
    return df


def sleeve(df, es, want, decide, fc, sc):
    """틀(loopkit.sim)의 바탕 셈을 4시간 격자로 옮긴 것. 평가액은 걸음마다(판단 전) 적는다."""
    S, F, fund, hi4, shi = (df[k].to_numpy() for k in ("S", "F", "fund", "hi4", "shi"))
    cash, sq, hq, entry, e_last, m_last = 1.0, 0.0, 0.0, 0.0, 0.0, 0.0
    eq = np.empty(len(df))
    c = dict(현물주문=0, 숏주문=0, 현물회전=0.0, 숏회전=0.0, 청산=0, 숏정리=0)
    for k in range(len(df)):
        if hq > 0 and fund[k]:
            cash += hq * F[k] * fund[k]
        E = cash + sq * S[k] + hq * (entry - F[k])
        eq[k] = E
        if decide[k] and k < len(df) - 1 and (es[k] != e_last or want[k] != m_last or (hq == 0 and want[k] > 0)):
            diff = es[k] * E - sq * S[k]
            if abs(diff) > 1e-12:
                cash -= diff + sc * abs(diff)
                sq = es[k] * E / S[k]
                c["현물주문"] += 1
                c["현물회전"] += abs(diff) / E
            N, cur = want[k] * E, hq * F[k]
            if N == 0:
                if hq > 0:
                    cash += hq * (entry - F[k]) - fc * cur
                    hq = 0.0
                    c["숏주문"], c["숏회전"], c["숏정리"] = c["숏주문"] + 1, c["숏회전"] + cur / E, c["숏정리"] + 1
            elif hq == 0:
                hq, entry = N / F[k], F[k]
                cash -= fc * N
                c["숏주문"], c["숏회전"] = c["숏주문"] + 1, c["숏회전"] + N / E
            elif N < cur - 1e-12:
                cash += hq * (entry - F[k]) - fc * (cur + N)
                hq, entry = N / F[k], F[k]
                c["숏주문"], c["숏회전"] = c["숏주문"] + 2, c["숏회전"] + (cur + N) / E
            elif N > cur + 1e-12:
                add = (N - cur) / F[k]
                entry = (entry * hq + F[k] * add) / (hq + add)
                hq += add
                cash -= fc * (N - cur)
                c["숏주문"], c["숏회전"] = c["숏주문"] + 1, c["숏회전"] + (N - cur) / E
            e_last, m_last = es[k], want[k]
        if hq > 0 and hi4[k] >= entry * LIQ and shi[k] >= entry * LIQ:
            cash += hq * (entry - entry * LIQ)
            hq, m_last = 0.0, 0.0
            c["청산"] += 1
    return eq, c


T = {s: steps(s) for s in P}
assert (T["BTC"].index == T["ETH"].index).all()
daily = T["BTC"].daily.to_numpy()
hour = T["BTC"].index.hour.to_numpy()
dates = pd.DatetimeIndex(T["BTC"].date[daily])


def carried(a):
    """하루 걸음의 값을 다음 하루 걸음까지 끌고 간다."""
    return pd.Series(np.where(daily, a, np.nan)).ffill().to_numpy()


def line(name, cost):
    fc, sc = COSTS[cost]
    w_now = {"BTC": T["BTC"].w.to_numpy(), "ETH": np.minimum(T["ETH"].w.to_numpy(), T["BTC"].w.to_numpy())}
    out = {}
    for s in P:
        w_day, st_now = carried(w_now[s]), T[s].st.to_numpy()
        st_day = carried(st_now)
        es = w_day if name == "A숏" else w_now[s]
        bear = (st_day if name == "A현물" else st_now) < 0
        decide = np.isin(hour, WHEN[name])
        out[s] = sleeve(T[s], es, (1 - es) * bear, decide, fc, sc)
    return out


def summary(res):
    port4 = sum(r[0] for r in res.values()) / len(res)
    port = pd.Series(port4[daily], index=dates)
    ev = K.evaluate(port)
    cnt = {k: sum(r[1][k] for r in res.values()) for k in next(iter(res.values()))[1]}
    yrs = (dates[-1] - dates[0]).days / 365
    return {"평가": ev, "장중MDD": float((port4 / np.maximum.accumulate(port4) - 1).min()), "몫": {s: float(r[0][-1]) for s, r in res.items()},
            "연현물주문": cnt["현물주문"] / yrs, "연숏주문": cnt["숏주문"] / yrs, "연현물회전": cnt["현물회전"] / yrs / len(res), "연숏회전": cnt["숏회전"] / yrs / len(res), "청산": cnt["청산"], "숏정리": cnt["숏정리"]}


# 틀의 값(같은 봇 · 기본 비용)
e = {s: pk[0].ens.fillna(0.0) for s, pk in P.items()}
wf = {"BTC": e["BTC"], "ETH": np.minimum(e["ETH"], e["BTC"].reindex(e["ETH"].index).fillna(0.0))}
frame = sum(K.sim(pk, 0.001, 0.0015, spot_t=wf[s].to_numpy(), short_t=((1 - wf[s]) * (pk[0].g < 0)).to_numpy())[0] for s, pk in P.items()) / 2
fs = K.stats(frame)
print(f"틀(loopkit.sim) 지금 봇 · 기본 비용: {fs['배']:.2f}배 · 샤프 {fs['샤프']:.2f} · MDD {fs['MDD'] * 100:.1f}%")

NAMES = ["D", "A", "L", "A현물", "A숏", "H12"]
R = {c: {n: summary(line(n, c)) for n in NAMES} for c in COSTS}
for c in COSTS:
    print(f"\n[{c} 비용 — 선물 {COSTS[c][0] * 100:.2f}% · 현물 {COSTS[c][1] * 100:.2f}%]")
    print(f"{'줄':<6}{'전체':>9}{'샤프':>7}{'MDD':>8}{'장중MDD':>9} | {'찾는':>8}{'샤프':>6}{'MDD':>7} | {'확인':>7}{'샤프':>6}{'MDD':>7} | {'연 현물주문':>8}{'연 숏주문':>8}{'현물회전':>8}{'숏회전':>7} | BTC몫 ETH몫")
    for n in NAMES:
        r = R[c][n]
        a, f, v = r["평가"]["전체"], r["평가"]["찾는 기간"], r["평가"]["확인 기간"]
        print(f"{n:<6}{a['배']:>8.2f}배{a['샤프']:>7.2f}{a['MDD'] * 100:>7.1f}%{r['장중MDD'] * 100:>8.1f}% | {f['배']:>7.2f}배{f['샤프']:>6.2f}{f['MDD'] * 100:>6.1f}% | {v['배']:>6.2f}배{v['샤프']:>6.2f}{v['MDD'] * 100:>6.1f}% | "
              f"{r['연현물주문']:>8.0f}{r['연숏주문']:>8.0f}{r['연현물회전']:>8.1f}{r['연숏회전']:>7.1f} | {r['몫']['BTC']:.1f} {r['몫']['ETH']:.1f}" + (f" · 청산 {r['청산']}" if r["청산"] else ""))
print("\n[해마다 수익 — 기본 비용]")
for n in NAMES:
    print(f"{n:<6}" + " ".join(f"{y} {v * 100:+6.1f}%" for y, v in R["기본"][n]["평가"]["해"].items()))
print("\n[판정 — 기준 D]")
for n in NAMES[1:]:
    ok = []
    for c in ("기본", "견고성"):
        for sp in ("찾는 기간", "확인 기간"):
            ok.append(R[c][n]["평가"][sp]["샤프"] > R[c]["D"]["평가"][sp]["샤프"])
    mdd_ok = all(R["기본"][n]["평가"][sp]["MDD"] >= R["기본"]["D"]["평가"][sp]["MDD"] - 0.05 for sp in ("찾는 기간", "확인 기간"))
    last_ok = R["기본"][n]["평가"]["전체"]["배"] >= R["기본"]["D"]["평가"]["전체"]["배"]
    print(f"{n}: 샤프(기본 찾는 · 확인 / 견고성 찾는 · 확인) {['넘음' if x else '못 넘음' for x in ok]} · MDD {'괜찮음' if mdd_ok else '5%p 넘게 나쁨'} · 마지막 평가액 {'≥ D' if last_ok else '< D'} → {'바꿀 근거' if all(ok) and mdd_ok and last_ok else '기각'}")

# 판단이 갈린 정도
for s in P:
    d = T[s]
    w_eff = d.w.to_numpy() if s == "BTC" else np.minimum(T["ETH"].w.to_numpy(), T["BTC"].w.to_numpy())
    intr = np.isin(hour, WHEN["L"]) & ~daily
    print(f"{s}: 실전 일정의 장중 걸음 {intr.sum():,}개 가운데 현물 비중이 그날 아침 판단과 다른 걸음 {(w_eff != carried(w_eff))[intr].mean() * 100:.1f}% · 하락장 여부가 다른 걸음 {((d.st.to_numpy() < 0) != (carried(d.st.to_numpy()) < 0))[intr].mean() * 100:.1f}%")
json.dump({"made": pd.Timestamp.now().isoformat(timespec="seconds"), "window": [START, END], "frame": fs, "when_utc": WHEN, "costs": COSTS, "rows": R}, open(C.OUT / "fourhour_bot.json", "w"), ensure_ascii=False, indent=1, default=float)
print("→ data/lab/fourhour_bot.json")
