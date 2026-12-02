"""LOOP.md 107회차: 큰 내림 뒤 되튐 — 하루 수익이 지난 30일 변동성의 −2.5배 아래인 날 뒤의 수익(사건 연구)과 '사건 뒤 3일은 다 든다' 규칙.
사용법: python3 scripts/lab/loop107.py   → data/lab/loop107.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop77 as L77
import loop95 as L95
import loopkit as K

FC, SC = K.COSTS["기본"]
PERIODS = {"~ 2019": ("2013-01-01", "2019-12-31"), "2020 ~ 2023": ("2020-01-01", "2023-12-31"), "2024 ~ 2026": ("2024-01-01", L95.END)}


def events(c, kind="변동성"):
    r = c.pct_change()
    if kind == "변동성":
        sd = r.rolling(30).std().shift(1)
        return r < -2.5 * sd
    return r < -0.10


def study(c, ev):
    row = {}
    for pn, (a, b) in PERIODS.items():
        x = c[a:b]
        if len(x) < 200:
            continue
        e = ev.reindex(x.index).fillna(False)
        e = e & (e.index <= x.index[-1] - pd.Timedelta(days=7))
        res = dict(사건=int(e.sum()), 날=len(x))
        for h in (1, 3, 7):
            f = (c.shift(-h) / c - 1).reindex(x.index)
            res[f"{h}일"] = dict(평균=float(f[e].mean()) if e.any() else float("nan"), 가운데=float(f[e].median()) if e.any() else float("nan"), 오른비율=float((f[e] > 0).mean()) if e.any() else float("nan"), 아무날=float(f.mean()))
        row[pn] = res
    return row


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds"), "사건연구": {}}
    series = {"BTC": L95.btc(), "ETH": pd.read_csv(C.ML / "spot_ETH.csv", parse_dates=["date"], index_col="date").close.astype(float)[:L95.END]}
    for s in L77.ALTS:
        series[s] = pd.read_csv(C.ML / f"spot_{s}.csv", parse_dates=["date"], index_col="date").close.astype(float)[:L95.END]
    main_ok, alt_ok = [], []
    for kind in ("변동성", "−10%"):
        print(f"== 사건: {'하루 수익 < −2.5 × 지난 30일 변동성' if kind == '변동성' else '하루 수익 < −10%'}")
        out["사건연구"][kind] = {}
        for s, c in series.items():
            row = study(c, events(c, kind))
            out["사건연구"][kind][s] = row
            print(f"   {s:4s} " + " | ".join(f"{pn}: {v['사건']}번 · 1일 {v['1일']['평균'] * 100:+.1f}%(아무 날 {v['1일']['아무날'] * 100:+.2f}) · 3일 {v['3일']['평균'] * 100:+.1f}%({v['3일']['아무날'] * 100:+.2f}) · 7일 {v['7일']['평균'] * 100:+.1f}%({v['7일']['아무날'] * 100:+.2f}) · 3일 오른 비율 {v['3일']['오른비율'] * 100:.0f}%" for pn, v in row.items()), flush=True)
            if kind == "변동성":
                if s in ("BTC", "ETH"):
                    main_ok.append(all(v["3일"]["평균"] > v["3일"]["아무날"] for v in row.values()))
                else:
                    ev = events(c)
                    x = c["2020-01-01":L95.END]
                    e = ev.reindex(x.index).fillna(False)
                    f = (c.shift(-3) / c - 1).reindex(x.index)
                    alt_ok.append(bool(f[e].mean() > f.mean()))
    c1, c2 = all(main_ok), sum(alt_ok) >= 6
    # 규칙: 사건 뒤 3일은 현물 비중 1
    P = FK.load()
    rows = {}
    for name, days in (("N 제 앙상블", 0), ("R 사건 뒤 3일은 다 든다", 3), ("R7 사건 뒤 7일", 7), ("R1 사건 뒤 1일", 1)):
        eqs, extra = [], 0
        for s, pk in P.items():
            d = pk[0]
            e = d.ens.fillna(0.0).to_numpy()
            w = e.copy()
            if days:
                ev = events(d.s_close).fillna(False).to_numpy()
                hold = pd.Series(ev.astype(float)).rolling(days, min_periods=1).max().to_numpy() > 0   # 사건 날 종가부터 days 일
                w = np.where(hold, 1.0, e)
                extra += int((hold & (e < 1))[d.index >= K.START].sum())
            eqs.append(K.sim(pk, FC, SC, spot_t=w, short_t=np.zeros(len(d)))[0])
        ev_ = K.evaluate(sum(eqs) / 2)
        rows[name] = {sp: {k: ev_[sp][k] for k in ("배", "샤프", "MDD")} for sp in ("전체", "찾는 기간", "확인 기간")}
        print(f"규칙 {name:20s} | 전체 {ev_['전체']['배']:5.1f}배 {ev_['전체']['샤프']:.3f} {ev_['전체']['MDD'] * 100:.0f}% | 찾는 {ev_['찾는 기간']['샤프']:.3f} | 확인 {ev_['확인 기간']['배']:.2f}배 {ev_['확인 기간']['샤프']:.3f} | 규칙 탓에 더 든 날(두 코인 합) {extra}", flush=True)
    c3 = rows["R 사건 뒤 3일은 다 든다"]["찾는 기간"]["샤프"] > rows["N 제 앙상블"]["찾는 기간"]["샤프"] and rows["R 사건 뒤 3일은 다 든다"]["확인 기간"]["샤프"] > rows["N 제 앙상블"]["확인 기간"]["샤프"]
    conds = {"(가) BTC · ETH 세 기간": bool(c1), "(나) 여덟 코인": bool(c2), "(다) 규칙": bool(c3)}
    verdict = "큰 내림 뒤 되튐이 값을 한다(후보)" if all(conds.values()) else "기각"
    print(f"조건: {conds} (여덟 가운데 사건 뒤 3일 평균 > 아무 3일: {sum(alt_ok)}) → {verdict}")
    out.update(규칙=rows, 조건=conds, 알트=int(sum(alt_ok)), 판정=verdict)
    (C.OUT / "loop107.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
