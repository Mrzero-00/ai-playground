"""LOOP.md 102회차: 변동성 줄이기 손잡이를 내재 변동성(DVOL)으로 — 예측력과 손잡이 견줌.
사용법: python3 scripts/lab/loop102.py   → data/lab/loop102.json   (자료: fetch_dvol.py)
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop79 as L79
import loopkit as K

FC, SC = K.COSTS["기본"]
S0, SPLIT = "2021-04-01", "2024-01-01"
DV = {s: pd.read_csv(C.ML / "dvol" / f"dvol_{s}.csv", parse_dates=["date"], index_col="date").close.astype(float) / 100 for s in ("BTC", "ETH")}


def kfrom(vol, target, kmax=1.0, kmin=0.25, band=0.25):
    """35회차 kpath 와 같은 규칙을 임의의 변동성 줄에: k = min(kmax, target ÷ 변동성), 0.25 단위, 0.25 넘게 벌어질 때만 바꿈."""
    out, cur = np.ones(len(vol)), 1.0
    for i, s in enumerate(vol):
        if np.isfinite(s) and s > 0:
            raw = min(kmax, max(kmin, target / s))
            if abs(raw - cur) >= band:
                cur = min(kmax, max(kmin, round(raw * 4) / 4))
        out[i] = cur
    return out


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "예측": {}, "손잡이": {}}
    V = {}
    for s, pk in P.items():
        d = pk[0]
        lr = np.log(d.close).diff()
        rv = lr.rolling(30).std() * np.sqrt(365)
        fut = lr.rolling(30).std().shift(-30) * np.sqrt(365)        # 앞으로 30일의 실현 변동성
        dv = DV[s].reindex(d.index)
        V[s] = dict(rv=rv, dv=dv)
        j = pd.concat([fut.rename("앞"), dv.rename("DVOL"), rv.rename("실현")], axis=1).dropna()
        row = {}
        for name, (a, b) in {"찾는 기간": (S0, "2023-12-31"), "확인 기간": (SPLIT, "2026-11-22")}.items():
            x = j[a:b]
            row[name] = dict(DVOL순위=float(x["앞"].corr(x["DVOL"], method="spearman")), 실현순위=float(x["앞"].corr(x["실현"], method="spearman")), DVOL설명력=float(x["앞"].corr(x["DVOL"]) ** 2), 실현설명력=float(x["앞"].corr(x["실현"]) ** 2),
                             DVOL평균=float(x["DVOL"].mean()), 실현평균=float(x["실현"].mean()), 앞평균=float(x["앞"].mean()), 날=len(x))
            v = row[name]
            print(f"① {s} {name}({v['날']}일) | 앞으로 30일 실현 변동성 평균 {v['앞평균'] * 100:.0f}% · DVOL 평균 {v['DVOL평균'] * 100:.0f}% · 지난 30일 실현 평균 {v['실현평균'] * 100:.0f}% | 순위 상관: DVOL {v['DVOL순위']:.2f} · 지난 실현 {v['실현순위']:.2f} | 설명력: DVOL {v['DVOL설명력']:.2f} · 지난 실현 {v['실현설명력']:.2f}")
        out["예측"][s] = row
    # 손잡이: 실현 변동성(σ* 60% · 30일) 대 DVOL(찾는 기간의 평균 k 를 맞춘 σ*)
    K_rv, K_dv, tgt = {}, {}, {}
    for s, pk in P.items():
        d = pk[0]
        m = (d.index >= S0) & (d.index < SPLIT)
        K_rv[s] = kfrom(V[s]["rv"].to_numpy(), 0.60)
        want = K_rv[s][m].mean()
        best = min(np.arange(0.40, 1.21, 0.01), key=lambda t_: abs(kfrom(V[s]["dv"].to_numpy(), t_)[m].mean() - want))
        tgt[s] = float(best)
        K_dv[s] = kfrom(V[s]["dv"].to_numpy(), best)
        mv = d.index >= SPLIT
        print(f"② {s}: 실현 꼴 평균 k 찾는 {K_rv[s][m].mean():.2f} · 확인 {K_rv[s][mv].mean():.2f} | DVOL 꼴 σ* {best * 100:.0f}% → 평균 k 찾는 {K_dv[s][m].mean():.2f} · 확인 {K_dv[s][mv].mean():.2f} | 두 손잡이가 같은 날의 비율 {(K_rv[s][d.index >= S0] == K_dv[s][d.index >= S0]).mean() * 100:.0f}%")
    out["손잡이"]["DVOL목표"] = tgt
    reads = []
    for base, short in (("숏 없음", False), ("지금 봇(둘 다 숏)", True)):
        res = {}
        for name, KK in (("손잡이 없음", None), ("실현 변동성", K_rv), ("DVOL", K_dv)):
            eqs = []
            for s, pk in P.items():
                d = pk[0]
                e = d.ens.fillna(0.0).to_numpy()
                bear = d.g.to_numpy() < 0
                k = np.ones(len(d)) if KK is None else KK[s]
                eqs.append(K.sim(pk, FC, SC, start=S0, spot_t=k * e, short_t=k * (1 - e) * bear if short else np.zeros(len(d)))[0])
            eq = sum(eqs) / 2
            a, b = L79.st(eq[eq.index < SPLIT]), L79.st(eq[eq.index >= pd.Timestamp(SPLIT) - pd.Timedelta(days=1)])
            f = L79.st(eq)
            res[name] = dict(전체=f, 찾는=a, 확인=b)
            print(f"② {base:14s} · {name:8s} | 전체 {f['배']:5.2f}배 {f['샤프']:.2f} {f['낙폭'] * 100:.0f}% | 찾는 {a['배']:.2f}배 {a['샤프']:.2f} {a['낙폭'] * 100:.0f}% | 확인 {b['배']:.2f}배 {b['샤프']:.2f} {b['낙폭'] * 100:.0f}%", flush=True)
        out["손잡이"][base] = res
        dvv, rvv = res["DVOL"], res["실현 변동성"]
        reads.append(dvv["확인"]["샤프"] > rvv["확인"]["샤프"] and dvv["확인"]["낙폭"] > rvv["확인"]["낙폭"] and dvv["찾는"]["샤프"] >= rvv["찾는"]["샤프"])
    verdict = "내재 변동성 손잡이가 낫다(후보)" if all(reads) else "실현 변동성으로 충분하다"
    print(f"읽기: 숏 없음 {reads[0]} · 지금 봇 {reads[1]} → {verdict}")
    out.update(읽기=dict(숏없음=bool(reads[0]), 지금봇=bool(reads[1])), 판정=verdict)
    (C.OUT / "loop102.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
