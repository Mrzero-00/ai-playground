"""LOOP.md 7회차: 숏을 어디에 잡나 — 알트 숏. 사용법: python3 scripts/lab/loop07.py → data/lab/loop07.json"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K
from regime3 import hyst, ztrail

ALTS = ["BNB", "XRP", "ADA", "LTC", "TRX", "ETC", "LINK", "DOGE", "XLM", "SOL"]
BIG, REST = ["BNB", "XRP", "SOL", "DOGE", "ADA"], ["LTC", "TRX", "ETC", "LINK", "XLM"]
CELLS = ["A0 자기 코인(확인)", "B1 알트 10개", "B2 거래 많은 5개", "B3 나머지 5개", "C1 자기 절반 + 알트 10개 절반", "D1 하락장인 알트만", "D2 30일 가장 약한 3개", "D3 30일 가장 오른 3개"]


def alt_data(idx):
    """알트 무기한 일 수익 · 하루 펀딩 · 판별기 하락장 여부 · 지난 30일 수익 (날짜 × 코인)."""
    R, Fd, G, M = {}, {}, {}, {}
    for s in ALTS:
        c = pd.read_csv(C.ML / f"perp_{s}.csv", parse_dates=["date"], index_col="date").close.astype(float)
        f = pd.read_csv(C.ML / f"funding_{s}.csv", parse_dates=["time"])
        day = (f.time - pd.Timedelta(seconds=1)).dt.tz_localize(None).dt.normalize()
        R[s], Fd[s] = c.pct_change(), f.groupby(day).rate.sum()
        G[s], M[s] = pd.Series(hyst(ztrail(c, 30)), index=c.index) < 0, c / c.shift(30) - 1
    fr = lambda x, fill=None: pd.DataFrame(x).reindex(idx)
    return fr(R), fr(Fd).fillna(0.0), fr(G).astype("boolean").fillna(False).astype(bool), fr(M)


def weights(cell, A, own_bear_ok=True):
    """그날 종가에 정하는 바스켓 비중(날짜 × [알트 10 + '자기']). 다음 날 수익에 쓴다."""
    R, Fd, G, M = A
    live = R.notna().shift(-1, fill_value=False) & R.notna()  # 오늘도 내일도 값이 있는 코인(상장 뒤)
    W = pd.DataFrame(0.0, index=R.index, columns=ALTS + ["자기"])
    if cell.startswith("A0"):
        W["자기"] = 1.0
        return W
    if cell[0] in "BC":
        pick = {"B1": ALTS, "B2": BIG, "B3": REST, "C1": ALTS}[cell[:2]]
        m = live[pick].astype(float)
    elif cell.startswith("D1"):
        m = (live & G).astype(float)
    else:
        rk = M.where(live).rank(axis=1, ascending=cell.startswith("D2"), method="first")
        m = (rk <= 3).astype(float)
    n = m.sum(axis=1)
    W[m.columns] = m.div(n.where(n > 0), axis=0).fillna(0.0)
    W["자기"] = (n == 0).astype(float)
    if cell.startswith("C1"):
        W[ALTS] *= 0.5
        W["자기"] = 1 - W[ALTS].sum(axis=1)
    return W


def index(cell, d, A, fc):
    R, Fd = A[0].copy(), A[1].copy()
    R["자기"], Fd["자기"] = d.close.pct_change(), d.fund
    W = weights(cell, A)
    Wp = W.shift().fillna(0.0)  # 어제 정한 비중으로 오늘 수익
    Wp.loc[Wp.sum(axis=1) == 0, "자기"] = 1.0
    r = (Wp * R.fillna(0.0)).sum(axis=1) + fc * W.diff().abs().sum(axis=1).shift().fillna(0.0)  # 구성 바뀐 만큼 비용(숏에는 값이 오르는 것과 같다)
    return (1 + r).cumprod().to_numpy(), (Wp * Fd.fillna(0.0)).sum(axis=1).to_numpy(), float(W.diff().abs().sum(axis=1)[d.index >= "2020-01-01"].sum())


def port(P, A, cost, cell=None):
    fc, sc = K.COSTS[cost]
    eqs, turn = [], 0.0
    for s, p in P.items():
        kw = {}
        if cell:
            kw["short_px"], kw["short_fund"], tn = index(cell, p[0], A[s], fc)
            turn += tn
        eqs.append(K.sim(p, fc, sc, **kw)[0])
    return sum(eqs) / len(eqs), turn / len(P)


def main():
    P = K.load()
    A = {s: alt_data(p[0].index) for s, p in P.items()}
    v0, v0h = K.evaluate(port(P, A, "기본")[0]), K.evaluate(port(P, A, "견고성")[0])
    rows = {}
    for cell in CELLS:
        eq, turn = port(P, A, "기본", cell)
        ev, hv = K.evaluate(eq), K.evaluate(port(P, A, "견고성", cell)[0])
        rows[cell] = dict(기본=ev, 견고성=hv, 구성바뀜=turn)
        print(f"{cell:26s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} {ev['찾는 기간']['MDD'] * 100:.0f}% | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}%"
              f" | 견고성 확인 {hv['확인 기간']['배']:.2f}배 {hv['확인 기간']['샤프']:.2f} | 해 " + " ".join(f"{x * 100:+.0f}" for x in ev["해"].values()), flush=True)
    print(f"{'V0':26s} | 전체 {v0['전체']['배']:5.1f}배 {v0['전체']['샤프']:.2f} {v0['전체']['MDD'] * 100:.0f}% | 찾는 {v0['찾는 기간']['배']:5.2f}배 {v0['찾는 기간']['샤프']:.2f} | 확인 {v0['확인 기간']['배']:.2f}배 {v0['확인 기간']['샤프']:.2f} {v0['확인 기간']['MDD'] * 100:.0f}% | 견고성 확인 {v0h['확인 기간']['배']:.2f}배 {v0h['확인 기간']['샤프']:.2f} | 해 " + " ".join(f"{x * 100:+.0f}" for x in v0["해"].values()))
    cand = CELLS[1:]
    ge = lambda x, s: x["기본"][s]["샤프"] >= v0[s]["샤프"] and x["기본"][s]["배"] >= v0[s]["배"]
    both = [c for c in cand if ge(rows[c], "찾는 기간") and ge(rows[c], "확인 기간")]
    pick = max(cand, key=lambda c: rows[c]["기본"]["찾는 기간"]["샤프"])
    a, b = rows[pick]["기본"]["확인 기간"], v0["확인 기간"]
    ok = bool(len(both) >= 4 and a["샤프"] > b["샤프"] and a["배"] >= b["배"] and a["MDD"] >= b["MDD"] - 0.05 and rows[pick]["견고성"]["확인 기간"]["샤프"] > v0h["확인 기간"]["샤프"])
    # 참고: 하락장인 날의 숏 물건 하루 수익(몫의 코인이 하락장일 때)
    ref = {}
    for s, p in P.items():
        d = p[0]
        bear = (d.g < 0).shift().fillna(False) & (d.index >= "2020-01-01")
        ref[s] = {"자기": float(d.close.pct_change()[bear].mean()), "알트 10개 평균": float(A[s][0][bear].mean(axis=1).mean()), "날 수": int(bear.sum())}
    out = {"made": datetime.now().isoformat(timespec="seconds"), "V0": v0, "rows": rows, "두 기간 모두 V0 이상": both, "고른 칸": pick, "통과": ok, "하락장인 날 하루 수익": ref}
    (C.OUT / "loop07.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("두 기간 모두 V0 이상:", both or "없음", "| 고른 칸:", pick, f"→ 확인 {a['배']:.2f}배 {a['샤프']:.2f} (V0 {b['배']:.2f}배 {b['샤프']:.2f}) →", "통과" if ok else "기각")
    print("하락장인 날의 하루 수익(숏에는 − 가 이익):", {s: {k: (round(v * 100, 3) if k != "날 수" else v) for k, v in r.items()} for s, r in ref.items()})


if __name__ == "__main__":
    main()
