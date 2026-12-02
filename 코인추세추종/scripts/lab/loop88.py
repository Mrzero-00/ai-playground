"""LOOP.md 88회차: 다중 자산 꼴(87회차)의 굳기 — 잔고 비우는 주기 · 증거금 여유 · 판별기 36칸 · 자동 환전 문턱.
사용법: python3 scripts/lab/loop88.py   → data/lab/loop88.json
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

HAIR = 0.95
FC, SC = K.COSTS["기본"]


def sweep_day(ts, rule):
    if rule == "주":
        return ts.dayofweek == 0
    if rule == "달":
        return ts.day == 1
    if rule == "분기":
        return ts.day == 1 and ts.month in (1, 4, 7, 10)
    return False


def multi2(pack, x, fc, rule=None, start=K.START):
    """87회차의 다중 자산 꼴 + USDT 잔고 경로 · 순 숏일 때의 증거금 여유. rule: 주 · 달 · 분기 · None(안 비움)."""
    d = pack[0]
    F, S, fund, shi = (d[k].to_numpy() for k in ("close", "s_close", "fund", "s_high"))
    idx = d.index
    i0 = int(np.searchsorted(idx, pd.Timestamp(start))) - 1
    B, q, U, x_last = 1.0 / S[i0], 0.0, 0.0, None
    eq, us, room, fund_sum = [1.0], [0.0], np.inf, 0.0
    for i in range(i0, len(d) - 1):
        swept = False
        if rule and U != 0 and sweep_day(idx[i], rule):
            B += (U - SC * abs(U)) / S[i]
            U, swept = 0.0, True
        E = B * S[i] + U
        if E > 0 and (x_last is None or x[i] != x_last or swept):
            qn = B - x[i] * E / F[i]
            U -= fc * abs(qn - q) * F[i]
            q, x_last = qn, x[i]
        j = i + 1
        if q != 0:
            if q * F[i] > B * S[i] * 1.0001:
                H = shi[j]
                room = min(room, (HAIR * B * H + U - q * (H - F[i])) / (q * H))
            U -= q * (F[j] - F[i])
            f = q * F[j] * fund[j]
            U += f
            fund_sum += f / (B * S[j] + U) if B * S[j] + U > 0 else 0.0
        eq.append(B * S[j] + U)
        us.append(U)
    return pd.Series(eq, index=idx[i0:]), pd.Series(us, index=idx[i0:]), room, fund_sum


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    e = {s: pk[0].ens.fillna(0.0).to_numpy() for s, pk in P.items()}
    spot = K.evaluate(sum(K.sim(pk, FC, SC, short_t=np.zeros(len(pk[0])))[0] for pk in P.values()) / 2)
    v0 = K.evaluate(sum(K.sim(pk, FC, SC)[0] for pk in P.values()) / 2)
    yrs = None
    # 1. 주기
    r1, paths = {}, {}
    for short in (False, True):
        for rule in ("주", "달", "분기", None):
            res = {s: multi2(pk, FK.target(pk[0]) if short else e[s], FC, rule) for s, pk in P.items()}
            port = sum(r[0] for r in res.values()) / 2
            yrs = yrs or (port.index[-1] - port.index[0]).days / 365
            ev = K.evaluate(port)
            name = f"{'숏과 함께' if short else '숏 없이'} · {rule or '안 비움'}"
            neg = {s: float((r[1] / r[0]).min()) for s, r in res.items()}
            r1[name] = dict(전체=ev["전체"]["배"], 샤프=ev["전체"]["샤프"], MDD=ev["전체"]["MDD"], 찾는샤프=ev["찾는 기간"]["샤프"], 확인샤프=ev["확인 기간"]["샤프"], 확인배=ev["확인 기간"]["배"], 펀딩연={s: r[3] / yrs for s, r in res.items()}, 가장깊은음수=neg, 여유={s: r[2] for s, r in res.items()})
            paths[short, rule] = res
            v = r1[name]
            print(f"① {name:14s} | 전체 {v['전체']:5.1f}배 {v['샤프']:.2f} {v['MDD'] * 100:.0f}% | 찾는 {v['찾는샤프']:.2f} · 확인 {v['확인배']:.2f}배 {v['확인샤프']:.2f} | 받은 펀딩(연) " + " · ".join(f"{s} {x * 100:+.1f}%" for s, x in v["펀딩연"].items()) + " · 가장 깊은 음수 잔고(평가액 대비) " + " · ".join(f"{s} {x * 100:.0f}%" for s, x in neg.items()), flush=True)
    print(f"   (견줌) 현물 봇 {spot['전체']['배']:.1f}배 {spot['전체']['샤프']:.2f} · 확인 {spot['확인 기간']['샤프']:.2f} | 지금 봇 {v0['전체']['배']:.1f}배 {v0['전체']['샤프']:.2f} · 확인 {v0['확인 기간']['샤프']:.2f}")
    three = [r1[f"숏 없이 · {r}"] for r in ("주", "달", "분기")]
    c1 = all(v["전체"] >= spot["전체"]["배"] and v["확인샤프"] >= spot["확인 기간"]["샤프"] - 0.05 for v in three) and max(v["전체"] for v in three) / min(v["전체"] for v in three) <= 1.10
    out["주기"] = r1
    # 2. 증거금 여유
    rooms = r1["숏과 함께 · 달"]["여유"]
    print("② 숏과 함께 · 달마다 비움 — 순 숏인 날 증거금 여유(그날 현물 고가)의 가장 낮은 값: " + " · ".join(f"{s} {x * 100:.0f}%" for s, x in rooms.items()))
    c2 = all(x > 0.10 for x in rooms.values())
    # 3. 36칸
    wm, ws, rows = 0, 0, []
    for (w, a, b) in GRID:
        bears = {s: hyst(ztrail(pk[0].close, w).to_numpy(), a, b) < 0 for s, pk in P.items()}
        e4 = K.evaluate(sum(K.sim(pk, FC, SC, short_t=np.where(bears[s], 1 - e[s], 0.0))[0] for s, pk in P.items()) / 2)
        e6 = K.evaluate(sum(multi2(pk, e[s] - np.where(bears[s], 1 - e[s], 0.0), FC, "달")[0] for s, pk in P.items()) / 2)
        rows.append(dict(cell=(w, a, b), V0=e4["전체"]["배"], MA=e6["전체"]["배"], V0확인=e4["확인 기간"]["샤프"], MA확인=e6["확인 기간"]["샤프"], V0샤프=e4["전체"]["샤프"], MA샤프=e6["전체"]["샤프"]))
        wm += e6["전체"]["배"] >= e4["전체"]["배"]
        ws += e6["확인 기간"]["샤프"] >= e4["확인 기간"]["샤프"]
    med = lambda k: float(np.median([r[k] for r in rows]))
    print(f"③ 36칸: 다중 자산 ≥ 지금 봇 꼴 — 전체 평가액 {wm}/36 · 확인 기간 샤프 {ws}/36 | 가운데: 지금 봇 꼴 {med('V0'):.1f}배 {med('V0샤프'):.2f} 확인 {med('V0확인'):.2f} · 다중 자산 {med('MA'):.1f}배 {med('MA샤프'):.2f} 확인 {med('MA확인'):.2f} | 평가액 비 가장 낮음 {min(r['MA'] / r['V0'] for r in rows):.2f} · 가운데 {float(np.median([r['MA'] / r['V0'] for r in rows])):.2f}", flush=True)
    c3 = wm > 30 and ws > 30
    out["36칸"] = dict(평가액=int(wm), 확인샤프=int(ws), rows=rows)
    # 4. 자동 환전 문턱
    r4 = {}
    for short in (False, True):
        for rule in ("달", None):
            res = paths[short, rule]
            for budget in (1416.0, 5000.0, 20000.0):
                usdt = sum(r[1] for r in res.values()) * budget / 2
                r4[f"{'숏과 함께' if short else '숏 없이'} · {rule or '안 비움'} · {budget:.0f}"] = dict(가장깊음=float(usdt.min()), 문턱아래날=int((usdt < -5000).sum()), 날=len(usdt), 처음=str(usdt[usdt < -5000].index[0].date()) if (usdt < -5000).any() else None)
    for k, v in r4.items():
        print(f"④ {k:26s} | USDT 잔고 합의 가장 깊은 값 {v['가장깊음']:>10,.0f} · −5,000 아래인 날 {v['문턱아래날']}/{v['날']}" + (f" (처음 {v['처음']})" if v["처음"] else ""))
    c4 = r4["숏 없이 · 달 · 1416"]["문턱아래날"] == 0 and r4["숏과 함께 · 달 · 1416"]["문턱아래날"] == 0
    out["문턱"] = r4
    conds = {"① 주기": bool(c1), "② 증거금 여유": bool(c2), "③ 36칸": bool(c3), "④ 문턱(지금 예산)": bool(c4)}
    n = sum(conds.values())
    verdict = "굳다 — 선물만으로 가는 둘째 길의 후보(구현 방식)" if n == 4 else f"굳지 않다({n}/4)"
    print(f"조건: {conds} → {verdict}")
    out.update(조건=conds, 판정=verdict)
    (C.OUT / "loop88.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
