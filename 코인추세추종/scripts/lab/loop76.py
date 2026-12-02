"""LOOP.md 76회차: 숏 다리를 2020 이전 자료로 — BTC 2013 ~ 2019(비트스탬프) · ETH 2018-03 ~ 2019(바이낸스 현물). 현물 값을 무기한 값으로, 펀딩은 가정 셋.
사용법: python3 scripts/lab/loop76.py   → data/lab/loop76.json   (자료: fetch_bitstamp.py)
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K
from indicators import sma
from loop15 import GRID, NOW
from regime3 import hyst, ztrail

WIN = {"BTC": ("2013-01-01", "2019-12-31"), "ETH": ("2018-03-05", "2019-12-31")}
FUND = {"A 0": (0.0, None), "B 평소(롱이 냄)": (0.0003, None), "C 박함(든 쪽이 냄)": (-0.0003, 0.0003)}
FC, SC = K.COSTS["기본"]


def series(sym):
    if sym == "BTC":
        d = pd.read_csv(C.ML / "old" / "bitstamp_BTC.csv", parse_dates=["date"], index_col="date")[["open", "high", "low", "close"]].astype(float)
    else:
        d = pd.read_csv(C.ML / f"spot_{sym}.csv", parse_dates=["date"], index_col="date")[["open", "high", "low", "close"]].astype(float)
    d = d[d.index <= "2019-12-31"]
    days = pd.date_range(d.index[0], d.index[-1])
    miss = len(days) - len(d)
    d = d.reindex(days)
    d["close"] = d.close.ffill()
    for c in ("open", "high", "low"):
        d[c] = d[c].fillna(d.close)
    d.attrs["빈날"] = miss
    return d


def mkpack(d, fund):
    d = d.copy()
    d["s_close"], d["s_high"], d["s_low"] = d.close, d.high, d.low
    d["fund"] = fund
    d["ens"] = sum((d.close > sma(d.close, n)).astype(float) for n in (20, 50, 100, 200)) / 4
    d["g"] = hyst(ztrail(d.close, 30))
    return K.intraday_pack(K.add_atr(d), d[["open", "high", "low"]])


def st(eq):
    r = eq.pct_change().dropna()
    yrs = (eq.index[-1] - eq.index[0]).days / 365
    return dict(배=float(eq.iloc[-1] / eq.iloc[0]), 연=float((eq.iloc[-1] / eq.iloc[0]) ** (1 / yrs) - 1), 샤프=float(r.mean() / r.std() * np.sqrt(365)) if r.std() > 0 else 0.0,
                낙폭=float((eq / eq.cummax() - 1).min()), 해={str(y): float(g.iloc[-1] / g.iloc[0] - 1) for y, g in eq.groupby(eq.index.year)})


def run(pack, bear, start, fl):
    d = pack[0]
    e = d.ens.fillna(0.0).to_numpy()
    sh = np.where(bear, 1 - e, 0.0)
    flong = None if fl is None else np.full(len(d), fl)
    v0, c0, l0 = K.sim(pack, FC, SC, start=start, short_t=sh)
    f1, c1, l1 = FK.simf(pack, e - sh, FC, start=start, fund_long=flong)
    return st(v0), st(f1), l0, l1, c0


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    conds = {}
    for sym, (a, b) in WIN.items():
        d0 = series(sym)
        print(f"== {sym} {a} ~ {b} (자료 {d0.index[0].date()} ~ , 빈 날 {d0.attrs['빈날']}일 채움) · 사 두기 {d0.close[b] / d0.close[a]:.1f}배")
        out["rows"][sym] = {}
        for fname, (fs, fl) in FUND.items():
            pack = mkpack(d0, fs)
            d = pack[0]
            none = np.zeros(len(d), bool)
            now = d.g.to_numpy() < 0
            sv, fv, _, _, _ = run(pack, none, a, fl)
            v, f, lv, lf, cnt = run(pack, now, a, fl)
            cells = []
            for (w, x, y) in GRID:
                cv, cf, _, _, _ = run(pack, hyst(ztrail(d.close, w).to_numpy(), x, y) < 0, a, fl)
                cells.append(dict(cell=(w, x, y), V0=cv["배"], F1=cf["배"], V0샤프=cv["샤프"], 해=cv["해"]))
            mv, mf = float(np.median([c["V0"] for c in cells])), float(np.median([c["F1"] for c in cells]))
            rank_v = 1 + sum(c["V0"] > v["배"] for c in cells)
            rank_f = 1 + sum(c["F1"] > f["배"] for c in cells)
            better = sum(c["V0"] > sv["배"] for c in cells)
            contrib = {y: v["해"][y] - sv["해"][y] for y in v["해"]}
            med_contrib = {y: float(np.median([c["해"][y] for c in cells])) - sv["해"][y] for y in v["해"]}
            out["rows"][sym][fname] = dict(현물만=sv, 롱만선물=fv, V0=v, F1=f, 가운데V0=mv, 가운데F1=mf, 순위V0=rank_v, 순위F1=rank_f, 현물만보다나은칸=better, 숏몫=contrib, 가운데숏몫=med_contrib, 청산=dict(V0=lv, F1=lf), 숏인날=int(cnt["숏인날"]))
            print(f"-- 펀딩 {fname}")
            print(f"   현물만 {sv['배']:7.2f}배 샤프 {sv['샤프']:.2f} 낙폭 {sv['낙폭'] * 100:.0f}% | V0 {v['배']:7.2f}배 샤프 {v['샤프']:.2f} 낙폭 {v['낙폭'] * 100:.0f}% | 36칸 가운데 {mv:7.2f}배 · 지금 값 순위 {rank_v}/36 · 현물만보다 나은 칸 {better}/36 | 숏인 날 {cnt['숏인날']} · 청산 {lv or '없음'}")
            print(f"   롱만 선물 {fv['배']:7.2f}배 샤프 {fv['샤프']:.2f} 낙폭 {fv['낙폭'] * 100:.0f}% | F1 {f['배']:7.2f}배 샤프 {f['샤프']:.2f} 낙폭 {f['낙폭'] * 100:.0f}% | 36칸 가운데 {mf:7.2f}배 · 지금 값 순위 {rank_f}/36 | 청산 {lf or '없음'}")
            print("   해마다 현물만 → V0 (숏 다리 몫, 36칸 가운데 몫) %: " + " · ".join(f"{y} {sv['해'][y] * 100:+.0f} → {v['해'][y] * 100:+.0f} ({contrib[y] * 100:+.0f}, {med_contrib[y] * 100:+.0f})" for y in v["해"]), flush=True)
            if fname.startswith("C"):
                conds[sym] = dict(V0=v["배"] > sv["배"], F1=f["배"] > fv["배"], 가운데=mv > sv["배"], 내린해={y: contrib[y] > 0 for y in (("2014", "2018") if sym == "BTC" else ("2018",))})
    # 진단(판정을 바꾸지 않는다): 2020 ~ 2026 의 숏 다리 몫을 코인마다 — 같은 틀(실제 무기한 · 실제 펀딩)
    P = K.load()
    now20 = {}
    for sym, pk in P.items():
        d = pk[0]
        e = d.ens.fillna(0.0).to_numpy()
        v = st(K.sim(pk, FC, SC)[0])
        s0 = st(K.sim(pk, FC, SC, short_t=np.zeros(len(d)))[0])
        cells = [st(K.sim(pk, FC, SC, short_t=np.where(hyst(ztrail(d.close, w).to_numpy(), x, y) < 0, 1 - e, 0.0))[0])["배"] for (w, x, y) in GRID]
        now20[sym] = dict(V0=v, 현물만=s0, 가운데=float(np.median(cells)), 순위=1 + sum(c > v["배"] for c in cells), 나은칸=sum(c > s0["배"] for c in cells))
        print(f"(견줌) {sym} 2020 ~ 2026 실제 무기한: 현물만 {s0['배']:.1f}배 샤프 {s0['샤프']:.2f} | V0 {v['배']:.1f}배 샤프 {v['샤프']:.2f} | 36칸 가운데 {now20[sym]['가운데']:.1f}배 · 지금 값 순위 {now20[sym]['순위']}/36 · 현물만보다 나은 칸 {now20[sym]['나은칸']}/36 | 해마다 숏 다리 몫 %: "
              + " · ".join(f"{y} {(v['해'][y] - s0['해'][y]) * 100:+.0f}" for y in v["해"]), flush=True)
    out["견줌2020"] = now20
    c1 = all(c["V0"] and c["F1"] for c in conds.values())
    c2 = all(c["가운데"] for c in conds.values())
    c3 = all(all(c["내린해"].values()) for c in conds.values())
    n = c1 + c2 + c3
    verdict = "숏 다리가 2020 이전에도 값을 했다" if n == 3 else f"서지 않았다({n}/3)"
    print(f"조건(펀딩 C): ① 지금 값이 낫다 {c1} · ② 36칸 가운데도 낫다 {c2} · ③ 내린 해에 + {c3} | {conds} → {verdict}")
    out.update(조건=dict(하나=bool(c1), 둘=bool(c2), 셋=bool(c3), 자세히=conds), 판정=verdict)
    (C.OUT / "loop76.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=lambda o: bool(o) if isinstance(o, np.bool_) else float(o)))


if __name__ == "__main__":
    main()
