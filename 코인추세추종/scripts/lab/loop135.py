"""LOOP.md 135회차: 두 코인 몫을 반반으로 되돌리는 날 · 주기 · 벌어짐 기준에 따른 흔들림.
사용법: python3 scripts/lab/loop135.py   → data/lab/loop135.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K

FC, SC = K.COSTS["기본"]


def blend(R, when, cost=SC, drift=None):
    """R 코인 몫의 하루 수익(날짜 × 2). when(날짜, 비중) → 그날 반반으로 되돌릴지. → 평가액 곡선, 되돌린 횟수."""
    w = np.array([0.5, 0.5])
    eq, out, n = 1.0, [], 0
    idx, X = R.index, R.to_numpy()
    for t in range(len(idx)):
        if t > 0 and when(idx[t], w):
            eq *= 1 - cost * np.abs(0.5 - w).sum() / 2
            w = np.array([0.5, 0.5])
            n += 1
        g = w * (1 + X[t])
        eq *= g.sum()
        w = g / g.sum()
        out.append(eq)
    return pd.Series(out, index=idx), n


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    rules = {"되돌리지 않음": lambda d, w: False}
    for day in (1, 8, 15, 22):
        rules[f"달마다 {day}일"] = lambda d, w, day=day: d.day == day
    rules["주마다(월요일)"] = lambda d, w: d.weekday() == 0
    rules["분기마다"] = lambda d, w: d.day == 1 and d.month in (1, 4, 7, 10)
    rules["해마다"] = lambda d, w: d.day == 1 and d.month == 1
    for x in (0.60, 0.65, 0.70):
        rules[f"벌어지면({int(x * 100)}% 넘으면)"] = lambda d, w, x=x: w.max() > x
    reads = {}
    for bn, short in (("숏 없는 봇", False), ("지금 봇", True)):
        eqs = {s: K.sim(pk, FC, SC, **({} if short else dict(short_t=np.zeros(len(pk[0])))))[0] for s, pk in P.items()}
        R = pd.DataFrame({s: q.pct_change().fillna(0.0) for s, q in eqs.items()})[["BTC", "ETH"]]
        row = {}
        for rn, fn in rules.items():
            eq, n = blend(R, fn)
            ev = K.evaluate(eq)
            row[rn] = dict(배=ev["전체"]["배"], 샤프=ev["전체"]["샤프"], MDD=ev["전체"]["MDD"], 찾는=ev["찾는 기간"]["샤프"], 확인=ev["확인 기간"]["샤프"], 횟수=n)
            print(f"{bn} · {rn:18s} | {row[rn]['배']:5.1f}배 · {row[rn]['샤프']:.3f} · {row[rn]['MDD'] * 100:.0f}% · 찾는 {row[rn]['찾는']:.2f} · 확인 {row[rn]['확인']:.2f} · 되돌린 횟수 {n}", flush=True)
        out["rows"][bn] = row
        m = [row[f"달마다 {d}일"]["샤프"] for d in (1, 8, 15, 22)]
        base = row["되돌리지 않음"]["샤프"]
        gain, spread = float(np.mean(m) - base), float(max(m) - min(m))
        reads[bn] = dict(덤=gain, 폭=spread, 모두높음=bool(min(m) > base), 읽기="날짜에 기대지 않는다" if min(m) > base and spread < 0.5 * gain else "되돌리는 날의 운이 섞여 있다")
        print(f"   → 달마다 넷: 샤프 {min(m):.3f} ~ {max(m):.3f}(폭 {spread:.3f}) · 덤 {gain:+.3f} → {reads[bn]['읽기']}")
    out["읽기"] = reads
    (C.OUT / "loop135.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
