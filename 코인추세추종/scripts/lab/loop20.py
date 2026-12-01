"""LOOP.md 20회차: 추적 손절이 왜 00:00 UTC 에서만 좋은가 — (가) 다시 잡는 시각만 옮기기 (나) 신호 시각만 옮기기 (다) 이득의 몰림.
사용법: python3 scripts/lab/loop20.py   → data/lab/loop20.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K
import loop19 as L

HOURS = (0, 4, 8, 12, 16, 20)
W = 0.07


def port(packs, **kw):
    fc, sc = K.COSTS["기본"]
    return sum(K.sim(p, fc, sc, start=L.T0, **kw)[0] for p in packs.values()) / len(packs)


def main():
    m1 = {s: K.spot1m(s) for s in ("BTC", "ETH")}
    out = {"made": datetime.now().isoformat(timespec="seconds"), "가": {}, "나": {}, "다": {}}
    base = {s: L.build(s, 0, m1[s]) for s in ("BTC", "ETH")}
    v0, t0 = port(base), port(base, trail=W)
    print(f"0시 틀: V0 {v0.iloc[-1]:.1f}배 · 추적 7%(다음 하루 판단 때 다시) {t0.iloc[-1]:.1f}배")
    out["0시 V0"], out["0시 추적"] = float(v0.iloc[-1]), float(t0.iloc[-1])
    print("== (가) 신호는 0시 그대로, 다시 잡는 시각만 옮김")
    for h in HOURS:
        eq = port(base, trail=W, reenter=h * 60)
        late = K.stats(eq[eq.index >= "2023-12-31"])["배"]
        out["가"][str(h)] = dict(전체=float(eq.iloc[-1]), 뒤2024=late, 영시대비=float(eq.iloc[-1] / t0.iloc[-1]))
        print(f"   다시 잡기 {h:2d}시 UTC | {eq.iloc[-1]:5.1f}배 (0시 틀의 {eq.iloc[-1] / t0.iloc[-1] * 100:3.0f}%) · 샤프 {K.stats(eq)['샤프']:.2f} · 2024 뒤 {late:.2f}배", flush=True)
    print("== (나) 신호 시각만 옮김, 다시 잡기는 실제 00:00 UTC 에")
    for h in HOURS[1:]:
        packs = {s: L.build(s, h, m1[s]) for s in ("BTC", "ETH")}
        a, b, c = port(packs), port(packs, trail=W), port(packs, trail=W, reenter=((24 - h) % 24) * 60)
        out["나"][str(h)] = dict(V0=float(a.iloc[-1]), 추적_제경계=float(b.iloc[-1]), 추적_영시에다시=float(c.iloc[-1]))
        print(f"   신호 {h:2d}시 UTC | V0 {a.iloc[-1]:5.1f}배 · 추적 7% 제 경계에 다시 {b.iloc[-1]:5.1f}배 · 0시에 다시 {c.iloc[-1]:5.1f}배 (V0 의 {c.iloc[-1] / a.iloc[-1] * 100:3.0f}%)", flush=True)
    # (다) 몰림
    dl = (np.log(t0).diff() - np.log(v0).diff()).dropna()
    tot = float(dl.sum())
    top = dl.abs().sort_values(ascending=False)
    share = {n: float(dl[top.index[:n]].sum() / tot) for n in (5, 10, 20)}
    yearly = {str(y): float(dl[dl.index.year == y].sum()) for y in range(2020, 2027)}
    out["다"] = dict(전체로그차이=tot, 큰날몫=share, 해마다=yearly, 가장큰날=[(str(t.date()), float(dl[t])) for t in top.index[:10]])
    print(f"== (다) 0시 틀에서 추적 7% − V0 의 로그 수익 차이 합 {tot:+.3f} (= {np.exp(tot):.2f}배)")
    print("   절댓값이 가장 큰 날들의 몫: " + " · ".join(f"{n}일 {v * 100:+.0f}%" for n, v in share.items()))
    print("   해마다: " + " · ".join(f"{y} {v:+.2f}" for y, v in yearly.items()))
    print("   가장 큰 10일: " + " · ".join(f"{d} {v:+.3f}" for d, v in out["다"]["가장큰날"]))
    pos, neg = dl[dl > 0], dl[dl < 0]
    out["다"]["다른날수"] = dict(이긴날=int(len(pos)), 진날=int(len(neg)), 이긴합=float(pos.sum()), 진합=float(neg.sum()))
    print(f"   차이가 난 날: + {len(pos)}일 합 {pos.sum():+.2f} · − {len(neg)}일 합 {neg.sum():+.2f}")
    (C.OUT / "loop20.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
