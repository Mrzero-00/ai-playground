"""LOOP.md 35회차: 변동성 배수 굳기 1 — 이웃 값 42칸 · 고치는 문턱 · 이득이 나오는 곳(줄이기만/키우기만/롱만/숏만).
사용법: python3 scripts/lab/loop35.py   → data/lab/loop35.json
"""
import json
from datetime import datetime

import numpy as np

import common as C
import futkit as FK
import loopkit as K

TG = (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0)
NS = (10, 20, 30, 60, 90, 120)
F1 = dict(찾는=1.00, 확인=1.06, 견고성확인=0.95)


def kpath(d, target, n, kmax=3.0, kmin=0.25, band=0.25):
    sig = (np.log(d.close).diff().rolling(n).std() * np.sqrt(365)).to_numpy()
    out, cur = np.ones(len(d)), 1.0
    for i in range(len(d)):
        if np.isfinite(sig[i]) and sig[i] > 0:
            raw = min(kmax, max(kmin, target / sig[i]))
            if abs(raw - cur) >= band:
                cur = min(kmax, max(kmin, round(raw * 4) / 4)) if band >= 0.25 else raw
        out[i] = cur
    return out


def legs(d, kl, ks):
    e = d.ens.fillna(0.0).to_numpy()
    return kl * e - ks * np.where(d.g.to_numpy() < 0, 1 - e, 0.0)


def run(P, mk, leg="둘"):
    xs = {}
    for s, p in P.items():
        k = mk(p[0])
        one = np.ones(len(k))
        xs[s] = legs(p[0], k if leg in ("둘", "롱") else one, k if leg in ("둘", "숏") else one)
    ev, ex, liq = FK.runf(P, xs)
    hv = FK.runf(P, xs, "견고성")[0]
    i0 = {s: int(np.searchsorted(p[0].index, K.START)) for s, p in P.items()}
    return dict(기본=ev, 견고성=hv, 청산=liq, 회전=ex["회전연"], 평균k=float(np.mean([mk(p[0])[i0[s]:].mean() for s, p in P.items()])))


def brief(r):
    ev = r["기본"]
    return (f"평균 k {r['평균k']:.2f} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['샤프']:.2f} | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}%"
            f" | 견고성 확인 {r['견고성']['확인 기간']['샤프']:.2f} | 회전 {r['회전']:.0f} | 청산 {r['청산'] or '없음'}")


def main():
    P = FK.load()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "격자": {}, "문턱": {}, "곳": {}}
    G = {}
    print("== (가) 이웃 값: 칸마다 찾는 기간 샤프 / 확인 기간 샤프 / 전체 배 · 낙폭 (행 σ*, 열 N)")
    for tg in TG:
        row = []
        for n in NS:
            r = run(P, lambda d: kpath(d, tg, n))
            G[(tg, n)] = r
            out["격자"][f"{tg:g}|{n}"] = r
            ev = r["기본"]
            row.append(f"{ev['찾는 기간']['샤프']:.2f}/{ev['확인 기간']['샤프']:.2f}/{ev['전체']['배']:.0f}배·{ev['전체']['MDD'] * 100:.0f}%")
        print(f"σ* {tg * 100:3.0f}% | " + " | ".join(row), flush=True)
    both = [k for k, r in G.items() if r["기본"]["찾는 기간"]["샤프"] > F1["찾는"] and r["기본"]["확인 기간"]["샤프"] > F1["확인"]]
    hboth = [k for k, r in G.items() if r["견고성"]["확인 기간"]["샤프"] > F1["견고성확인"]]
    cs = sorted(r["기본"]["확인 기간"]["샤프"] for r in G.values())
    fs = sorted(r["기본"]["찾는 기간"]["샤프"] for r in G.values())
    share = len(both) / len(G)
    read = "값에 굳다" if share > 0.8 else ("대체로 그렇다" if share >= 0.5 else "값에 기댄다")
    liqn = sum(1 for r in G.values() if r["청산"])
    print(f"두 기간 모두 F1 위: {len(both)}/{len(G)} ({share * 100:.0f}%) → {read} · 견고성 비용 확인 기간 F1 위 {len(hboth)}/{len(G)} · 확인 기간 샤프 가운데 {np.median(cs):.2f} ({cs[0]:.2f} ~ {cs[-1]:.2f}) · 찾는 기간 가운데 {np.median(fs):.2f} ({fs[0]:.2f} ~ {fs[-1]:.2f}) · 지금 봇(1.14) 위 {sum(c > 1.14 for c in cs)}칸 · 청산 난 칸 {liqn}")
    out["요약"] = dict(두기간=len(both), 칸=len(G), 읽기=read, 견고성=len(hboth), 확인가운데=float(np.median(cs)), 찾는가운데=float(np.median(fs)), 청산칸=liqn,
                     아래칸=[f"{a:g}|{b}" for a, b in G if (a, b) not in both])
    print("F1 아래인 칸:", out["요약"]["아래칸"])
    print("== (나) 고치는 문턱")
    for tg, n in ((0.6, 60), (0.4, 20)):
        for band in (0.25, 0.5, 0.1):
            r = run(P, lambda d: kpath(d, tg, n, band=band))
            out["문턱"][f"{tg:g}|{n}|{band:g}"] = r
            print(f"σ* {tg * 100:.0f}% · N {n} · 문턱 {band:g} | {brief(r)}", flush=True)
    print("== (다) 이득이 나오는 곳")
    for tg, n in ((0.6, 60), (0.4, 20)):
        for lab, mk, leg in (("둘 다(그대로)", lambda d: kpath(d, tg, n), "둘"), ("줄이기만 k ≤ 1", lambda d: kpath(d, tg, n, kmax=1.0), "둘"), ("키우기만 k ≥ 1", lambda d: kpath(d, tg, n, kmin=1.0), "둘"),
                             ("롱 다리에만", lambda d: kpath(d, tg, n), "롱"), ("숏 다리에만", lambda d: kpath(d, tg, n), "숏")):
            r = run(P, mk, leg)
            out["곳"][f"{tg:g}|{n}|{lab}"] = r
            print(f"σ* {tg * 100:.0f}% · N {n} · {lab:12s} | {brief(r)} | 해 " + " ".join(f"{v * 100:+.0f}" for v in r["기본"]["해"].values()), flush=True)
    (C.OUT / "loop35.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
