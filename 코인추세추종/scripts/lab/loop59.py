"""LOOP.md 59회차: 지금 봇 V0 + 숏 고정 손절(3 · 5 · 8 · 10%) — 청산 · 발동 기준 (나) 현물 값(마크 가격 어림) · (가) 선물 체결가, 판별기 36칸의 가운데.
사용법: python3 scripts/lab/loop59.py   → data/lab/loop59.json
"""
import json
from datetime import datetime

import numpy as np

import common as C
import loopkit as K
from loop15 import GRID
from regime3 import hyst, ztrail

SLS = (None, 0.03, 0.05, 0.08, 0.10)


def run(P, bears, sl, basis="나", cost="기본"):
    fc, sc = K.COSTS[cost]
    eqs, stops, liqs = [], 0, {}
    for s, p in P.items():
        e = p[0].ens.fillna(0.0).to_numpy()
        eq, cnt, lq = K.sim(p, fc, sc, basis, sl=sl, short_t=(1 - e) * bears[s])
        eqs.append(eq)
        stops += cnt["손절"]
        if lq:
            liqs[s] = lq
    return K.evaluate(sum(eqs) / len(eqs)), stops, liqs


def main():
    P = K.load()
    now = {s: p[0].g.to_numpy() < 0 for s, p in P.items()}
    grid = [{s: hyst(ztrail(p[0].close, w).to_numpy(), a, b) < 0 for s, p in P.items()} for (w, a, b) in GRID]
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    R = {}
    for basis in ("나", "가"):
        g0 = None
        for sl in SLS:
            name = f"({basis}) 손절 {'없음' if sl is None else f'{sl * 100:g}%'}"
            ev, stops, liqs = run(P, now, sl, basis)
            hv = run(P, now, sl, basis, "견고성")[0]
            gev = [run(P, b, sl, basis)[0] for b in grid]
            if sl is None:
                g0 = gev
            med = lambda sp, f, src=gev: float(np.median([e[sp][f] for e in src]))
            ge = sum(a["전체"]["배"] >= b["전체"]["배"] for a, b in zip(gev, g0))
            R[name] = dict(기본=ev, 견고성=hv, 손절=stops, 청산=liqs, 가운데=dict(전체배=med("전체", "배"), 전체샤프=med("전체", "샤프"), 찾는샤프=med("찾는 기간", "샤프"), 확인샤프=med("확인 기간", "샤프"), 낙폭=med("전체", "MDD")), 낫거나같은칸=ge)
            m = R[name]["가운데"]
            print(f"{name:14s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}%"
                  f" | 견고성 확인 {hv['확인 기간']['샤프']:.2f} | 손절 {stops}번 · 청산 {liqs or '없음'} | 36칸 가운데 {m['전체배']:.1f}배 {m['전체샤프']:.2f} {m['낙폭'] * 100:.0f}% · 찾는 {m['찾는샤프']:.2f} · 확인 {m['확인샤프']:.2f} · 손절 없음 이상인 칸 {ge}/36"
                  f" | 해 " + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()), flush=True)
    out["rows"] = R
    v0, g0 = R["(나) 손절 없음"], R["(나) 손절 없음"]["가운데"]
    cand = {n: r for n, r in R.items() if n.startswith("(나)") and "없음" not in n}
    pick = max(cand, key=lambda n: cand[n]["기본"]["찾는 기간"]["샤프"])
    r = cand[pick]
    gk = R[pick.replace("(나)", "(가)")]
    conds = dict(확인샤프=r["기본"]["확인 기간"]["샤프"] > v0["기본"]["확인 기간"]["샤프"], 확인평가액=r["기본"]["확인 기간"]["배"] >= v0["기본"]["확인 기간"]["배"], 낙폭=r["기본"]["전체"]["MDD"] >= v0["기본"]["전체"]["MDD"] - 0.05,
                 견고성=r["견고성"]["확인 기간"]["샤프"] > v0["견고성"]["확인 기간"]["샤프"], 가운데=r["가운데"]["찾는샤프"] > g0["찾는샤프"] - 0.02 and r["가운데"]["확인샤프"] > g0["확인샤프"] - 0.02)
    tail = not gk["청산"] and conds["가운데"]
    verdict = "모의 검증 후보(꼬리 막이)" if all(conds.values()) else ("수익은 같고 꼬리를 막는다" if tail else "기각")
    print(f"고른 칸: {pick} (찾는 기간 샤프 {r['기본']['찾는 기간']['샤프']:.2f} · V0 {v0['기본']['찾는 기간']['샤프']:.2f}) → {conds} · (가) 청산 없음 {not gk['청산']} → {verdict}")
    out.update(고른칸=pick, 조건=conds, 판정=verdict)
    (C.OUT / "loop59.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
