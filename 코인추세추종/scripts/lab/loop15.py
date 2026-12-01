"""LOOP.md 15회차: 굳기 재기 — 하락장 판별기 값(창 · 들어가는 문턱 · 나오는 문턱)을 흔든다. 사용법: python3 scripts/lab/loop15.py → data/lab/loop15.json"""
import json
from datetime import datetime

import numpy as np

import common as C
import loopkit as K
from regime3 import hyst, ztrail

GRID = [(n, a, b) for n in (20, 30, 45, 60) for a in (0.75, 1.0, 1.25) for b in (0.25, 0.5, 0.75)]
NOW = (30, 1.0, 0.5)


def port(packs, cell=None, noshort=False, **kw):
    fc, sc = K.COSTS["기본"]
    eqs, days = [], []
    for p in packs.values():
        d = p[0]
        e = d.ens.fillna(0.0).to_numpy()
        if noshort:
            kw["short_t"] = np.zeros(len(d))
        elif cell:
            g = hyst(ztrail(d.close, cell[0]).to_numpy(), cell[1], cell[2])
            kw["short_t"] = (1 - e) * (g < 0)
        eq, cnt, _ = K.sim(p, fc, sc, **kw)
        eqs.append(eq)
        days.append(cnt["숏인날"] / (len(eq) - 1))
    return K.evaluate(sum(eqs) / len(eqs)), float(np.mean(days))


def main():
    P = K.load()
    M = {s: K.intraday_pack(P[s][0], K.spot1m(s)) for s in P}
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    for bn, packs, kw in (("V0", P, {}), ("추적 7%", M, dict(trail=0.07))):
        floor = port(packs, noshort=True)[0]
        rows = {}
        for cell in GRID:
            ev, days = port(packs, cell, **kw)
            rows[f"{cell[0]} · {cell[1]:g} · {cell[2]:g}"] = dict(cell=cell, 전체=ev["전체"]["배"], 전체샤프=ev["전체"]["샤프"], MDD=ev["전체"]["MDD"], 찾는=ev["찾는 기간"]["배"], 찾는샤프=ev["찾는 기간"]["샤프"],
                                                               확인=ev["확인 기간"]["배"], 확인샤프=ev["확인 기간"]["샤프"], 숏인날=days)
        now = rows[f"{NOW[0]} · {NOW[1]:g} · {NOW[2]:g}"]
        q = lambda k: (float(np.min([r[k] for r in rows.values()])), float(np.median([r[k] for r in rows.values()])), float(np.max([r[k] for r in rows.values()])))
        rank = 1 + sum(r["전체"] > now["전체"] for r in rows.values())
        above = sum(r["전체"] > floor["전체"]["배"] for r in rows.values())
        above_v = sum(r["확인"] > floor["확인 기간"]["배"] for r in rows.values())
        med = q("전체")[1]
        verdict = "판별기 값에 굳다" if (med >= 0.7 * now["전체"] and above >= 30) else ("값 하나에 기댄다" if (rank <= 3 and med < 0.7 * now["전체"]) else "가운데(굳다고도 기댄다고도 못 함)")
        out[bn] = dict(rows=rows, 현물봇=floor, 지금=now, 전체분포=q("전체"), 찾는샤프분포=q("찾는샤프"), 확인샤프분포=q("확인샤프"), 확인분포=q("확인"), MDD분포=q("MDD"), 지금순위=rank, 현물봇보다높은칸=above, 확인기간현물봇보다높은칸=above_v, 읽기=verdict)
        print(f"== [{bn}] 숏 없는 현물 봇: 전체 {floor['전체']['배']:.1f}배 {floor['전체']['샤프']:.2f} {floor['전체']['MDD'] * 100:.0f}% · 찾는 {floor['찾는 기간']['배']:.2f}배 · 확인 {floor['확인 기간']['배']:.2f}배 {floor['확인 기간']['샤프']:.2f}")
        print(f"   지금 값(30 · 1 · 0.5): 전체 {now['전체']:.1f}배 {now['전체샤프']:.2f} · 찾는 {now['찾는']:.2f}배 {now['찾는샤프']:.2f} · 확인 {now['확인']:.2f}배 {now['확인샤프']:.2f} · 36칸 중 {rank}번째")
        for k, nm in (("전체", "전체 평가액"), ("확인", "확인 기간 평가액"), ("찾는샤프", "찾는 기간 샤프"), ("확인샤프", "확인 기간 샤프"), ("MDD", "전체 MDD")):
            lo, md, hi = q(k)
            print(f"   {nm}: 가장 낮음 {lo:.2f} · 가운데 {md:.2f} · 가장 높음 {hi:.2f}" + (f" (가운데 ÷ 지금 = {md / now['전체'] * 100:.0f}%)" if k == "전체" else ""))
        print(f"   현물 봇보다 전체 평가액이 높은 칸 {above}/36 · 확인 기간에 높은 칸 {above_v}/36 → {verdict}")
        for n in (20, 30, 45, 60):
            print(f"   창 {n:2d}: " + " | ".join(f"{a:g}/{b:g} {rows[f'{n} · {a:g} · {b:g}']['전체']:5.1f}배({rows[f'{n} · {a:g} · {b:g}']['확인']:.2f})" for a in (0.75, 1.0, 1.25) for b in (0.25, 0.5, 0.75)), flush=True)
    (C.OUT / "loop15.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
