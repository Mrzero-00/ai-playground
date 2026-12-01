"""LOOP.md 12회차: 추적 손절을 봇이 직접 따라갈 때의 확인 간격. 사용법: python3 scripts/lab/loop12.py → data/lab/loop12.json"""
import json
from datetime import datetime

import common as C
import loopkit as K

MODES = {"C0 계속 따라감": {}, "R1 주문 · 1시간마다 고침": dict(upd=tuple(range(0, 1440, 60))), "R4 주문 · 4시간마다 고침": dict(upd=tuple(range(0, 1440, 240))),
         "RB 주문 · 봇이 도는 네 번": dict(upd=(0, 240, 480, 720)), "RD 주문 · 하루 한 번": dict(upd=(0,)),
         "P1 확인만 · 1시간마다": dict(upd=tuple(range(0, 1440, 60)), poll=True), "P4 확인만 · 4시간마다": dict(upd=tuple(range(0, 1440, 240)), poll=True)}


def port(M, cost, **kw):
    fc, sc = K.COSTS[cost]
    res = [K.sim(p, fc, sc, **kw) for p in M.values()]
    return sum(r[0] for r in res) / len(res), sum(r[1]["추적"] for r in res)


def main():
    P = K.load()
    M = {}
    for s in P:
        d = P[s][0].copy()
        M[s] = K.intraday_pack(d, K.spot1m(s))
    v0 = K.evaluate(port(M, "기본")[0])
    out = {"made": datetime.now().isoformat(timespec="seconds"), "V0": v0, "rows": {}}
    print(f"V0 | 전체 {v0['전체']['배']:.1f}배 {v0['전체']['샤프']:.2f} | 확인 {v0['확인 기간']['배']:.2f}배 {v0['확인 기간']['샤프']:.2f}")
    for w in (0.07, 0.10):
        base = None
        for name, kw in MODES.items():
            eq, n = port(M, "기본", trail=w, **kw)
            ev, hv = K.evaluate(eq), K.evaluate(port(M, "견고성", trail=w, **kw)[0])
            base = base or ev["전체"]["배"]
            ok = bool(ev["확인 기간"]["샤프"] >= v0["확인 기간"]["샤프"] and ev["확인 기간"]["배"] >= v0["확인 기간"]["배"])
            out["rows"][f"{w * 100:g}% · {name}"] = dict(기본=ev, 견고성=hv, 추적횟수=n, C0대비=ev["전체"]["배"] / base, 확인기간V0이상=ok)
            print(f"추적 {w * 100:g}% · {name:20s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% (C0 의 {ev['전체']['배'] / base * 100:.0f}%) | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f}"
                  f" | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}% | 견고성 확인 {hv['확인 기간']['배']:.2f}배 {hv['확인 기간']['샤프']:.2f} | 추적 {n}번 | 확인 기간 V0 이상 {ok}", flush=True)
    (C.OUT / "loop12.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
