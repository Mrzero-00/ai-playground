"""LOOP.md 80회차: 코인 마진 꼴(79회차)의 굳기 — 덤 가르기 · 선물 대 현물 벌어짐 · 청산까지의 거리 · 시작 날 · 판별기 36칸.
사용법: python3 scripts/lab/loop80.py   → data/lab/loop80.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop79 as L
import loopkit as K
from loop15 import GRID
from regime3 import hyst, ztrail

FC, SC = K.COSTS["기본"]
S0 = L.S0


def main():
    P = FK.load()
    FR = {s: L.coinm_frame(s, p[0]) for s, p in P.items()}
    E = {s: p[0].ens.fillna(0.0).to_numpy() for s, p in P.items()}
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    port = lambda fn: sum(fn(s, pk) for s, pk in P.items()) / len(P)
    yrs = None

    # 1. 덤 가르기
    spot = port(lambda s, pk: K.sim(pk, FC, SC, start=S0, short_t=np.zeros(len(pk[0])))[0])
    yrs = (spot.index[-1] - spot.index[0]).days / 365
    cells = {"그대로(비용 0.10% · 펀딩 실제)": dict(fc=FC), "비용을 현물과 같게(0.15%)": dict(fc=SC), "펀딩 0": dict(fc=FC, fund=False), "비용 같게 + 펀딩 0": dict(fc=SC, fund=False), "비용 같게 + 펀딩 0 + 선물 값 = 현물 값": dict(fc=SC, fund=False, same_px=True)}
    r1 = {"(i) 현물 봇": L.spans(spot)}
    print(f"① (i) 현물 봇 {r1['(i) 현물 봇']['전체']['배']:.2f}배 샤프 {r1['(i) 현물 봇']['전체']['샤프']:.2f} · 확인 {r1['(i) 현물 봇']['확인 기간']['샤프']:.2f}")
    for name, kw in cells.items():
        fc = kw.pop("fc")
        eq = port(lambda s, pk: L.coinm(FR[s], E[s], fc, **kw)[0])
        r1[name] = L.spans(eq)
        v = r1[name]
        print(f"① (iii) {name:32s} {v['전체']['배']:.2f}배 (현물 봇의 {v['전체']['배'] / r1['(i) 현물 봇']['전체']['배'] * 100:.0f}%, 연 {((v['전체']['배'] / r1['(i) 현물 봇']['전체']['배']) ** (1 / yrs) - 1) * 100:+.2f}%p) 샤프 {v['전체']['샤프']:.2f} · 확인 {v['확인 기간']['샤프']:.2f}")
    b = r1["(i) 현물 봇"]["전체"]["배"]
    c1 = r1["비용을 현물과 같게(0.15%)"]["전체"]["배"] > b and r1["비용 같게 + 펀딩 0"]["전체"]["배"] >= 0.97 * b
    out["덤"] = r1

    # 2. 벌어짐
    r2 = {}
    for s, pk in P.items():
        fr = FR[s]
        m = fr.index >= S0
        prem = (fr.P / fr.S - 1)[m].dropna()
        de = pd.Series(E[s], index=fr.index).diff()[m]
        up, dn = prem[de.reindex(prem.index) < 0], prem[de.reindex(prem.index) > 0]   # e 가 내리면 숏을 늘린다
        r2[s] = dict(평균=float(prem.mean()), 가운데=float(prem.median()), p1=float(prem.quantile(0.01)), p99=float(prem.quantile(0.99)), 가장낮음=float(prem.min()), 가장높음=float(prem.max()),
                     숏늘린날=float(up.mean()), 숏줄인날=float(dn.mean()), 늘린횟수=int(len(up)), 줄인횟수=int(len(dn)))
        v = r2[s]
        print(f"② {s} 코인 마진 무기한 ÷ 현물 − 1(종가): 평균 {v['평균'] * 100:+.3f}% · 가운데 {v['가운데'] * 100:+.3f}% · 1% ~ 99% {v['p1'] * 100:+.2f} ~ {v['p99'] * 100:+.2f}% · 끝 {v['가장낮음'] * 100:+.2f} ~ {v['가장높음'] * 100:+.2f}% | 숏을 늘린 날 {v['숏늘린날'] * 100:+.3f}% ({v['늘린횟수']}번) · 줄인 날 {v['숏줄인날'] * 100:+.3f}% ({v['줄인횟수']}번)")
    real = port(lambda s, pk: L.coinm(FR[s], E[s], FC)[0])
    same = port(lambda s, pk: L.coinm(FR[s], E[s], FC, same_px=True)[0])
    gap = (real.iloc[-1] / same.iloc[-1]) ** (1 / yrs) - 1
    print(f"② 벌어짐 탓의 손익: 실제 선물 값 {real.iloc[-1]:.2f}배 대 선물 값 = 현물 값 {same.iloc[-1]:.2f}배 → 연 {gap * 100:+.2f}%p")
    c2 = gap > -0.005
    out["벌어짐"] = dict(코인=r2, 연차이=float(gap))

    # 3. 청산까지의 거리((vi))
    r3 = {}
    for s, pk in P.items():
        fr, x = FR[s], FK.target(pk[0])
        S, Pp, PH = fr.S.to_numpy(), fr.P.to_numpy(), fr.PH.to_numpy()
        i0 = int(np.searchsorted(fr.index, pd.Timestamp(S0))) - 1
        B, N, x_last, worst, when = 1.0 / S[i0], 0.0, None, np.inf, None
        for i in range(i0, len(fr) - 1):
            Ev = B * S[i]
            if x_last is None or x[i] != x_last:
                Nn = max(0.0, (1 - x[i]) * Ev)
                B -= FC * abs(Nn - N) / Pp[i]
                N, x_last = Nn, x[i]
            j = i + 1
            if N > 0:
                Bh = B + N * (1 / PH[j] - 1 / Pp[i])
                ratio = Bh / (N / PH[j])
                if N > B * Pp[i] * 1.0001 and ratio < worst:
                    worst, when = ratio, str(fr.index[j].date())
                B += N * (1 / Pp[j] - 1 / Pp[i]) + N / Pp[j] * fr.fund.to_numpy()[j]
        m = fr.index >= S0
        wick = (fr.PH / fr.SH - 1)[m].dropna()
        r3[s] = dict(가장낮은여유=float(worst), 날=when, 고가튐가장큼=float(wick.max()), 고가튐날=str(wick.idxmax().date()), 고가튐p999=float(wick.quantile(0.999)))
        v = r3[s]
        print(f"③ {s} (vi) 순 숏일 때 증거금 여유(담보 ÷ 숏 금액, 그날 고가)의 가장 낮은 값 {v['가장낮은여유'] * 100:.0f}% ({v['날']}) · 선물 고가 ÷ 현물 고가 − 1 의 가장 큰 값 {v['고가튐가장큼'] * 100:+.2f}% ({v['고가튐날']}) · 99.9% {v['고가튐p999'] * 100:+.2f}%")
    c3 = all(v["가장낮은여유"] > 0.10 and v["고가튐가장큼"] < 0.05 for v in r3.values())
    out["청산거리"] = r3

    # 4. 시작 날(달 첫날마다 1년)
    v0 = port(lambda s, pk: K.sim(pk, FC, SC, start=S0)[0])
    cm6 = port(lambda s, pk: L.coinm(FR[s], FK.target(pk[0]), FC)[0])
    r4 = {}
    for name, a, bq in (("(iii) − (i)", real, spot), ("(vi) − (iv)", cm6, v0)):
        starts = [d for d in a.index if d.day == 1 and d + pd.Timedelta(days=365) <= a.index[-1]]
        diff = np.array([(a[d + pd.Timedelta(days=365)] / a[d]) - (bq[d + pd.Timedelta(days=365)] / bq[d]) for d in starts])
        r4[name] = dict(구간=len(diff), 양수비율=float((diff >= 0).mean()), 가운데=float(np.median(diff)), 가장나쁨=float(diff.min()), 가장좋음=float(diff.max()))
        v = r4[name]
        print(f"④ {name} 1년 수익 차이({v['구간']}구간): + 인 비율 {v['양수비율'] * 100:.0f}% · 가운데 {v['가운데'] * 100:+.1f}%p · 가장 나쁨 {v['가장나쁨'] * 100:+.1f}%p · 가장 좋음 {v['가장좋음'] * 100:+.1f}%p")
    c4 = all(v["양수비율"] > 0.80 for v in r4.values())
    out["시작날"] = r4

    # 5. 판별기 36칸
    wins_m, wins_s, rows = 0, 0, []
    for (w, a_, b_) in GRID:
        bears = {s: hyst(ztrail(pk[0].close, w).to_numpy(), a_, b_) < 0 for s, pk in P.items()}
        e4 = L.spans(port(lambda s, pk: K.sim(pk, FC, SC, start=S0, short_t=np.where(bears[s], 1 - E[s], 0.0))[0]))
        e6 = L.spans(port(lambda s, pk: L.coinm(FR[s], E[s] - np.where(bears[s], 1 - E[s], 0.0), FC)[0]))
        rows.append(dict(cell=(w, a_, b_), V0=e4["전체"]["배"], CM=e6["전체"]["배"], V0확인=e4["확인 기간"]["샤프"], CM확인=e6["확인 기간"]["샤프"], V0샤프=e4["전체"]["샤프"], CM샤프=e6["전체"]["샤프"]))
        wins_m += e6["전체"]["배"] >= e4["전체"]["배"]
        wins_s += e6["확인 기간"]["샤프"] >= e4["확인 기간"]["샤프"]
    med = lambda k: float(np.median([r[k] for r in rows]))
    print(f"⑤ 36칸: (vi) ≥ (iv) — 전체 평가액 {wins_m}/36 · 확인 기간 샤프 {wins_s}/36 | 가운데: (iv) {med('V0'):.1f}배 샤프 {med('V0샤프'):.2f} 확인 {med('V0확인'):.2f} · (vi) {med('CM'):.1f}배 샤프 {med('CM샤프'):.2f} 확인 {med('CM확인'):.2f} | 평가액 비(vi ÷ iv) 가장 낮음 {min(r['CM'] / r['V0'] for r in rows):.2f} · 가운데 {float(np.median([r['CM'] / r['V0'] for r in rows])):.2f}")
    c5 = wins_m > 30 and wins_s > 30
    out["36칸"] = dict(평가액=int(wins_m), 확인샤프=int(wins_s), rows=rows)
    conds = {"① 덤": bool(c1), "② 벌어짐": bool(c2), "③ 청산 거리": bool(c3), "④ 시작 날": bool(c4), "⑤ 36칸": bool(c5)}
    n = sum(conds.values())
    verdict = "굳다 — 선물만으로 가는 길의 후보(구현 방식)" if n == 5 else f"굳지 않다({n}/5)"
    print(f"조건: {conds} → {verdict}")
    out.update(조건=conds, 판정=verdict)
    (C.OUT / "loop80.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
