"""LOOP.md 134회차: 코인 마진 꼴을 실제 수수료(테이커 0.05%)로 — 현물 봇(실제 0.10%)과의 순서.
사용법: python3 scripts/lab/loop134.py   → data/lab/loop134.json
"""
import json
from datetime import datetime

import numpy as np

import common as C
import futkit as FK
import loop79 as L79
import loopkit as K

S0 = L79.S0
COSTS = {"가정(현물 0.15% · 선물 0.10%)": (0.0010, 0.0015), "실제(현물 0.10% · 선물 0.05%)": (0.0005, 0.0010)}


def main():
    P = FK.load()
    FR = {s: L79.coinm_frame(s, P[s][0]) for s in P}
    e = {s: pk[0].ens.fillna(0.0).to_numpy() for s, pk in P.items()}
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    for cn, (fc, sc) in COSTS.items():
        forms = {"현물 봇(숏 없음)": lambda s: K.sim(P[s], fc, sc, start=S0, short_t=np.zeros(len(e[s])))[0], "코인 마진 꼴": lambda s: L79.coinm(FR[s], e[s], fc)[0],
                 "지금 봇(현물 + 숏)": lambda s: K.sim(P[s], fc, sc, start=S0)[0], "코인 마진 꼴 + 숏": lambda s: L79.coinm(FR[s], FK.target(P[s][0]), fc)[0]}
        row = {}
        for name, fn in forms.items():
            sp = L79.spans(sum(fn(s) for s in P) / 2)
            row[name] = dict(sp["전체"], 찾는=sp["찾는 기간"]["샤프"], 확인=sp["확인 기간"]["샤프"])
            print(f"{cn} · {name:14s} | {row[name]['배']:5.1f}배 · 연 {row[name]['연'] * 100:+.1f}% · 샤프 {row[name]['샤프']:.3f} · 낙폭 {row[name]['낙폭'] * 100:.0f}% · 찾는 {row[name]['찾는']:.2f} · 확인 {row[name]['확인']:.2f}", flush=True)
        out["rows"][cn] = row
    r = out["rows"]["실제(현물 0.10% · 선물 0.05%)"]
    ok = all(r[a][k] > r[b][k] for a, b in (("코인 마진 꼴", "현물 봇(숏 없음)"), ("코인 마진 꼴 + 숏", "지금 봇(현물 + 숏)")) for k in ("배", "샤프"))
    g = out["rows"]["가정(현물 0.15% · 선물 0.10%)"]
    print(f"코인 마진 꼴 − 현물 봇(연 수익): 가정 {(g['코인 마진 꼴']['연'] - g['현물 봇(숏 없음)']['연']) * 100:+.1f}%p → 실제 {(r['코인 마진 꼴']['연'] - r['현물 봇(숏 없음)']['연']) * 100:+.1f}%p | 숏과 함께: 가정 {(g['코인 마진 꼴 + 숏']['연'] - g['지금 봇(현물 + 숏)']['연']) * 100:+.1f}%p → 실제 {(r['코인 마진 꼴 + 숏']['연'] - r['지금 봇(현물 + 숏)']['연']) * 100:+.1f}%p")
    read = "드는 방식의 순서는 실제 비용에서도 그대로" if ok else "실제 비용에서는 순서가 뒤집힌다"
    print("읽기: " + read)
    out["읽기"] = read
    (C.OUT / "loop134.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
