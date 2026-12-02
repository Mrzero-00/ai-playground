"""LOOP.md 45회차: 메이커(지정가) 주문으로 냈다면 — F1 의 거래일마다 00:07 의 값에 지정가를 걸고 N 분 안에 체결되는지, 안 되면 달아난 값에 시장가.
현물 1분봉으로 어림한 측정이다. 사용법: python3 scripts/lab/loop45.py   → data/lab/loop45.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K

NS = (1, 5, 15, 60)
TAKER, MAKER = 0.0010, 0.0002  # 테이커 0.05% + 슬리피지 가정 0.05% / 메이커 0.02%
SPLIT = pd.Timestamp("2024-01-01")


def events(sym, d):
    m = K.spot1m(sym)
    O, H, L, idx = m.open.to_numpy(), m.high.to_numpy(), m.low.to_numpy(), m.index
    x = FK.target(d, 1.0, 1.0)
    i0 = int(np.searchsorted(d.index, pd.Timestamp(K.START)))
    rows = []
    for i in range(i0, len(d) - 1):
        dx = x[i] - x[i - 1]
        if dx == 0:
            continue
        t7 = d.index[i] + pd.Timedelta(days=1, minutes=7)
        p = int(idx.searchsorted(t7))
        if p + max(NS) >= len(idx) or idx[p] != t7 or idx[p + max(NS)] != t7 + pd.Timedelta(minutes=max(NS)):
            continue
        s, P = np.sign(dx), O[p]
        row = dict(sym=sym, t=t7, w=abs(dx), sign=s)
        for n in NS:
            lo, hi, pe = L[p:p + n].min(), H[p:p + n].max(), O[p + n]
            thru = (lo < P) if s > 0 else (hi > P)
            touch = (lo <= P) if s > 0 else (hi >= P)
            away = s * (pe / P - 1)
            row[f"thru{n}"], row[f"touch{n}"], row[f"away{n}"] = bool(thru), bool(touch), float(away)
            row[f"save_thru{n}"] = TAKER - (MAKER if thru else away + TAKER)
            row[f"save_touch{n}"] = TAKER - (MAKER if touch else away + TAKER)
        rows.append(row)
    return pd.DataFrame(rows)


def wstat(x, w):
    x, w = np.asarray(x, float), np.asarray(w, float)
    return dict(평균=float(x.mean()), 가중=float((x * w).sum() / w.sum()), t=float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))) if len(x) > 2 and x.std() > 0 else 0.0)


def main():
    P = FK.load()
    ev = pd.concat([events(s, p[0]) for s, p in P.items()])
    out = {"made": datetime.now().isoformat(timespec="seconds"), "사건": int(len(ev)), "rows": {}}
    print(f"거래일 {len(ev)}번(BTC · ETH), 한 번 평균 크기 {ev.w.mean():.2f}")
    spans = {"전체": ev, "찾는 기간": ev[ev.t < SPLIT], "확인 기간": ev[ev.t >= SPLIT]}
    reads = {}
    for n in NS:
        out["rows"][n] = {}
        for sp, x in spans.items():
            yrs = (x.t.max() - x.t.min()).days / 365.25
            un = x[~x[f"thru{n}"]]
            r = dict(체결_지나감=float(x[f"thru{n}"].mean()), 체결_닿음=float(x[f"touch{n}"].mean()), 달아남_못체결=float(un[f"away{n}"].mean()) if len(un) else 0.0, 달아남_가운데=float(un[f"away{n}"].median()) if len(un) else 0.0,
                     아낌_지나감=wstat(x[f"save_thru{n}"], x.w), 아낌_닿음=wstat(x[f"save_touch{n}"], x.w), 한해_지나감=float((x.w * x[f"save_thru{n}"]).sum() / 2 / yrs), 한해_닿음=float((x.w * x[f"save_touch{n}"]).sum() / 2 / yrs),
                     회전=float(x.w.sum() / 2 / yrs))
            out["rows"][n][sp] = r
            print(f"N {n:2d}분 · {sp:6s} | 체결 {r['체결_지나감'] * 100:3.0f}%(닿음 {r['체결_닿음'] * 100:3.0f}%) · 못 체결 때 달아난 값 평균 {r['달아남_못체결'] * 1e4:+5.1f}bp(가운데 {r['달아남_가운데'] * 1e4:+5.1f})"
                  f" | 한 번에 아낌(지나감) 가중 {r['아낌_지나감']['가중'] * 1e4:+5.1f}bp · t {r['아낌_지나감']['t']:+.2f} / (닿음) {r['아낌_닿음']['가중'] * 1e4:+5.1f}bp · t {r['아낌_닿음']['t']:+.2f}"
                  f" | 한 해 {r['한해_지나감'] * 100:+.2f}% / {r['한해_닿음'] * 100:+.2f}% (회전 {r['회전']:.0f})", flush=True)
        a, b = out["rows"][n]["찾는 기간"]["아낌_지나감"], out["rows"][n]["확인 기간"]["아낌_지나감"]
        if all(v["가중"] > 0.0003 and v["t"] >= 2 for v in (a, b)):
            reads[n] = "메이커 주문이 비용을 줄인다"
        elif all(v["가중"] > 0 for v in (a, b)):
            reads[n] = "아끼는 것이 작다"
        else:
            reads[n] = "달아난 값이 아낀 것을 가져간다(한 기간 넘게)"
    out["읽기"] = reads
    print("읽기:", reads)
    (C.OUT / "loop45.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
