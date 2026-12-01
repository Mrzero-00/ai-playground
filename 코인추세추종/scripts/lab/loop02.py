"""LOOP.md 2회차: 추적 손절 굳기 확인 — (가) 폭 (나) 봉 안 순서 (다) 코인 10개 (라) ATR 배수. 사용법: python3 scripts/lab/loop02.py → data/lab/loop02.json"""
import json
from datetime import datetime

import numpy as np

import common as C
import loopkit as K

ALTS = ["BNB", "XRP", "ADA", "LTC", "TRX", "ETC", "LINK", "DOGE", "XLM", "SOL"]
WIDTHS = (0.03, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.12, 0.15)
KS = (1.0, 1.5, 2.0, 2.5, 3.0)


def line(ev):
    return " | ".join(f"{n} {ev[n]['배']:6.2f}배 {ev[n]['샤프']:.2f} {ev[n]['MDD'] * 100:.0f}%" for n in ("전체", "찾는 기간", "확인 기간"))


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    P = K.load()
    # (가) 폭 · (라) ATR 배수
    rows = {}
    for name, kw in [("V0", {})] + [(f"추적 {w * 100:g}%", dict(trail=w)) for w in WIDTHS] + [(f"추적 ATR × {k:g}", dict(trail_atr=k)) for k in KS]:
        ev, cnt, _, coins = K.run(P, **kw)
        rows[name] = dict(기본=ev, 견고성=K.run(P, cost="견고성", **kw)[0], 횟수=cnt, 코인=coins)
        print(f"{name:14s} {line(ev)} | 견고성 확인 {rows[name]['견고성']['확인 기간']['배']:.2f}배 {rows[name]['견고성']['확인 기간']['샤프']:.2f} | 추적 {cnt['추적']} 신호 {cnt['신호정리']} | BTC {coins['BTC']:.1f} ETH {coins['ETH']:.1f}", flush=True)
    v0 = rows["V0"]["기본"]
    flat = {f"{w * 100:g}%": all(rows[f"추적 {w * 100:g}%"]["기본"][s]["샤프"] > v0[s]["샤프"] and rows[f"추적 {w * 100:g}%"]["기본"][s]["배"] > v0[s]["배"] for s in ("찾는 기간", "확인 기간")) for w in (0.06, 0.07, 0.08, 0.09, 0.10, 0.12)}
    kbest = max(KS, key=lambda k: rows[f"추적 ATR × {k:g}"]["기본"]["찾는 기간"]["샤프"])
    a, b = rows[f"추적 ATR × {kbest:g}"]["기본"]["확인 기간"], rows["추적 8%"]["기본"]["확인 기간"]
    out.update(폭=rows, 폭에굳다=flat, 폭판정=all(flat.values()), ATR고른k=kbest, ATR이8보다나음=bool(a["샤프"] > b["샤프"] and a["배"] > b["배"]))
    print("(가) 6 ~ 12% 가 두 기간 모두 V0 보다 나은가:", flat, "→", out["폭판정"])
    print(f"(라) 찾는 기간에서 고른 k = {kbest:g} · 확인 기간 {a['배']:.2f}배 {a['샤프']:.2f} (추적 8% {b['배']:.2f}배 {b['샤프']:.2f}) → ATR 이 낫다 {out['ATR이8보다나음']}")
    # (나) 봉 안 순서: 2022-01-01 시작, 무기한 1시간봉 대 현물 1분봉
    fc, sc = K.COSTS["기본"]
    order = {}
    for s in ("BTC", "ETH"):
        m1 = K.intraday_pack(P[s][0], K.spot1m(s))
        for nm, pack in (("1시간봉", P[s]), ("1분봉", m1)):
            for cell, kw in (("V0", {}), ("추적 8%", dict(trail=0.08)), ("추적 10%", dict(trail=0.10))):
                eq, cnt, _ = K.sim(pack, fc, sc, start="2022-01-01", **kw)
                order[f"{s} · {cell} · {nm}"] = dict(K.stats(eq), 추적=cnt["추적"])
    for cell in ("V0", "추적 8%", "추적 10%"):
        for nm in ("1시간봉", "1분봉"):
            port = np.mean([order[f"{s} · {cell} · {nm}"]["배"] for s in ("BTC", "ETH")])
            print(f"(나) 2022 시작 {cell:8s} {nm}: 묶음 {port:.3f}배 · BTC {order[f'BTC · {cell} · {nm}']['배']:.3f} ETH {order[f'ETH · {cell} · {nm}']['배']:.3f} · 추적 {order[f'BTC · {cell} · {nm}']['추적'] + order[f'ETH · {cell} · {nm}']['추적']}번", flush=True)
    h, m = (np.mean([order[f"{s} · 추적 8% · {nm}"]["배"] for s in ("BTC", "ETH")]) for nm in ("1시간봉", "1분봉"))
    out.update(봉안순서=order, 봉안차이=float(m / h - 1), 봉안판정=bool(abs(m / h - 1) <= 0.05))
    print(f"(나) 추적 8%: 1분봉이 1시간봉보다 {(m / h - 1) * 100:+.1f}% → 믿는다 {out['봉안판정']}")
    # (다) 코인 10개(현물로 선물을 대신, 펀딩 0), 2022-01-01 시작. 같은 어림을 BTC · ETH 에도.
    alt = {}
    for s in ["BTC", "ETH"] + ALTS:
        pack = K.spot_pack(s)
        alt[s] = {}
        for cell, kw in (("V0", {}), ("추적 8%", dict(trail=0.08)), ("추적 10%", dict(trail=0.10))):
            eq, cnt, _ = K.sim(pack, fc, sc, start="2022-01-01", **kw)
            alt[s][cell] = dict(K.stats(eq), 추적=cnt["추적"], 숏인날=cnt["숏인날"])
        print(f"(다) {s:5s} " + " | ".join(f"{c} {alt[s][c]['배']:.2f}배 {alt[s][c]['샤프']:.2f} {alt[s][c]['MDD'] * 100:.0f}%" for c in alt[s]) + f" | 추적 {alt[s]['추적 8%']['추적']}번", flush=True)
    win = {c: sum(alt[s][c]["배"] >= alt[s]["V0"]["배"] and alt[s][c]["샤프"] >= alt[s]["V0"]["샤프"] for s in ALTS) for c in ("추적 8%", "추적 10%")}
    out.update(알트=alt, 알트이긴수=win, 알트판정=bool(win["추적 8%"] >= 7))
    print("(다) 코인 10개 중 V0 이상인 수:", win, "→", out["알트판정"], "· 중앙값 V0", round(float(np.median([alt[s]['V0']['배'] for s in ALTS])), 2), "추적 8%", round(float(np.median([alt[s]['추적 8%']['배'] for s in ALTS])), 2))
    out["종합"] = bool(out["폭판정"] and out["봉안판정"] and out["알트판정"])
    (C.OUT / "loop02.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("종합:", "굳은 후보" if out["종합"] else "어긋난 곳 있음")


if __name__ == "__main__":
    main()
