"""LOOP.md 79회차: 코인 마진(COIN-M) 선물로 현물 봇을 흉내 — 코인 담보 + 쉬는 몫만큼 1배 숏. 여섯 꼴 견줌.
사용법: python3 scripts/lab/loop79.py   → data/lab/loop79.json   (자료: fetch_coinm.py)
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K

CM = C.ML / "coinm"
S0, SPLIT = "2020-09-01", "2024-01-01"
SIZE = {"BTC": 100.0, "ETH": 10.0}


def coinm_frame(sym, d):
    """봇 꾸러미의 일봉 표 d 에 코인 마진 무기한 값 · 펀딩을 붙인다."""
    k = pd.read_csv(CM / f"perp_{sym}.csv", parse_dates=["date"], index_col="date").astype(float)
    f = pd.read_csv(CM / f"funding_{sym}.csv")
    ft = pd.to_datetime(f.time, utc=True, format="mixed").dt.tz_localize(None)
    day = (ft - pd.Timedelta(seconds=1)).dt.normalize()   # D+1 00:00 펀딩까지가 D 일봉 몫
    out = pd.DataFrame(index=d.index)
    out["P"], out["PH"] = k.close.reindex(d.index), k.high.reindex(d.index)
    out["S"], out["SH"] = d.s_close, d.s_high
    out["fund"] = f.rate.astype(float).groupby(day.values).sum().reindex(d.index).fillna(0.0)
    return out


def coinm(fr, x, fc, start=S0, mm=0.025, lot=None, fund=True, same_px=False):
    """코인 담보 + 숏 금액 N(USD) = 평가액 × (1 − x). 바뀐 날에만 맞춘다. lot = (몫 USD, 계약 크기 USD).
    → (평가액 곡선(USD, 시작 1), 덧붙임, 청산 날짜)"""
    S = fr.S.to_numpy()
    P = S if same_px else fr.P.to_numpy()
    PH = fr.SH.to_numpy() if same_px else fr.PH.to_numpy()
    fd = fr.fund.to_numpy() if fund else np.zeros(len(fr))
    i0 = int(np.searchsorted(fr.index, pd.Timestamp(start))) - 1
    B, N, x_last = 1.0 / S[i0], 0.0, None
    eq, liqs = [1.0], []
    cnt = dict(거래=0, 펀딩=0.0, 수수료=0.0, 숏합=0.0, 날=0)
    for i in range(i0, len(fr) - 1):
        E = B * S[i]
        if x_last is None or x[i] != x_last:
            Nn = max(0.0, (1 - x[i]) * E)
            if lot is not None:
                Nn = np.floor(Nn * lot[0] / lot[1] + 1e-9) * lot[1] / lot[0]
            fee = fc * abs(Nn - N) / P[i]
            B -= fee
            cnt["수수료"] += fee * S[i] / E if E > 0 else 0.0
            cnt["거래"] += Nn != N
            N, x_last = Nn, x[i]
        j = i + 1
        if N > 0:
            Bh = B + N * (1 / PH[j] - 1 / P[i])
            if Bh <= mm * N / PH[j]:
                liqs.append(str(fr.index[j].date()))
                eq += [0.0] * (len(fr) - 1 - i)
                break
            B += N * (1 / P[j] - 1 / P[i])
            f = N / P[j] * fd[j]            # 숏은 펀딩이 + 면 받는다(코인으로)
            B += f
            cnt["펀딩"] += f * S[j] / (B * S[j]) if B > 0 else 0.0
        cnt["숏합"] += N / (B * S[j]) if B > 0 else 0.0
        cnt["날"] += 1
        eq.append(B * S[j])
    return pd.Series(eq, index=fr.index[i0:]), cnt, liqs


def st(eq):
    r = eq.pct_change().dropna()
    yrs = (eq.index[-1] - eq.index[0]).days / 365
    m = float(eq.iloc[-1] / eq.iloc[0])
    return dict(배=m, 연=float(m ** (1 / yrs) - 1) if m > 0 else -1.0, 샤프=float(r.mean() / r.std() * np.sqrt(365)) if r.std() > 0 else 0.0, 낙폭=float((eq / eq.cummax() - 1).min()))


def spans(eq):
    return {"전체": st(eq), "찾는 기간": st(eq[eq.index < SPLIT]), "확인 기간": st(eq[eq.index >= pd.Timestamp(SPLIT) - pd.Timedelta(days=1)]), "해": {str(y): float(g.iloc[-1] / g.iloc[0] - 1) for y, g in eq.groupby(eq.index.year)}}


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    FR = {s: coinm_frame(s, p[0]) for s, p in P.items()}
    # 계산기 확인: 비용 · 펀딩 0, 선물 값 = 현물 값 → 비용 0 의 현물 봇
    for s, pk in P.items():
        d = pk[0]
        e = d.ens.fillna(0.0).to_numpy()
        a = coinm(FR[s], e, 0.0, fund=False, same_px=True)[0]
        b = K.sim(pk, 0.0, 0.0, start=S0, short_t=np.zeros(len(d)))[0]
        print(f"계산기 확인 {s}: 코인 마진 꼴(비용 · 펀딩 0, 같은 값) {a.iloc[-1]:.4f}배 대 비용 0 의 현물 봇 {b.iloc[-1]:.4f}배 → 차이 {(a.iloc[-1] / b.iloc[-1] - 1) * 100:+.3f}%")
    # 펀딩 수준
    for s, pk in P.items():
        d, fr = pk[0], FR[s]
        m = (d.index >= S0)
        e = d.ens.fillna(0.0)
        idle = (1 - e.shift(1).fillna(0.0))[m]
        cmf, umf = fr.fund[m], d.fund[m]
        print(f"펀딩(연) {s}: 코인 마진 평균 {cmf.mean() * 365 * 100:+.1f}% · USDT 마진 {umf.mean() * 365 * 100:+.1f}% | 쉬는 몫으로 가중한 코인 마진 {(cmf * idle).sum() / idle.sum() * 365 * 100:+.1f}% · 든 몫으로 가중한 USDT 마진 {(umf * (1 - idle)).sum() / (1 - idle).sum() * 365 * 100:+.1f}% | 평균 쉬는 몫 {idle.mean():.2f}")

    def port(fn):
        res = {s: fn(s, pk) for s, pk in P.items()}
        eq = sum(r[0] for r in res.values()) / len(res)
        return eq, res

    def rows_for(cost):
        fc, sc = K.COSTS[cost]
        R = {}
        R["(i) 현물 봇"] = port(lambda s, pk: K.sim(pk, fc, sc, start=S0, short_t=np.zeros(len(pk[0]))))
        R["(ii) USDT 마진 롱만"] = port(lambda s, pk: FK.simf(pk, pk[0].ens.fillna(0.0).to_numpy(), fc, start=S0))
        R["(iii) 코인 마진 꼴"] = port(lambda s, pk: coinm(FR[s], pk[0].ens.fillna(0.0).to_numpy(), fc))
        R["(iv) 지금 봇 V0"] = port(lambda s, pk: K.sim(pk, fc, sc, start=S0))
        R["(v) USDT 마진 F1"] = port(lambda s, pk: FK.simf(pk, FK.target(pk[0]), fc, start=S0))
        R["(vi) 코인 마진 꼴 + 숏"] = port(lambda s, pk: coinm(FR[s], FK.target(pk[0]), fc))
        return R

    base, hard = rows_for("기본"), rows_for("견고성")
    for name in base:
        ev, hv = spans(base[name][0]), spans(hard[name][0])
        res = base[name][1]
        liq = {s: r[2] for s, r in res.items() if r[2]}
        ex = ""
        if "코인 마진" in name:
            c = {s: r[1] for s, r in res.items()}
            yrs = (base[name][0].index[-1] - base[name][0].index[0]).days / 365
            ex = " | 받은 펀딩(연) " + " · ".join(f"{s} {c[s]['펀딩'] / yrs * 100:+.1f}%" for s in c) + " · 수수료(연) " + " · ".join(f"{s} {c[s]['수수료'] / yrs * 100:.2f}%" for s in c) + " · 평균 숏 " + " · ".join(f"{s} {c[s]['숏합'] / c[s]['날']:.2f}" for s in c)
        print(f"{name:20s} | 전체 {ev['전체']['배']:5.1f}배 연 {ev['전체']['연'] * 100:+.0f}% 샤프 {ev['전체']['샤프']:.2f} 낙폭 {ev['전체']['낙폭'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['낙폭'] * 100:.0f}%"
              f" | 견고성: 전체 {hv['전체']['배']:5.1f}배 · 확인 {hv['확인 기간']['샤프']:.2f} | 청산 {liq or '없음'} | 해 " + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()) + ex, flush=True)
        out["rows"][name] = dict(기본=ev, 견고성=hv, 청산=liq)
    # 주문 단위(몫 700 USD)
    lot = port(lambda s, pk: coinm(FR[s], pk[0].ens.fillna(0.0).to_numpy(), K.COSTS["기본"][0], lot=(700.0, SIZE[s])))
    lv = spans(lot[0])
    print(f"(iii) 몫 700 USD · 계약 단위 | 전체 {lv['전체']['배']:5.1f}배 샤프 {lv['전체']['샤프']:.2f} 낙폭 {lv['전체']['낙폭'] * 100:.0f}% | 확인 {lv['확인 기간']['배']:.2f}배 {lv['확인 기간']['샤프']:.2f} | 코인마다 마지막 평가액: " + " · ".join(f"{s} {r[0].iloc[-1]:.1f}배(제한 없음 {base['(iii) 코인 마진 꼴'][1][s][0].iloc[-1]:.1f})" for s, r in lot[1].items()))
    out["rows"]["(iii) 계약 단위"] = lv
    r = out["rows"]
    i, ii, iii, v, vi = r["(i) 현물 봇"], r["(ii) USDT 마진 롱만"], r["(iii) 코인 마진 꼴"], r["(v) USDT 마진 F1"], r["(vi) 코인 마진 꼴 + 숏"]
    c1 = iii["기본"]["전체"]["배"] >= 0.95 * i["기본"]["전체"]["배"] and iii["기본"]["확인 기간"]["샤프"] >= i["기본"]["확인 기간"]["샤프"] - 0.05
    better = lambda a, b: (a["기본"]["전체"]["배"] > b["기본"]["전체"]["배"] and a["기본"]["확인 기간"]["샤프"] > b["기본"]["확인 기간"]["샤프"] and a["기본"]["전체"]["낙폭"] > -0.60 and a["견고성"]["확인 기간"]["샤프"] > b["견고성"]["확인 기간"]["샤프"] and not a["청산"])
    c2, c3 = better(iii, ii), better(vi, v)
    print(f"판정: ① 현물 봇을 따라잡는다 {c1} · ② 선물만 가운데 낫다(숏 없이) {c2} · (숏과 함께) {c3}")
    out["판정"] = dict(따라잡는다=bool(c1), 선물만가운데=bool(c2), 숏과함께=bool(c3))
    (C.OUT / "loop79.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
