"""LOOP.md 101회차: 스테이블코인 공급 숏 거르개(100회차)의 굳기 — 2018 ~ 19 · 가짜 신호 · 과최적화 확률 · 깎은 샤프.
사용법: python3 scripts/lab/loop101.py   → data/lab/loop101.json
"""
import csv
import json
import urllib.request
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop76 as L76
import loop93 as L93
import loop100 as L100
import loopkit as K
from loop15 import GRID, NOW
from regime3 import hyst, ztrail

FC, SC = K.COSTS["기본"]
CM = C.ML / "stable" / "usdt_cm.csv"


def fetch_usdt():
    if CM.exists():
        return
    url = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=usdt&metrics=SplyCur&frequency=1d&start_time=2017-06-01&end_time=2020-03-01&page_size=2000"
    j = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "python-urllib"}), timeout=60))
    with CM.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "usd"])
        for r in j["data"]:
            w.writerow([r["time"][:10], r["SplyCur"]])


def bears(d, cell):
    return hyst(ztrail(d.close, cell[0]).to_numpy(), cell[1], cell[2]) < 0


def up_from(series, index, n=30, shift=0):
    """'줄어듦이 아님' 표시. 등록한 규칙은 증가율이 − 일 때만 숏 — 증가율 0(공급이 그대로)과 자료 없는 날은 줄어듦으로 세지 않는다.
    (첫 실행은 0 인 날도 줄어듦으로 셌다 — USDT 는 계단식이라 2018 ~ 19 의 절반이 0 이었다. 고침.)"""
    g = series / series.shift(n) - 1
    g = g.reindex(pd.date_range(series.index[0], max(index[-1], series.index[-1]))).ffill()
    if shift:
        g = g.shift(shift)
    return ~(g.reindex(index) < 0).to_numpy()


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    # 1. 2018 ~ 2019
    fetch_usdt()
    usdt = pd.read_csv(CM, parse_dates=["date"], index_col="date").usd.astype(float)
    g = usdt / usdt.shift(30) - 1
    print("USDT 공급(십억): " + " · ".join(f"{d} {usdt[:d].iloc[-1] / 1e9:.2f}" for d in ("2018-01-01", "2018-07-01", "2018-10-01", "2018-12-01", "2019-06-01", "2019-12-31")) + f" | 30일 증가율이 − 인 날: 2018 {(g['2018'] < 0).mean() * 100:.0f}% · 2019 {(g['2019'] < 0).mean() * 100:.0f}%")
    r1, ok1 = {}, []
    for sym, a in (("BTC", "2018-01-01"), ("ETH", "2018-03-05")):
        pack = L76.mkpack(L76.series(sym), -0.0003)
        d = pack[0]
        e = d.ens.fillna(0.0).to_numpy()
        bear = bears(d, NOW)
        up = up_from(usdt, d.index)
        z = np.zeros(len(d))
        run = lambda sh: L76.st(K.sim(pack, FC, SC, start=a, spot_t=e, short_t=sh)[0])
        s0, v0, s1 = run(z), run((1 - e) * bear), run((1 - e) * (bear & ~up))
        mv = float(np.median([run((1 - e) * bears(d, c))["배"] for c in GRID]))
        ms = float(np.median([run((1 - e) * (bears(d, c) & ~up))["배"] for c in GRID]))
        m = d.index >= a
        r1[sym] = dict(현물만=s0, V0=v0, S1=s1, V0가운데=mv, S1가운데=ms, 줄어든날=float((~up)[m].mean()), 숏인날=int((bear & ~up)[m].sum()), V0숏인날=int(bear[m].sum()))
        ok1.append(s1["배"] >= s0["배"] and s1["배"] >= v0["배"])
        print(f"① {sym} {a[:7]} ~ 2019-12 | 공급이 주는 날 {(~up)[m].mean() * 100:.0f}% · 숏인 날 {r1[sym]['숏인날']}(거르기 전 {r1[sym]['V0숏인날']}) | 현물만 {s0['배']:.2f}배({s0['샤프']:+.2f}) · V0 {v0['배']:.2f}배({v0['샤프']:+.2f}) · S1 {s1['배']:.2f}배({s1['샤프']:+.2f}) | 36칸 가운데: V0 {mv:.2f}배 · S1 {ms:.2f}배 | 해마다 숏 몫(V0 / S1, %p): " + " · ".join(f"{y} {(v0['해'][y] - s0['해'][y]) * 100:+.0f}/{(s1['해'][y] - s0['해'][y]) * 100:+.0f}" for y in s0["해"]), flush=True)
    c1 = all(ok1)
    out["이전"] = r1
    # 2. 가짜 신호(평소 틀 · 지금 값)
    P = FK.load()

    def port(shift=0, n=30, cell=NOW, mode="S1"):
        eqs = []
        for s, pk in P.items():
            d = pk[0]
            e = d.ens.fillna(0.0).to_numpy()
            bear = bears(d, cell)
            sh = (1 - e) * (bear & ~up_from(L100.SUP, d.index, n, shift)) if mode == "S1" else (np.zeros(len(d)) if mode == "현물만" else (1 - e) * bear)
            eqs.append(K.sim(pk, FC, SC, spot_t=e, short_t=sh)[0])
        return sum(eqs) / 2

    real = K.evaluate(port())
    r2 = {"진짜": dict(배=real["전체"]["배"], 샤프=real["전체"]["샤프"], 확인=real["확인 기간"]["샤프"])}
    print(f"② 진짜 시점 | {real['전체']['배']:.1f}배 · 샤프 {real['전체']['샤프']:.2f} · 확인 {real['확인 기간']['샤프']:.2f}")
    for sft in (-365, -270, -180, -90, 90, 180, 270, 365):
        ev = K.evaluate(port(shift=sft))
        r2[f"{sft:+d}일"] = dict(배=ev["전체"]["배"], 샤프=ev["전체"]["샤프"], 확인=ev["확인 기간"]["샤프"])
        print(f"② 신호를 {sft:+4d}일 밂 | {ev['전체']['배']:5.1f}배 · 샤프 {ev['전체']['샤프']:.2f} · 확인 {ev['확인 기간']['샤프']:.2f}", flush=True)
    fake = [v for k, v in r2.items() if k != "진짜"]
    c2 = all(r2["진짜"]["배"] > v["배"] and r2["진짜"]["샤프"] > v["샤프"] for v in fake)
    out["가짜"] = r2
    # 3. 108칸: 숏 다리의 몫의 깎은 샤프 · 과최적화 확률
    base = port(mode="현물만").pct_change().dropna().to_numpy()
    cols, names = [], []
    for n in (30, 60, 90):
        for c in GRID:
            cols.append(port(n=n, cell=c).pct_change().dropna().to_numpy())
            names.append((n, c))
    X = np.column_stack(cols) - base[:, None]
    inow = names.index((30, NOW))
    shd = X.mean(axis=0) / X.std(axis=0)
    d = L93.dsr(X[:, inow], shd)
    pb = L93.cscv(X)
    print(f"③ 숏 다리의 몫 108칸: 샤프 {shd.min() * np.sqrt(365):+.2f} ~ {shd.max() * np.sqrt(365):+.2f}(가운데 {np.median(shd) * np.sqrt(365):+.2f}, + 인 칸 {(shd > 0).sum()}/108) · 지금 값 {d['샤프']:+.2f}({int((shd > shd[inow]).sum() + 1)}위) | 깎은 샤프 {d['DSR'] * 100:.0f}%(넘어야 할 값 {d['넘어야할샤프']:+.2f} · 깎지 않으면 {d['PSR0'] * 100:.0f}%) | 과최적화 확률 {pb['PBO'] * 100:.0f}% · 안쪽 1등 {pb['안쪽샤프']:+.2f} → 바깥 {pb['바깥샤프']:+.2f} · 바깥에서 − {pb['바깥에서음수'] * 100:.0f}%")
    c3 = d["DSR"] > 0.95
    out["편향"] = dict(DSR=d, PBO=pb["PBO"], 안쪽=pb["안쪽샤프"], 바깥=pb["바깥샤프"], 바깥음수=pb["바깥에서음수"], 양수칸=int((shd > 0).sum()))
    conds = {"① 2018 ~ 19": bool(c1), "② 가짜 신호": bool(c2), "③ 깎은 샤프": bool(c3)}
    n = sum(conds.values())
    verdict = "굳다 — 후보(모의로 지켜볼 만하다)" if n == 3 else f"굳지 않다({n}/3)"
    print(f"조건: {conds} → {verdict}")
    out.update(조건=conds, 판정=verdict)
    (C.OUT / "loop101.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
