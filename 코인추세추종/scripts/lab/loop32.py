"""LOOP.md 32회차: 선물만 — 레버리지 롱에 손절(고정 · 추적) + 숏 고정 손절 5%.
사용법: python3 scripts/lab/loop32.py   → data/lab/loop32.json
"""
import json
from datetime import datetime

import common as C
import futkit as FK
import loopkit as K

F1 = dict(확인샤프=1.06, 확인배=2.71, 견고성샤프=0.95)


def cell(P, L, **kw):
    xs = {s: FK.target(p[0], L, 1.0) for s, p in P.items()}
    ev, ex, liq_n = FK.runf(P, xs, **kw)
    hv = FK.runf(P, xs, "견고성", **kw)[0]
    gv, gx, liq_g = FK.runf(P, xs, basis="가", **kw)
    return dict(기본=ev, 견고성=hv, 가=gv, 덧=ex, 손절가=gx["손절"], 청산나=liq_n, 청산가=liq_g)


def show(n, r):
    ev, hv, ex, gv = r["기본"], r["견고성"], r["덧"], r["가"]
    print(f"{n:22s} | 전체 {ev['전체']['배']:6.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f}"
          f" | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}% | 견고성 확인 {hv['확인 기간']['배']:.2f}배 {hv['확인 기간']['샤프']:.2f}"
          f" | (가) {gv['전체']['배']:.1f}배 {gv['전체']['샤프']:.2f} {gv['전체']['MDD'] * 100:.0f}% 청산 {r['청산가'] or '없음'} · (나) 청산 {r['청산나'] or '없음'}"
          f" | 손절 {ex['손절']}번 · 펀딩 연 {ex['펀딩연'] * 100:+.1f}% · |x| {ex['평균배수']:.2f} · 회전 {ex['회전연']:.0f} · 1년 손실 {ex['한해손실'] * 100:.0f}% | 해 "
          + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()), flush=True)


def main():
    P = FK.load()
    R = {}
    R["F1 (손절 없음)"] = cell(P, 1.0)
    R["A F1 + 숏 손절 5%"] = cell(P, 1.0, sl_short=0.05)
    for sl in (0.05, 0.08, 0.12):
        R[f"참고 L 1 · 롱 고정 {sl * 100:g}%"] = cell(P, 1.0, sl_short=0.05, sl_long=sl)
    for L in (1.5, 2.0, 3.0):
        R[f"L {L:g} · 손절 없음(숏 5%)"] = cell(P, L, sl_short=0.05)
        for sl in (0.05, 0.08, 0.12):
            R[f"B L {L:g} · 롱 고정 {sl * 100:g}%"] = cell(P, L, sl_short=0.05, sl_long=sl)
        for tr in (0.08, 0.12):
            R[f"C L {L:g} · 롱 추적 {tr * 100:g}%"] = cell(P, L, sl_short=0.05, trail_long=tr)
    for n, r in R.items():
        show(n, r)
    cand = {n: r for n, r in R.items() if n[:2] in ("B ", "C ")}
    pick = max(cand, key=lambda n: cand[n]["기본"]["찾는 기간"]["샤프"])
    r = cand[pick]
    c = r["기본"]["확인 기간"]
    conds = dict(확인샤프=c["샤프"] > F1["확인샤프"], 확인평가액=c["배"] >= F1["확인배"], 청산없음=not r["청산나"] and not r["청산가"],
                 낙폭=r["기본"]["전체"]["MDD"] > -0.60, 견고성=r["견고성"]["확인 기간"]["샤프"] > F1["견고성샤프"])
    verdict = ("지금 봇보다 낫다" if c["샤프"] > 1.14 else "선물만 가운데 낫다") if all(conds.values()) else "기각"
    both = [n for n, x in cand.items() if x["기본"]["찾는 기간"]["샤프"] > R["F1 (손절 없음)"]["기본"]["찾는 기간"]["샤프"] and x["기본"]["확인 기간"]["샤프"] > F1["확인샤프"]]
    print(f"고른 칸: {pick} (찾는 기간 샤프 {r['기본']['찾는 기간']['샤프']:.2f}) → {conds} → {verdict}")
    print("두 기간 모두 F1 보다 샤프가 높은 칸:", both or "없음")
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": R, "고른칸": pick, "조건": conds, "판정": verdict, "두기간모두": both}
    (C.OUT / "loop32.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
