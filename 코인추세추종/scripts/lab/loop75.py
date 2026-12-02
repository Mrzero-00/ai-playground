"""LOOP.md 75회차: 금 무기한끼리 맞세우기 — XAU(코인 아닌 무기한) 숏 + PAXG · XAUT 무기한 롱의 펀딩 차이(재기).
사용법: python3 scripts/lab/loop75.py   → data/lab/loop75.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loop71 as L
import loop73 as T

A0, A1 = "2025-12-12", "2026-11-30"


def perp(coin):
    return pd.read_csv(C.ML / f"perp_{coin}.csv", parse_dates=["date"], index_col="date").astype(float)


def fund_day(path):
    f = pd.read_csv(path)
    f.index = pd.to_datetime(f.pop("time"), utc=True, format="mixed")
    r = f.rate.astype(float)
    return r.groupby(r.index.tz_convert(None).normalize()).sum()


def pair(ps, pl, fs, fl, g=0.5, cost=0.001, long_cost=None, on=None, mm=0.01):
    """ps 숏 다리 값 · pl 롱 다리 값(일봉 종가), fs · fl 하루 펀딩(롱 다리가 현물이면 fl = 0). 한쪽 금액 = 계좌 × g, 달 첫날 다시 맞춤.
    on: 드는 날(True/False, 그날 종가에 정해 다음 날부터). → 하루 수익, 나눈 것(펀딩 · 값), 청산 날짜"""
    lc = cost if long_cost is None else long_cost
    idx = ps.index
    E, qs, ql = 1.0, 0.0, 0.0
    out, fund_pnl, px_pnl, liq, held = [], 0.0, 0.0, None, 0
    for t in range(1, len(idx)):
        want = True if on is None else bool(on.iloc[t - 1])
        E0 = E
        # 어제 종가에 맞춘다: 처음 · 달 첫날 · 켜고 끌 때
        reb = (qs == 0 and want) or (not want and qs != 0) or (want and idx[t].day == 1)
        if reb:
            ns, nl = (g * E / ps.iloc[t - 1], g * E / pl.iloc[t - 1]) if want else (0.0, 0.0)
            E -= cost * abs(ns - qs) * ps.iloc[t - 1] + lc * abs(nl - ql) * pl.iloc[t - 1]
            qs, ql = ns, nl
        dpx = -qs * (ps.iloc[t] - ps.iloc[t - 1]) + ql * (pl.iloc[t] - pl.iloc[t - 1])
        dfd = qs * ps.iloc[t - 1] * fs.iloc[t] - ql * pl.iloc[t - 1] * fl.iloc[t]
        E += dpx + dfd
        fund_pnl += dfd / E0
        px_pnl += dpx / E0
        held += qs != 0
        out.append(E / E0 - 1)
        if qs and E <= mm * (qs * ps.iloc[t] + ql * pl.iloc[t]):
            liq = str(idx[t].date())
            break
    r = pd.Series(out, index=idx[1:len(out) + 1])
    return r, dict(펀딩=fund_pnl, 값=px_pnl, 든날=int(held)), liq


def stat(r, extra, liq, g):
    eq = (1 + r).cumprod()
    yrs = len(r) / 365
    return dict(수익=float(eq.iloc[-1] - 1), 연=float(eq.iloc[-1] ** (1 / yrs) - 1), 변동성=float(r.std() * np.sqrt(365)), 샤프=float(r.mean() / r.std() * np.sqrt(365)) if r.std() > 0 else 0.0,
                낙폭=float((eq / eq.cummax() - 1).min()), 나쁜날=float(r.min()), 펀딩=extra["펀딩"], 값=extra["값"], 든날=extra["든날"], 날=len(r), 청산=liq, g=g)


def show(name, s):
    print(f"{name:34s} | 수익 {s['수익'] * 100:+6.2f}% (연 {s['연'] * 100:+6.2f}%) · 받은 순 펀딩 {s['펀딩'] * 100:+6.2f}% · 값 차이 손익 {s['값'] * 100:+6.2f}% | 하루 변동성(연) {s['변동성'] * 100:5.2f}% · 샤프 {s['샤프']:5.2f} · 낙폭 {s['낙폭'] * 100:6.2f}% · 가장 나쁜 날 {s['나쁜날'] * 100:+.2f}% | 든 날 {s['든날']}/{s['날']} · 청산 {s['청산'] or '없음'}")


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    xau, xag = T.daily("XAUUSDT"), T.daily("XAGUSDT")
    pax, xaut = perp("PAXG"), perp("XAUT")
    spot = pd.read_csv(C.ML / "spot_PAXG.csv", parse_dates=["date"], index_col="date").astype(float)
    F = {"XAU": fund_day(T.TF / "funding_XAUUSDT.csv"), "XAG": fund_day(T.TF / "funding_XAGUSDT.csv"), "PAXG": fund_day(C.ML / "funding_PAXG.csv"), "XAUT": fund_day(C.ML / "funding_XAUT.csv")}
    days = pd.date_range(A0, A1)

    # 1. 펀딩
    M = pd.DataFrame({k: v.reindex(days) for k, v in F.items()})
    mon = (M.groupby(M.index.strftime("%Y-%m")).mean() * 365 * 100).round(1)
    print("① 달마다 펀딩(연 %):")
    print(mon.to_string())
    both = M[["XAU", "PAXG"]].dropna()
    avg = {k: float(M[k].dropna().mean() * 365) for k in M}
    d = both["XAU"] - both["PAXG"]
    px = spot.close
    e = (sum((px > px.rolling(n, min_periods=n).mean()).astype(float) for n in L.NS) / len(L.NS)).shift(1).reindex(days)
    by_e = {name: {k: float(M[k][m].mean() * 365) for k in ("XAU", "PAXG")} | {"날": int(m.sum())} for name, m in (("e = 0", e == 0), ("사이", (e > 0) & (e < 1)), ("e = 1", e == 1))}
    print("   평균(연): " + " · ".join(f"{k} {v * 100:+.1f}%" for k, v in avg.items()) + f" | 차이(XAU − PAXG) {d.mean() * 365 * 100:+.1f}%, + 인 날 {(d > 0).mean() * 100:.0f}% ({len(d)}일)")
    print("   금 추세별(XAU / PAXG, 연): " + " · ".join(f"{k} {v['XAU'] * 100:+.1f}/{v['PAXG'] * 100:+.1f}% ({v['날']}일)" for k, v in by_e.items()))
    both2 = M[["XAU", "XAUT"]].dropna()
    print(f"   XAUT 겹치는 기간({len(both2)}일): XAU {both2['XAU'].mean() * 365 * 100:+.1f}% · XAUT {both2['XAUT'].mean() * 365 * 100:+.1f}%")
    out["펀딩"] = dict(달=mon.to_dict(), 평균=avg, 차이=float(d.mean() * 365), 양수비율=float((d > 0).mean()), 추세별=by_e)

    # 2. 값
    P = pd.DataFrame({"XAU": xau.close, "PAXG무기한": pax.close, "PAXG현물": spot.close, "XAUT무기한": xaut.close}).reindex(days)
    R = P.pct_change()
    val = {}
    for a, b in (("XAU", "PAXG무기한"), ("XAU", "PAXG현물"), ("PAXG무기한", "PAXG현물"), ("XAU", "XAUT무기한")):
        j = P[[a, b]].dropna()
        ratio = j[b] / j[a]
        val[f"{b} ÷ {a}"] = dict(하루차이표준편차=float((R[b] - R[a]).dropna().std()), 상관=float(R[[a, b]].dropna().corr().iloc[0, 1]), 비율낮음=float(ratio.min()), 비율높음=float(ratio.max()), 비율처음=float(ratio.iloc[0]), 비율끝=float(ratio.iloc[-1]), 날=len(j))
        v = val[f"{b} ÷ {a}"]
        print(f"② {b} ÷ {a}: 하루 수익 차이의 표준편차 {v['하루차이표준편차'] * 100:.2f}% · 상관 {v['상관']:.3f} · 비율 {v['비율낮음']:.4f} ~ {v['비율높음']:.4f} (처음 {v['비율처음']:.4f} → 끝 {v['비율끝']:.4f}, {v['날']}일)")
    vol = {k: float(x.quote_volume.reindex(days).dropna().tail(30).median()) for k, x in (("XAU", xau), ("PAXG 무기한", pax), ("XAUT 무기한", xaut), ("PAXG 현물", spot))}
    print("   하루 거래대금(최근 30일 가운데, 백만 USDT): " + " · ".join(f"{k} {v / 1e6:.1f}" for k, v in vol.items()))
    out["값"] = val
    out["거래대금"] = vol

    # 3 ~ 5. 짝
    def run(short, long_, fs, fl, g, cost=0.001, long_cost=None, on=None, a0=A0):
        j = pd.concat([short.rename("s"), long_.rename("l")], axis=1).reindex(pd.date_range(a0, A1)).dropna()
        z = pd.Series(0.0, index=j.index)
        r, ex, liq = pair(j.s, j.l, fs.reindex(j.index).fillna(0.0), z if fl is None else fl.reindex(j.index).fillna(0.0), g, cost, long_cost, None if on is None else on.reindex(j.index).fillna(False))
        return stat(r, ex, liq, g)

    rows = {}
    print("③ 짝 A — XAU 숏 + PAXG 무기한 롱(선물만):")
    for g in (0.5, 1.5, 2.5):
        rows[f"A g {g}"] = run(xau.close, pax.close, F["XAU"], F["PAXG"], g)
        show(f"  g = {g}(한쪽 금액 = 계좌 × {g})", rows[f"A g {g}"])
    rows["A g 0.5 견고성"] = run(xau.close, pax.close, F["XAU"], F["PAXG"], 0.5, cost=0.0025)
    show("  g = 0.5 · 비용 0.25%", rows["A g 0.5 견고성"])
    dd = (F["XAU"] - F["PAXG"]).reindex(pd.date_range("2025-12-01", A1))
    on = dd.rolling(7, min_periods=7).mean() > 0
    rows["A 조건 g 0.5"] = run(xau.close, pax.close, F["XAU"], F["PAXG"], 0.5, on=on)
    show("④ 조건 꼴(7일 평균 차이 + 일 때만)", rows["A 조건 g 0.5"])
    rows["XAUT g 0.5"] = run(xau.close, xaut.close, F["XAU"], F["XAUT"], 0.5, a0="2026-03-27")
    show("⑤ XAU 숏 + XAUT 무기한 롱(2026-03-27 ~)", rows["XAUT g 0.5"])
    rows["현물 g 0.5"] = run(xau.close, spot.close, F["XAU"], None, 0.5, long_cost=0.0015)
    show("⑤ XAU 숏 + PAXG 현물 롱('선물만' 밖)", rows["현물 g 0.5"])
    rows["PAXG끼리 g 0.5"] = run(pax.close, spot.close, F["PAXG"], None, 0.5, long_cost=0.0015)
    show("  (견줌) PAXG 무기한 숏 + PAXG 현물 롱", rows["PAXG끼리 g 0.5"])
    a = rows["A g 0.5"]
    yrs = a["날"] / 365
    net = a["펀딩"] / 0.5 / yrs                      # 한쪽 금액 대비 연
    j = pd.concat([xau.close.rename("s"), pax.close.rename("l")], axis=1).reindex(days).dropna()
    basis_vol = float((j.l.pct_change() - j.s.pct_change()).dropna().std() * np.sqrt(365))
    conds = {"(a) 순 펀딩 > 연 5%": bool(net > 0.05), "(b) 값 차이 변동성 < 순 펀딩의 절반": bool(basis_vol < net / 2), "(c) 낙폭 > 한쪽 금액의 −3%": bool(a["낙폭"] / 0.5 > -0.03)}
    verdict = "지켜볼 만한 후보(자료 11달)" if all(conds.values()) else "차이가 없거나 흔들림이 더 크다"
    print(f"읽기: 순 펀딩(한쪽 금액 대비 연) {net * 100:+.1f}% · 값 차이의 하루 변동성(연) {basis_vol * 100:.1f}% · 낙폭(한쪽 금액 대비) {a['낙폭'] / 0.5 * 100:.1f}% → {conds} → {verdict}")
    out.update(짝=rows, 순펀딩연=net, 값차이변동성=basis_vol, 조건=conds, 읽기=verdict)
    (C.OUT / "loop75.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
