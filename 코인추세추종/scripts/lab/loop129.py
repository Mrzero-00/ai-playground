"""LOOP.md 129회차: '신호는 해외 값(바이낸스 현물) · 거래는 원화 값(업비트)' 의 굳기 — U(신호도 업비트) 대 X.
사용법: python3 scripts/lab/loop129.py   → data/lab/loop129.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K
from loop72 import boot_diff
from loop82 import wk_sharpe
from loop122 import late
from loop128 import pack_from

DATA = C.ML.parent
END, LONG0, STD0, SPLIT = "2026-11-22", "2018-05-01", "2020-01-01", "2024-01-01"
SYMS = ("BTC", "ETH")


def sh(r):
    return float(r.mean() / r.std() * np.sqrt(365)) if r.std() > 0 else 0.0


def main():
    raw = {s: pd.read_csv(DATA / f"KRW-{s}.csv", parse_dates=["date"], index_col="date")[["high", "close"]].astype(float) for s in SYMS}
    idx = raw["BTC"].index.intersection(raw["ETH"].index)
    idx = idx[idx <= END]
    up = {s: raw[s].reindex(idx) for s in SYMS}
    bn = {s: pd.read_csv(C.ML / f"spot_{s}.csv", parse_dates=["date"], index_col="date").close.astype(float).reindex(idx).ffill() for s in SYMS}
    PK = {"U": {s: pack_from(up[s].close, up[s].high) for s in SYMS}, "X": {s: pack_from(up[s].close, up[s].high, ens=C.ensemble(bn[s])) for s in SYMS}}

    def sleeve(kind, s, start, cost=0.0010, d=0):
        pk = PK[kind][s]
        return K.sim(pk, 0.0, cost, start=start, spot_t=late(pk[0].ens.fillna(0.0).to_numpy(), d), short_t=np.zeros(len(pk[0])))[0]

    def port(kind, start, cost=0.0010, d=0):
        return sum(sleeve(kind, s, start, cost, d) for s in SYMS) / 2

    def st(eq):
        r = eq.pct_change().dropna()
        return dict(배=float(eq.iloc[-1] / eq.iloc[0]), 샤프=sh(r), 주샤프=float(wk_sharpe(eq)), 낙폭=float((eq / eq.cummax() - 1).min()))

    out = {"made": datetime.now().isoformat(timespec="seconds")}
    ok = {}
    # 1. 우연과 가르기
    r1 = {}
    for name, start, a, b in (("긴 표본 2018-05 ~", LONG0, LONG0, END), ("평소 틀 2020-01 ~", STD0, STD0, END), ("찾는 기간", STD0, STD0, "2023-12-31"), ("확인 기간", STD0, SPLIT, END)):
        u, x = port("U", start).pct_change().dropna()[a:b], port("X", start).pct_change().dropna()[a:b]
        bd = boot_diff(x, u)
        r1[name] = dict(U=sh(u), X=sh(x), 차이=bd)
        print(f"① {name}: 샤프 U {sh(u):.3f} · X {sh(x):.3f} · 차이 {bd['차이']:+.3f} [{bd['아래']:+.3f}, {bd['위']:+.3f}] (+ {bd['양수비율'] * 100:.0f}%)", flush=True)
    ok["① 우연과 가르기"] = r1["긴 표본 2018-05 ~"]["차이"]["아래"] > 0
    out["부트스트랩"] = r1
    # 2. 쓰지 않은 구간
    u, x = st(port("U", LONG0)[:"2019-12-31"]), st(port("X", LONG0)[:"2019-12-31"])
    ok["② 쓰지 않은 구간"] = x["샤프"] > u["샤프"] and x["배"] >= u["배"]
    out["쓰지않은구간"] = dict(U=u, X=x)
    print(f"② 2018-05 ~ 2019-12: U {u['배']:.2f}배 · {u['샤프']:.2f} · {u['낙폭'] * 100:.0f}% | X {x['배']:.2f}배 · {x['샤프']:.2f} · {x['낙폭'] * 100:.0f}%")
    # 평소 틀 표
    U0, X0 = port("U", STD0), port("X", STD0)
    su, sx = st(U0), st(X0)
    out["평소틀"] = dict(U=su, X=sx)
    print(f"   평소 틀: U {su['배']:.1f}배 · {su['샤프']:.2f}(주 {su['주샤프']:.2f}) · {su['낙폭'] * 100:.0f}% | X {sx['배']:.1f}배 · {sx['샤프']:.2f}(주 {sx['주샤프']:.2f}) · {sx['낙폭'] * 100:.0f}%")
    # 3. 코인별
    out["코인"] = {}
    c3 = True
    for s in SYMS:
        u, x = st(sleeve("U", s, STD0)), st(sleeve("X", s, STD0))
        out["코인"][s] = dict(U=u, X=x)
        c3 &= x["샤프"] > u["샤프"]
        print(f"③ {s} 몫: U {u['배']:.1f}배 · {u['샤프']:.2f} · {u['낙폭'] * 100:.0f}% | X {x['배']:.1f}배 · {x['샤프']:.2f} · {x['낙폭'] * 100:.0f}%")
    ok["③ 코인별"] = bool(c3)
    # 4. 늦음
    out["늦음"] = {}
    for d in (1, 2):
        u, x = st(port("U", STD0, d=d)), st(port("X", STD0, d=d))
        out["늦음"][str(d)] = dict(U=u, X=x)
        print(f"④ {d}일 늦음: U {u['배']:.1f}배 · {u['샤프']:.2f} | X {x['배']:.1f}배 · {x['샤프']:.2f}")
    ok["④ 늦음"] = out["늦음"]["1"]["X"]["샤프"] > out["늦음"]["1"]["U"]["샤프"]
    # 5. 비용
    u, x = st(port("U", STD0, cost=0.0025)), st(port("X", STD0, cost=0.0025))
    out["비용025"] = dict(U=u, X=x)
    ok["⑤ 비용 0.25%"] = x["샤프"] > u["샤프"]
    print(f"⑤ 비용 0.25%: U {u['배']:.1f}배 · {u['샤프']:.2f} | X {x['배']:.1f}배 · {x['샤프']:.2f}")
    # 적는 것
    yr = {str(y): (float(g.iloc[-1] / g.iloc[0] - 1), float(X0[g.index].iloc[-1] / X0[g.index].iloc[0] - 1)) for y, g in U0.groupby(U0.index.year) if y >= 2020}
    print("해마다 U · X: " + " | ".join(f"{y} {a * 100:+.0f} · {b * 100:+.0f}%" for y, (a, b) in yr.items()))
    out["해"] = yr
    for s in SYMS:
        eu, ex = PK["U"][s][0].ens.fillna(0.0), PK["X"][s][0].ens.fillna(0.0)
        nxt = up[s].close.pct_change().shift(-1)
        m = (eu.index >= STD0)
        more, less, same = (ex > eu) & m, (ex < eu) & m, (ex == eu) & m
        print(f"   {s}: 신호가 갈린 날 {int((more | less).sum())}/{int(m.sum())}일 — X 가 더 든 날 {int(more.sum())}일의 다음 날 원화 수익(연) {nxt[more].mean() * 365 * 100:+.0f}% · X 가 덜 든 날 {int(less.sum())}일 {nxt[less].mean() * 365 * 100:+.0f}% · 같은 날 {nxt[same].mean() * 365 * 100:+.0f}%")
        out.setdefault("갈린날", {})[s] = dict(더든날=int(more.sum()), 덜든날=int(less.sum()), 더든날수익=float(nxt[more].mean() * 365), 덜든날수익=float(nxt[less].mean() * 365), 같은날수익=float(nxt[same].mean() * 365))
    n = sum(ok.values())
    verdict = "굳다 — 원화 시장에서 봇을 돌릴 때의 덧붙임 후보" if n == 5 else f"굳지 않다({n}/5)"
    print("판정: " + verdict + " | " + " · ".join(f"{k} {'○' if v else '×'}" for k, v in ok.items()))
    out.update(판정=verdict, 기준={k: bool(v) for k, v in ok.items()})
    (C.OUT / "loop129.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
