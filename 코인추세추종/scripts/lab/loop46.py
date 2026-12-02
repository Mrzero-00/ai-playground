"""LOOP.md 46회차: 장(판별기 다섯 상태)에 따라 배수 달리하기 — (가) 상태마다 재기 (나) 미리 정한 꼴 여덟 + 판별기 36칸 가운데.
사용법: python3 scripts/lab/loop46.py   → data/lab/loop46.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K
from loop15 import GRID
from regime3 import hyst, ztrail

STATES = {-2: "강한 하락", -1: "하락", 0: "횡보", 1: "상승", 2: "강한 상승"}
# 꼴: 상태 → (롱 배수, 숏 배수)
FORMS = {
    "F1": lambda g: (1.0, 1.0 if g < 0 else 0.0),
    "S0 숏 없음": lambda g: (1.0, 0.0),
    "S½ 숏 절반": lambda g: (1.0, 0.5 if g < 0 else 0.0),
    "BZ 하락장엔 0": lambda g: (0.0 if g < 0 else 1.0, 0.0),
    "BS 하락장엔 숏만": lambda g: (0.0 if g < 0 else 1.0, 1.0 if g < 0 else 0.0),
    "U2 강한 상승 1.5": lambda g: (1.5 if g == 2 else 1.0, 1.0 if g < 0 else 0.0),
    "U12 상승 1.5": lambda g: (1.5 if g >= 1 else 1.0, 1.0 if g < 0 else 0.0),
    "N½ 횡보 롱 절반": lambda g: (0.5 if g == 0 else 1.0, 1.0 if g < 0 else 0.0),
    "N0 횡보 롱 없음": lambda g: (0.0 if g == 0 else 1.0, 1.0 if g < 0 else 0.0),
}


def xpath(d, g, form):
    e = d.ens.fillna(0.0).to_numpy()
    kl, ks = np.array([form(v) for v in g]).T
    return kl * e - ks * (1 - e)


def run(P, gs, form, cost="기본"):
    fc = K.COSTS[cost][0]
    eqs = [FK.simf(p, xpath(p[0], gs[s], form), fc)[0] for s, p in P.items()]
    return K.evaluate(sum(eqs) / len(eqs))


def cal(s):
    return s["연복리"] / abs(s["MDD"]) if s["MDD"] else 0.0


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "상태": {}, "꼴": {}}
    now = {s: p[0].g.to_numpy() for s, p in P.items()}
    print("== (가) 상태마다(다음 날, 연 환산 %, 두 코인 모음): 무기한 수익 · 롱 다리 · 숏 다리 — 찾는 기간 / 확인 기간")
    rows = []
    for s, p in P.items():
        d = p[0]
        r = d.close.pct_change().shift(-1) - d.fund.shift(-1)
        e = d.ens.fillna(0.0)
        rows.append(pd.DataFrame(dict(g=d.g, r=r, lg=e * r, sh=-(1 - e) * r, t=d.index)).dropna())
    df = pd.concat(rows)
    df = df[(df.t >= K.START) & (df.t <= K.END)]
    for g, nm in STATES.items():
        row = {}
        for sp, x in (("찾는 기간", df[df.t <= "2023-12-31"]), ("확인 기간", df[df.t >= "2024-01-01"])):
            y = x[x.g == g]
            row[sp] = dict(날=int(len(y)), 비율=float(len(y) / len(x)), 수익=float(y.r.mean() * 365) if len(y) else 0.0, 롱=float(y.lg.mean() * 365) if len(y) else 0.0, 숏=float(y.sh.mean() * 365) if len(y) else 0.0,
                           t=float(y.r.mean() / (y.r.std() / np.sqrt(len(y)))) if len(y) > 5 else 0.0)
        out["상태"][nm] = row
        print(f"{nm:6s} | " + " | ".join(f"{sp} {v['날']:4d}일({v['비율'] * 100:2.0f}%) 수익 {v['수익'] * 100:+5.0f}%(t {v['t']:+.1f}) 롱 다리 {v['롱'] * 100:+5.0f}% 숏 다리 {v['숏'] * 100:+5.0f}%" for sp, v in row.items()))
    print("== (나) 꼴(지금 값) — 그리고 판별기 36칸 가운데")
    grid = [{s: hyst(ztrail(p[0].close, w).to_numpy(), a, b) for s, p in P.items()} for (w, a, b) in GRID]
    R = {}
    for name, form in FORMS.items():
        ev, hv = run(P, now, form), run(P, now, form, "견고성")
        gev = [run(P, gs, form) for gs in grid]
        med = lambda sp, f: float(np.median([e[sp][f] for e in gev]))
        R[name] = dict(기본=ev, 견고성=hv, 가운데=dict(전체배=med("전체", "배"), 전체샤프=med("전체", "샤프"), 찾는샤프=med("찾는 기간", "샤프"), 확인샤프=med("확인 기간", "샤프"), 낙폭=med("전체", "MDD")))
        m = R[name]["가운데"]
        print(f"{name:14s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}% 칼마 {cal(ev['확인 기간']):.2f}"
              f" | 견고성 확인 {hv['확인 기간']['샤프']:.2f} | 36칸 가운데 {m['전체배']:.1f}배 {m['전체샤프']:.2f} {m['낙폭'] * 100:.0f}% · 찾는 {m['찾는샤프']:.2f} · 확인 {m['확인샤프']:.2f} | 해 " + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()), flush=True)
    out["꼴"] = R
    f1 = R["F1"]
    cand = {n: r for n, r in R.items() if n != "F1"}
    pick = max(cand, key=lambda n: cand[n]["기본"]["찾는 기간"]["샤프"])
    r = cand[pick]
    c, fc_ = r["기본"]["확인 기간"], f1["기본"]["확인 기간"]
    conds = dict(확인샤프=c["샤프"] > fc_["샤프"], 확인칼마=cal(c) > cal(fc_), 낙폭=r["기본"]["전체"]["MDD"] > -0.60, 견고성=r["견고성"]["확인 기간"]["샤프"] > f1["견고성"]["확인 기간"]["샤프"],
                 가운데=r["가운데"]["찾는샤프"] > f1["가운데"]["찾는샤프"] and r["가운데"]["확인샤프"] > f1["가운데"]["확인샤프"])
    verdict = "선물만 가운데 낫다" if all(conds.values()) else "기각"
    print(f"고른 꼴: {pick} (찾는 기간 샤프 {r['기본']['찾는 기간']['샤프']:.2f} · F1 {f1['기본']['찾는 기간']['샤프']:.2f}) → {conds} → {verdict}")
    out.update(고른꼴=pick, 조건=conds, 판정=verdict)
    (C.OUT / "loop46.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
