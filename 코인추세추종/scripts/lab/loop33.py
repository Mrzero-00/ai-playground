"""LOOP.md 33회차: 켈리 어림 — F1 의 하루 수익으로 본 알맞은 배수 k* = μ/σ² 와, 포지션 전체를 k 배로 키워 실제로 돌린 값.
사용법: python3 scripts/lab/loop33.py   → data/lab/loop33.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K

KS = (0.5, 1.0, 1.5, 2.0, 3.0)


def port(P, k, cost="기본", **kw):
    fc = K.COSTS[cost][0]
    return sum(FK.simf(p, k * FK.target(p[0], 1.0, 1.0), fc, **kw)[0] for p in P.values()) / len(P)


def kelly(eq):
    r = eq.pct_change().dropna()
    mu, sd = float(r.mean() * 365), float(r.std() * np.sqrt(365))
    return dict(mu=mu, sd=sd, k=mu / sd ** 2, g={k: k * mu - k * k * sd * sd / 2 for k in KS})


def main():
    P = FK.load()
    f1 = port(P, 1.0)
    out = {"made": datetime.now().isoformat(timespec="seconds"), "켈리": {}, "실제": {}}
    for n, (a, b) in K.SPANS.items():
        s = f1[(f1.index >= pd.Timestamp(a) - pd.Timedelta(days=1)) & (f1.index <= b)]
        kq = kelly(s)
        out["켈리"][n] = kq
        print(f"{n:6s} | 연 평균 {kq['mu'] * 100:+.0f}% · 변동성 {kq['sd'] * 100:.0f}% · k* {kq['k']:.2f} · 반 켈리 {kq['k'] / 2:.2f} | 식의 성장률 " + " ".join(f"k{k:g} {g * 100:+.0f}%" for k, g in kq["g"].items()))
    for k in KS:
        row = {}
        for lab, kw in (("손절 없음", {}), ("숏 손절 5%", dict(sl_short=0.05))):
            ev = K.evaluate(port(P, k, **kw))
            hv = K.evaluate(port(P, k, "견고성", **kw))
            gv = K.evaluate(port(P, k, basis="가", **kw))
            row[lab] = dict(기본=ev, 견고성=hv, 가=gv)
            print(f"k {k:g} · {lab:8s} | 전체 {ev['전체']['배']:7.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% 연 {ev['전체']['연복리'] * 100:+.0f}% | 찾는 {ev['찾는 기간']['배']:6.2f}배 {ev['찾는 기간']['샤프']:.2f}"
                  f" | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}% | 견고성 확인 {hv['확인 기간']['배']:.2f}배 {hv['확인 기간']['샤프']:.2f} | (가) {gv['전체']['배']:.1f}배 {gv['전체']['MDD'] * 100:.0f}%"
                  f" | 해 " + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()), flush=True)
        out["실제"][k] = row
    a, b = out["켈리"]["찾는 기간"]["k"], out["켈리"]["확인 기간"]["k"]
    read = "알맞은 배수는 지난 자료로 정해지지 않는다" if max(a, b) / min(a, b) > 1.5 else "반 켈리를 고정 배수의 어림으로 쓸 수 있다"
    out["읽기"] = read
    print(f"k* 찾는 기간 {a:.2f} · 확인 기간 {b:.2f} → {read}")
    (C.OUT / "loop33.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
