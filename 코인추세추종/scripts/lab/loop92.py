"""LOOP.md 92회차: 코인 마진 + 변동성에 맞춘 배수(91회차)의 굳기 — 짝 부트스트랩 · 이웃 값 · 판별기 36칸.
사용법: python3 scripts/lab/loop92.py   → data/lab/loop92.json
"""
import json
from datetime import datetime

import numpy as np

import common as C
import futkit as FK
import loop72 as L72
import loop79 as L79
import loop81 as L81
import loopkit as K
from loop15 import GRID
from loop35 import kpath
from regime3 import hyst, ztrail

FC = K.COSTS["기본"][0]
SPLIT = L79.SPLIT


def main():
    P = FK.load()
    FR = {s: L81.frame(s, p[0]) for s, p in P.items()}
    E = {s: pk[0].ens.fillna(0.0).to_numpy() for s, pk in P.items()}
    out = {"made": datetime.now().isoformat(timespec="seconds")}

    def port(sig=0.60, n=60, kmax=None, cell=None):
        eqs = []
        for s, pk in P.items():
            d = pk[0]
            bear = (d.g.to_numpy() < 0) if cell is None else (hyst(ztrail(d.close, cell[0]).to_numpy(), cell[1], cell[2]) < 0)
            x = E[s] - np.where(bear, 1 - E[s], 0.0)
            if kmax is not None:
                x = x * kpath(d, sig, n, kmax=kmax)
            eqs.append(L81.coinm2(FR[s], x, FC)[0])
        return sum(eqs) / len(eqs)

    plain, lev = port(), port(kmax=2.0)
    sp, sl = L79.spans(plain), L79.spans(lev)
    print(f"기준: 배수 없음 {sp['전체']['배']:.1f}배 {sp['전체']['샤프']:.2f} · 확인 {sp['확인 기간']['샤프']:.2f} | 배수 꼴 {sl['전체']['배']:.1f}배 {sl['전체']['샤프']:.2f} · 확인 {sl['확인 기간']['샤프']:.2f}")
    # 1. 짝 부트스트랩
    ra, rb = lev.pct_change().dropna(), plain.pct_change().dropna()
    bt = dict(전체=L72.boot_diff(ra, rb), 확인=L72.boot_diff(ra[ra.index >= SPLIT], rb[rb.index >= SPLIT]), 찾는=L72.boot_diff(ra[ra.index < SPLIT], rb[rb.index < SPLIT]))
    for k, b in bt.items():
        print(f"① {k} 기간 샤프 차이 {b['차이']:+.2f} [95% {b['아래']:+.2f}, {b['위']:+.2f}] · 양수 비율 {b['양수비율'] * 100:.0f}%")
    c1 = bt["확인"]["아래"] > 0
    out["부트스트랩"] = bt
    # 2. 이웃 값
    wins, cells = 0, {}
    for sig in (0.50, 0.60, 0.70):
        for n in (30, 60, 90):
            s = L79.spans(port(sig, n, 2.0))
            ok = s["전체"]["샤프"] > sp["전체"]["샤프"] and s["확인 기간"]["샤프"] >= sp["확인 기간"]["샤프"]
            wins += ok
            cells[f"σ* {sig:.0%} · N {n}"] = dict(배=s["전체"]["배"], 샤프=s["전체"]["샤프"], 낙폭=s["전체"]["낙폭"], 찾는=s["찾는 기간"]["샤프"], 확인=s["확인 기간"]["샤프"], 넘음=bool(ok))
            print(f"② σ* {sig:.0%} · N {n:2d} | {s['전체']['배']:5.1f}배 · 샤프 {s['전체']['샤프']:.2f} · 낙폭 {s['전체']['낙폭'] * 100:.0f}% · 찾는 {s['찾는 기간']['샤프']:.2f} · 확인 {s['확인 기간']['샤프']:.2f} {'○' if ok else '×'}", flush=True)
    c2 = wins > 7
    out["이웃"] = dict(넘은칸=int(wins), 칸=cells)
    # 3. 판별기 36칸
    w36, rows = 0, []
    for c in GRID:
        a, b = L79.spans(port(cell=c)), L79.spans(port(kmax=2.0, cell=c))
        ok = b["전체"]["샤프"] > a["전체"]["샤프"] and b["확인 기간"]["샤프"] >= a["확인 기간"]["샤프"]
        w36 += ok
        rows.append(dict(cell=c, 없음샤프=a["전체"]["샤프"], 배수샤프=b["전체"]["샤프"], 없음확인=a["확인 기간"]["샤프"], 배수확인=b["확인 기간"]["샤프"], 없음낙폭=a["전체"]["낙폭"], 배수낙폭=b["전체"]["낙폭"], 없음배=a["전체"]["배"], 배수배=b["전체"]["배"], 넘음=bool(ok)))
    med = lambda k: float(np.median([r[k] for r in rows]))
    full_w = sum(r["배수샤프"] > r["없음샤프"] for r in rows)
    val_w = sum(r["배수확인"] >= r["없음확인"] for r in rows)
    dd_w = sum(r["배수낙폭"] > r["없음낙폭"] for r in rows)
    print(f"③ 36칸: 둘 다 넘은 칸 {w36}/36 (전체 샤프 {full_w}/36 · 확인 샤프 {val_w}/36 · 낙폭이 얕은 칸 {dd_w}/36) | 가운데: 배수 없음 {med('없음배'):.1f}배 {med('없음샤프'):.2f} 확인 {med('없음확인'):.2f} 낙폭 {med('없음낙폭') * 100:.0f}% · 배수 꼴 {med('배수배'):.1f}배 {med('배수샤프'):.2f} 확인 {med('배수확인'):.2f} 낙폭 {med('배수낙폭') * 100:.0f}%")
    c3 = w36 > 30
    out["36칸"] = dict(넘은칸=int(w36), 전체샤프=int(full_w), 확인샤프=int(val_w), 낙폭=int(dd_w), rows=rows)
    conds = {"① 부트스트랩": bool(c1), "② 이웃 값": bool(c2), "③ 36칸": bool(c3)}
    n = sum(conds.values())
    verdict = "굳다 — 후보" if n == 3 else f"굳지 않다({n}/3)"
    print(f"조건: {conds} → {verdict}")
    out.update(조건=conds, 판정=verdict)
    (C.OUT / "loop92.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
