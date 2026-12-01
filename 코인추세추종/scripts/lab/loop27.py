"""LOOP.md 27회차: 판단(00:00 UTC 종가)과 체결(실전 00:07) 사이의 값 — 지난 현물 1분봉으로 잰 지연 비용.
새 매매 규칙이 아니라 측정이다. 사용법: python3 scripts/lab/loop27.py   → data/lab/loop27.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K

KS = (1, 3, 5, 7, 10, 15, 30, 60, 120, 240)
SPLIT = pd.Timestamp("2024-01-01")


def events(sym, d):
    """거래일마다 (시각, 묶음, 방향, 크기)와 날마다의 k분 뒤 값 비율 표."""
    px = K.spot1m(sym).open
    e = d.ens.fillna(0.0).to_numpy()
    s = np.where(d.g.to_numpy() < 0, 1 - e, 0.0)
    i0 = int(np.searchsorted(d.index, pd.Timestamp(K.START))) - 1
    t0 = d.index[i0:] + pd.Timedelta(days=1)  # 일봉 i 의 종가 시각
    p0 = px.reindex(t0).to_numpy()
    mv = {k: px.reindex(t0 + pd.Timedelta(minutes=k)).to_numpy() / p0 - 1 for k in KS}
    prev = np.sign(d.close.pct_change().to_numpy()[i0:])
    rows, traded = [], np.zeros(len(t0), bool)
    for j in range(1, len(t0)):
        i = i0 + j
        de, ds = e[i] - e[i - 1], s[i] - s[i - 1]
        got = []
        if de:
            got.append(("현물 매수" if de > 0 else "현물 매도", np.sign(de), abs(de)))
        if ds:
            got.append(("숏 잡기" if ds > 0 else "숏 갚기", -np.sign(ds), abs(ds)))
        net = de - ds
        if got and abs(net) > 1e-12:
            got.append(("전체(순 방향)", np.sign(net), abs(net)))
        for name, sign, w in got:
            rows.append(dict(sym=sym, t=t0[j], 묶음=name, sign=sign, w=w, **{f"k{k}": sign * mv[k][j] for k in KS}))
        traded[j] = bool(got)
    quiet = pd.DataFrame({"t": t0, "sym": sym, "거래일": traded, **{f"k{k}": prev * mv[k] for k in KS}}).iloc[1:]
    return pd.DataFrame(rows), quiet


def summ(x, w=None):
    x = np.asarray(x, float)
    ok = np.isfinite(x)
    x = x[ok]
    if len(x) < 3:
        return dict(n=int(len(x)))
    w = np.ones(len(x)) if w is None else np.asarray(w, float)[ok]
    return dict(n=int(len(x)), 평균=float(x.mean()), 가중평균=float((x * w).sum() / w.sum()), 가운데=float(np.median(x)),
                t=float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))), 양수=float((x > 0).mean()), p95=float(np.quantile(x, 0.95)), 최대=float(x.max()))


def spans(df):
    return {"전체": df, "찾는 기간": df[df.t < SPLIT], "확인 기간": df[df.t >= SPLIT]}


def bp(v):
    return f"{v * 1e4:+6.1f}"


def main():
    P = K.load()
    ev, qu = zip(*(events(sym, p[0]) for sym, p in P.items()))
    ev, qu = pd.concat(ev), pd.concat(qu)
    out = {"made": datetime.now().isoformat(timespec="seconds"), "KS": KS, "묶음": {}, "지연": {}, "코인": {}, "견줌": {}}
    print("== 7분 지연 비용(bp, 양수 = 늦어서 손해) — 묶음 × 기간")
    for name in ("전체(순 방향)", "현물 매수", "현물 매도", "숏 잡기", "숏 갚기"):
        g = ev[ev.묶음 == name]
        out["묶음"][name] = {}
        for sp, x in spans(g).items():
            r = summ(x.k7, x.w)
            out["묶음"][name][sp] = r
            if r["n"] >= 3:
                print(f"{name:10s} {sp:6s} n {r['n']:4d} | 평균 {bp(r['평균'])} · 가중 {bp(r['가중평균'])} · 가운데 {bp(r['가운데'])} · t {r['t']:+.2f} · 양수 {r['양수'] * 100:3.0f}% · 95% {bp(r['p95'])} · 최대 {bp(r['최대'])}")
    print("== 지연 k분에 따른 모양(전체 묶음, 가중 평균 bp · t)")
    g = ev[ev.묶음 == "전체(순 방향)"]
    for k in KS:
        row = {sp: summ(x[f"k{k}"], x.w) for sp, x in spans(g).items()}
        out["지연"][k] = row
        print(f"k {k:3d}분 | " + " | ".join(f"{sp} {bp(r['가중평균'])} (t {r['t']:+.2f})" for sp, r in row.items()))
    print("== 코인별 7분(전체 묶음)")
    for sym in P:
        row = {sp: summ(x.k7, x.w) for sp, x in spans(g[g.sym == sym]).items()}
        out["코인"][sym] = row
        print(f"{sym} | " + " | ".join(f"{sp} n {r['n']} {bp(r['가중평균'])} (t {r['t']:+.2f})" for sp, r in row.items()))
    print("== 한 해에 평가액의 몇 %(현물 · 숏 다리 사건의 Σ 크기 × 비용 ÷ 햇수, 두 코인 평균)")
    legs = ev[ev.묶음 != "전체(순 방향)"]
    for sp, x in spans(legs).items():
        yrs = (x.t.max() - x.t.min()).days / 365.25
        drag = (x.w * x.k7).sum() / 2 / yrs
        turn = x.w.sum() / 2 / yrs
        out["견줌"][f"한 해 {sp}"] = dict(지연비용=float(drag), 회전=float(turn), 슬리피지가정=float(turn * 0.0005))
        print(f"{sp}: 지연 비용 연 {drag * 100:+.2f}% · 회전 연 {turn:.1f}배 · 슬리피지 가정(0.05%)이 뜻하는 값 연 {turn * 0.05:.2f}%")
    print("== 견줌: 전날 수익의 부호로 방향을 붙인 7분(이어짐이면 +)")
    for lab, x in (("거래 없는 날", qu[~qu.거래일]), ("거래일", qu[qu.거래일])):
        row = {sp: summ(y.k7) for sp, y in spans(x).items()}
        out["견줌"][lab] = row
        print(f"{lab} | " + " | ".join(f"{sp} n {r['n']} {bp(r['평균'])} (t {r['t']:+.2f})" for sp, r in row.items()))
    a, b = out["묶음"]["전체(순 방향)"]["찾는 기간"], out["묶음"]["전체(순 방향)"]["확인 기간"]
    if all(r["가중평균"] > 0.0005 and r["t"] >= 2 for r in (a, b)):
        read = "지연이 슬리피지 가정보다 비싸다"
    elif all(r["가중평균"] < -0.0005 and r["t"] <= -2 for r in (a, b)):
        read = "늦게 체결하는 편이 유리했다"
    else:
        read = "7분 지연은 가정 안"
    out["읽기"] = read
    print("읽기:", read)
    (C.OUT / "loop27.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
