"""LOOP.md 31회차: 선물만 — 기준선 F1(지금 봇을 그대로 무기한으로)과 롱 배수 L.
사용법: python3 scripts/lab/loop31.py   → data/lab/loop31.json
"""
import json
from datetime import datetime

import numpy as np

import common as C
import futkit as FK
import loopkit as K

LS = (1.0, 1.5, 2.0, 3.0)


def check(P):
    """계산기 확인: 숏만 돌린 값이 loopkit.sim 의 숏 다리만과 3% 안에서 같은가."""
    fc, sc = K.COSTS["기본"]
    for s, p in P.items():
        d = p[0]
        x = FK.target(d, L=0.0, S=1.0)
        a = FK.simf(p, x, fc)[0].iloc[-1]
        a2 = FK.simf(p, x, fc, reopen=True)[0].iloc[-1]
        b = K.sim(p, fc, sc, spot_t=np.zeros(len(d)), short_t=-x)[0].iloc[-1]
        print(f"확인 {s}: 숏만 simf {a:.4f}(바뀐 수량만 수수료) · {a2:.4f}(줄일 때 다 갚고 다시) · loopkit {b:.4f} · 차이 {(a / b - 1) * 100:+.2f}% · 같은 셈 {(a2 / b - 1) * 100:+.3f}%")
        assert abs(a2 / b - 1) < 0.005, (s, a2, b)


def show(n, ev, hv, ex, liq_n, liq_g):
    print(f"{n:12s} | 전체 {ev['전체']['배']:6.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:6.2f}배 {ev['찾는 기간']['샤프']:.2f} {ev['찾는 기간']['MDD'] * 100:.0f}%"
          f" | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}% | 견고성 확인 {hv['확인 기간']['배']:.2f}배 {hv['확인 기간']['샤프']:.2f}"
          f" | 청산 (나) {liq_n or '없음'} · (가) {liq_g or '없음'} | 펀딩 연 {ex['펀딩연'] * 100:+.1f}% · 평균 |x| {ex['평균배수']:.2f} · 회전 {ex['회전연']:.0f} · 칼마 {ex['칼마']:.2f} · 1년 손실 {ex['한해손실'] * 100:.0f}%"
          f" | 해 " + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()), flush=True)


def main():
    P = FK.load()
    check(P)
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    v0 = K.run(P)[0]
    v0h = K.run(P, "견고성")[0]
    print(f"V0 지금 봇   | 전체 {v0['전체']['배']:.1f}배 {v0['전체']['샤프']:.2f} {v0['전체']['MDD'] * 100:.0f}% | 찾는 {v0['찾는 기간']['배']:.2f}배 {v0['찾는 기간']['샤프']:.2f} | 확인 {v0['확인 기간']['배']:.2f}배 {v0['확인 기간']['샤프']:.2f} {v0['확인 기간']['MDD'] * 100:.0f}% | 견고성 확인 {v0h['확인 기간']['배']:.2f}배 {v0h['확인 기간']['샤프']:.2f}")
    out["V0"] = dict(기본=v0, 견고성=v0h)
    R = {}
    for S in (1.0, 0.0):
        for L in LS:
            name = f"L {L:g} · {'숏 있음' if S else '롱만'}"
            xs = {s: FK.target(p[0], L, S) for s, p in P.items()}
            ev, ex, liq_n = FK.runf(P, xs)
            hv = FK.runf(P, xs, "견고성")[0]
            gv, gx, liq_g = FK.runf(P, xs, basis="가")
            R[name] = dict(기본=ev, 견고성=hv, 가=gv, 덧=ex, 청산나=liq_n, 청산가=liq_g)
            show(name, ev, hv, ex, liq_n, liq_g)
            print(f"{'':12s} | (가) 전체 {gv['전체']['배']:.1f}배 {gv['전체']['샤프']:.2f} {gv['전체']['MDD'] * 100:.0f}% · 코인 " + " ".join(f"{s} {v:.1f}배" for s, v in ex["코인"].items()))
    f1 = R["L 1 · 숏 있음"]
    cand = {n: r for n, r in R.items() if n.endswith("숏 있음") and n != "L 1 · 숏 있음"}
    pick = max(cand, key=lambda n: cand[n]["기본"]["찾는 기간"]["샤프"])
    r = cand[pick]
    c, fc_ = r["기본"]["확인 기간"], f1["기본"]["확인 기간"]
    conds = dict(확인샤프=c["샤프"] > fc_["샤프"], 확인평가액=c["배"] >= fc_["배"], 청산없음=not r["청산나"] and not r["청산가"],
                 낙폭=r["기본"]["전체"]["MDD"] > -0.60, 견고성=r["견고성"]["확인 기간"]["샤프"] > f1["견고성"]["확인 기간"]["샤프"])
    verdict = ("지금 봇보다 낫다" if c["샤프"] > v0["확인 기간"]["샤프"] else "선물만 가운데 낫다") if all(conds.values()) else "기각"
    print(f"고른 칸: {pick} (찾는 기간 샤프 {r['기본']['찾는 기간']['샤프']:.2f} · F1 {f1['기본']['찾는 기간']['샤프']:.2f}) → {conds} → {verdict}")
    out.update(rows=R, 고른칸=pick, 조건=conds, 판정=verdict)
    (C.OUT / "loop31.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
