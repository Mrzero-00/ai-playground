"""LOOP.md 51회차: 펀딩 수준에 따른 민감도 — 실제 펀딩 × 0 · 0.5 · 1 · 2, 늘 같은 값(연 3 · 11 · 20%)에서 F1(선물만)과 지금 봇(현물 + 숏).
사용법: python3 scripts/lab/loop51.py   → data/lab/loop51.json
"""
import json
from datetime import datetime

import numpy as np

import common as C
import futkit as FK
import loopkit as K

SCEN = {"실제 × 0(펀딩 없음)": ("mul", 0.0), "실제 × 0.5": ("mul", 0.5), "실제 × 1": ("mul", 1.0), "실제 × 2": ("mul", 2.0),
        "늘 연 3%": ("flat", 0.03), "늘 연 11%(8시간 0.01%)": ("flat", 0.1095), "늘 연 20%": ("flat", 0.20)}


def with_fund(P, kind, v):
    out = {}
    for s, p in P.items():
        d = p[0].copy()
        d.attrs = dict(p[0].attrs)
        d["fund"] = d.fund * v if kind == "mul" else v / 365
        out[s] = (d,) + tuple(p[1:])
    return out


def main():
    P = FK.load()
    fc, sc = K.COSTS["기본"]
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    print("펀딩(실제, 연 %): " + " ".join(f"{y} {np.mean([p[0].fund[p[0].index.year == y].sum() for p in P.values()]) * 100:+.1f}" for y in range(2020, 2027)))
    for name, (kind, v) in SCEN.items():
        Q = with_fund(P, kind, v)
        f1 = K.evaluate(sum(FK.simf(p, FK.target(p[0], 1.0, 1.0), fc)[0] for p in Q.values()) / 2)
        v0 = K.evaluate(sum(K.sim(p, fc, sc)[0] for p in Q.values()) / 2)
        out["rows"][name] = dict(F1=f1, 지금봇=v0)
        print(f"{name:22s} | F1 전체 {f1['전체']['배']:5.1f}배 {f1['전체']['샤프']:.2f} · 찾는 {f1['찾는 기간']['배']:5.2f}배 · 확인 {f1['확인 기간']['배']:.2f}배 {f1['확인 기간']['샤프']:.2f}"
              f" | 지금 봇 전체 {v0['전체']['배']:5.1f}배 {v0['전체']['샤프']:.2f} · 찾는 {v0['찾는 기간']['배']:5.2f}배 · 확인 {v0['확인 기간']['배']:.2f}배 {v0['확인 기간']['샤프']:.2f}"
              f" | F1 ÷ 지금 봇: 전체 {f1['전체']['배'] / v0['전체']['배'] * 100:.0f}% · 찾는 {f1['찾는 기간']['배'] / v0['찾는 기간']['배'] * 100:.0f}% · 확인 {f1['확인 기간']['배'] / v0['확인 기간']['배'] * 100:.0f}%", flush=True)
    (C.OUT / "loop51.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
