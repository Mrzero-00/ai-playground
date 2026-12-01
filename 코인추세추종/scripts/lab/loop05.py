"""LOOP.md 5회차: 횡보장 박스권을 쉬는 돈으로. 사용법: python3 scripts/lab/loop05.py → data/lab/loop05.json"""
import json
from datetime import datetime

import numpy as np

import common as C
import loopkit as K

GRID = [(n, k, side) for n in (10, 20, 30) for k in (1.5, 2.0, 2.5) for side in ("양쪽", "롱만", "숏만")]


def port(packs, cost, box=None, **kw):
    fc, sc = K.COSTS[cost]
    eqs, cnt = [], 0
    for p in packs.values():
        tg = {}
        if box:
            tg["spot_t"], tg["short_t"] = K.box_targets(p[0], *box)
        eq, c, _ = K.sim(p, fc, sc, **tg, **kw)
        eqs.append(eq)
        cnt += c["숏인날"]
    return sum(eqs) / len(eqs), cnt


def boxdays(P, box):
    out = []
    for p in P.values():
        d = p[0]
        sp, sh = K.box_targets(d, *box)
        k = d.index >= "2019-12-31"
        e, g = d.ens.fillna(0).to_numpy()[k], d.g.to_numpy()[k]
        out.append(((sp[k] > e).mean(), ((sh[k] > 0) & (g == 0)).mean(), (g == 0).mean()))
    return [float(np.mean(x)) for x in zip(*out)]


def main():
    P = K.load()
    v0 = K.evaluate(port(P, "기본")[0])
    v0h = K.evaluate(port(P, "견고성")[0])
    rows = {}
    for box in GRID:
        ev = K.evaluate(port(P, "기본", box)[0])
        bl, bs, sw = boxdays(P, box)
        rows[f"n {box[0]} · k {box[1]:g} · {box[2]}"] = dict(box=box, 기본=ev, 박스롱인날=bl, 박스숏인날=bs)
        print(f"n {box[0]:2d} k {box[1]:g} {box[2]} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} {ev['찾는 기간']['MDD'] * 100:.0f}% | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}% | 박스 롱 {bl * 100:.1f}% 숏 {bs * 100:.1f}% 인 날", flush=True)
    print(f"V0 | 전체 {v0['전체']['배']:.1f}배 {v0['전체']['샤프']:.2f} | 찾는 {v0['찾는 기간']['배']:.2f}배 {v0['찾는 기간']['샤프']:.2f} | 확인 {v0['확인 기간']['배']:.2f}배 {v0['확인 기간']['샤프']:.2f} {v0['확인 기간']['MDD'] * 100:.0f}% | 횡보인 날 {sw * 100:.0f}%")
    pick = max(rows, key=lambda n: rows[n]["기본"]["찾는 기간"]["샤프"])
    r, box = rows[pick], rows[pick]["box"]
    hv = K.evaluate(port(P, "견고성", box)[0])
    a, b = r["기본"]["확인 기간"], v0["확인 기간"]
    ok = bool(a["샤프"] > b["샤프"] and a["배"] >= b["배"] and a["MDD"] >= b["MDD"] - 0.05 and hv["확인 기간"]["샤프"] > v0h["확인 기간"]["샤프"])
    both = sum(all(x["기본"][s]["샤프"] >= v0[s]["샤프"] and x["기본"][s]["배"] >= v0[s]["배"] for s in ("찾는 기간", "확인 기간")) for x in rows.values())
    disc = sum(x["기본"]["찾는 기간"]["샤프"] > v0["찾는 기간"]["샤프"] for x in rows.values())
    val = sum(x["기본"]["확인 기간"]["샤프"] > v0["확인 기간"]["샤프"] for x in rows.values())
    # 추적 7%(1분봉 경로)에 얹기
    M = {s: K.intraday_pack(P[s][0], K.spot1m(s)) for s in P}
    t7, t7b = K.evaluate(port(M, "기본", trail=0.07)[0]), K.evaluate(port(M, "기본", box, trail=0.07)[0])
    with_trail = bool(t7b["확인 기간"]["샤프"] > t7["확인 기간"]["샤프"] and t7b["확인 기간"]["배"] > t7["확인 기간"]["배"])
    out = {"made": datetime.now().isoformat(timespec="seconds"), "V0": v0, "rows": rows, "고른 칸": pick, "고른 칸 견고성": hv, "통과": ok, "두 기간 모두 V0 이상인 칸": both, "찾는 기간 샤프 > V0": disc, "확인 기간 샤프 > V0": val,
           "추적 7%": t7, "추적 7% + 박스": t7b, "추적과 함께": with_trail}
    (C.OUT / "loop05.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"고른 칸: {pick} → 확인 {a['배']:.2f}배 {a['샤프']:.2f} {a['MDD'] * 100:.0f}% (V0 {b['배']:.2f}배 {b['샤프']:.2f}) · 견고성 {hv['확인 기간']['배']:.2f}배 {hv['확인 기간']['샤프']:.2f} (V0 {v0h['확인 기간']['배']:.2f}배 {v0h['확인 기간']['샤프']:.2f}) → {'통과' if ok else '기각'}")
    print(f"27칸 중: 찾는 기간 샤프 > V0 {disc} · 확인 기간 샤프 > V0 {val} · 두 기간 모두 V0 이상 {both}")
    print(f"추적 7%(1분봉) 확인 {t7['확인 기간']['배']:.2f}배 {t7['확인 기간']['샤프']:.2f} 전체 {t7['전체']['배']:.1f}배 → + 박스 확인 {t7b['확인 기간']['배']:.2f}배 {t7b['확인 기간']['샤프']:.2f} 전체 {t7b['전체']['배']:.1f}배 → 함께 {with_trail}")
    print("고른 칸 해마다:", " ".join(f"{x * 100:+.0f}" for x in r["기본"]["해"].values()), "| V0", " ".join(f"{x * 100:+.0f}" for x in v0["해"].values()))


if __name__ == "__main__":
    main()
