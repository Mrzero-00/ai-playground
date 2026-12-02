"""LOOP.md 91회차: 코인 마진 꼴 · USDT 마진 꼴에 변동성에 맞춘 배수(σ* 60% · N 60, 위로 1.5 · 2 · 3).
사용법: python3 scripts/lab/loop91.py   → data/lab/loop91.json
"""
import json
from datetime import datetime

import numpy as np

import common as C
import futkit as FK
import loop79 as L79
import loop81 as L81
import loopkit as K
from loop35 import kpath

S0 = L79.S0


def main():
    P = FK.load()
    FR = {s: L81.frame(s, p[0]) for s, p in P.items()}
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    base = {s: dict(롱=pk[0].ens.fillna(0.0).to_numpy(), 숏과=FK.target(pk[0])) for s, pk in P.items()}
    i0 = {s: int(np.searchsorted(pk[0].index, S0)) for s, pk in P.items()}

    def run(kind, short, kmax, cost, basis):
        fc = K.COSTS[cost][0]
        eqs, liqs, ks = [], {}, []
        for s, pk in P.items():
            k = np.ones(len(pk[0])) if kmax is None else kpath(pk[0], 0.60, 60, kmax=kmax)
            ks.append(float(k[i0[s]:].mean()))
            x = base[s]["숏과" if short else "롱"] * k
            eq, _, lq = FK.simf(pk, x, fc, basis, start=S0) if kind == "USDT" else L81.coinm2(FR[s], x, fc, basis)
            eqs.append(eq)
            if lq:
                liqs[s] = lq
        return L79.spans(sum(eqs) / len(eqs)), liqs, float(np.mean(ks))

    reads = {}
    for short in (False, True):
        form = "숏과 함께" if short else "숏 없음"
        for kind in ("USDT", "코인"):
            ref = None
            for kmax in (None, 1.5, 2.0, 3.0):
                ev, lq, kavg = run(kind, short, kmax, "기본", "나")
                hv = run(kind, short, kmax, "견고성", "나")[0]
                ga = run(kind, short, kmax, "기본", "가")
                name = f"{kind} · {form} · " + ("배수 없음" if kmax is None else f"위로 {kmax:g}")
                out["rows"][name] = dict(평가=ev, 견고성확인=hv["확인 기간"]["샤프"], 평균배수=kavg, 청산나=lq, 청산가=ga[1], 가전체=ga[0]["전체"]["배"])
                print(f"{name:26s} | 평균 k {kavg:.2f} | 전체 {ev['전체']['배']:6.1f}배 연 {ev['전체']['연'] * 100:+4.0f}% 샤프 {ev['전체']['샤프']:.2f} 낙폭 {ev['전체']['낙폭'] * 100:.0f}% | 찾는 {ev['찾는 기간']['샤프']:.2f} · 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['낙폭'] * 100:.0f}% · 견고성 확인 {hv['확인 기간']['샤프']:.2f}"
                      f" | 청산 (나) {lq or '없음'} · (가) {ga[1] or '없음'}" + (f" → (가) {ga[0]['전체']['배']:.1f}배" if ga[1] else "") + " | 해 " + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()), flush=True)
                if kmax is None:
                    ref = ev
                elif kind == "코인" and kmax in (1.5, 2.0):
                    reads[form, kmax] = bool(ev["전체"]["샤프"] > ref["전체"]["샤프"] and ev["확인 기간"]["샤프"] >= ref["확인 기간"]["샤프"] and ev["전체"]["낙폭"] >= ref["전체"]["낙폭"] - 0.05)
    for form in ("숏 없음", "숏과 함께"):
        ok = reads[form, 1.5] and reads[form, 2.0]
        print(f"읽기 · 코인 마진 · {form}: 위로 1.5 {reads[form, 1.5]} · 위로 2 {reads[form, 2.0]} → {'변동성에 맞춘 배수가 값을 한다(후보)' if ok else '여기서도 손잡이'}")
    out["읽기"] = {f"{f} · {k:g}": v for (f, k), v in reads.items()}
    (C.OUT / "loop91.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
