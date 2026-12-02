"""LOOP.md 96회차: 오르는 장의 떨어내기 — 네 상태(200일 · 20일 평균선)별 수익과, 조정에서 줄이지 않는 꼴.
사용법: python3 scripts/lab/loop96.py   → data/lab/loop96.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop95 as L95
import loopkit as K

COST = 0.0015
NS = (20, 50, 100, 200)
CELLS = {"BTC": {"2013 ~ 19": ("2013-01-01", "2019-12-31"), "2020 ~ 23": ("2020-01-01", "2023-12-31"), "2024 ~ 26": ("2024-01-01", L95.END)},
         "ETH": {"2018-03 ~ 19": ("2018-03-05", "2019-12-31"), "2020 ~ 23": ("2020-01-01", "2023-12-31"), "2024 ~ 26": ("2024-01-01", L95.END)}}


def forms(c):
    sma = lambda n: c.rolling(n, min_periods=n).mean()
    ens = sum((c > sma(n)).astype(float) for n in NS) / 4
    up, fast = (c > sma(200)).astype(float), (c > sma(20)).astype(float)
    ok = sma(200).notna()
    state = pd.Series(np.select([(up == 1) & (fast == 1), (up == 1) & (fast == 0), (up == 0) & (fast == 0)], ["오름", "조정", "내림"], "되오름"), index=c.index).where(ok)
    return {"N 지금 앙상블": ens, "C 조정에서 줄이지 않음": np.maximum(ens, up), "R 되오름에서 사지 않음": ens * up, "S 200일 하나": up}, state


def bot(c, e):
    r = c.pct_change().fillna(0.0)
    return e.shift(1).fillna(0.0) * r - COST * e.diff().abs().shift(1).fillna(0.0)


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds"), "상태": {}, "칸": {}}
    series = {"BTC": L95.btc(), "ETH": pd.read_csv(C.ML / "spot_ETH.csv", parse_dates=["date"], index_col="date").close.astype(float)[:L95.END]}
    wins = {k: 0 for k in ("C 조정에서 줄이지 않음", "R 되오름에서 사지 않음", "S 200일 하나")}
    for sym, c in series.items():
        F, state = forms(c)
        r = c.pct_change().fillna(0.0)
        nxt = r.shift(-1)
        periods = L95.PERIODS if sym == "BTC" else {"2018-03 ~ 19": ("2018-03-05", "2019-12-31"), **{k: v for k, v in L95.PERIODS.items() if k[:4] >= "2020"}}
        print(f"== {sym} 상태별(날의 몫 · 다음 날 수익의 연 환산 · 지금 앙상블의 평균 비중)")
        out["상태"][sym] = {}
        for pn, (a, b) in periods.items():
            row = {}
            for s_ in ("오름", "조정", "내림", "되오름"):
                m = (state[a:b] == s_)
                x = nxt[a:b][m]
                row[s_] = dict(몫=float(m.mean()), 연=float(x.mean() * 365) if len(x) else 0.0, 비중=float(F["N 지금 앙상블"][a:b][m].mean()) if m.any() else 0.0, 날=int(m.sum()))
            out["상태"][sym][pn] = row
            print(f"   {pn:12s} | " + " | ".join(f"{k} {v['몫'] * 100:2.0f}% · 연 {v['연'] * 100:+5.0f}% · 비중 {v['비중']:.2f}" for k, v in row.items()))
        out["칸"][sym] = {}
        print(f"== {sym} 꼴별 봇 샤프(수익 · 낙폭)")
        for cn, (a, b) in CELLS[sym].items():
            row = {}
            for n, e in F.items():
                x = bot(c, e)[a:b]
                row[n] = dict(샤프=L95.sh(x), 수익=float((1 + x).prod() - 1), 낙폭=L95.mdd(x), 비중=float(e.shift(1)[a:b].mean()))
            hold = r[a:b]
            out["칸"][sym][cn] = dict(row, 그냥보유=dict(샤프=L95.sh(hold), 수익=float((1 + hold).prod() - 1), 낙폭=L95.mdd(hold)))
            base = row["N 지금 앙상블"]["샤프"]
            for k in wins:
                wins[k] += row[k]["샤프"] > base
            print(f"   {cn:12s} | 그냥 보유 {L95.sh(hold):.2f} | " + " | ".join(f"{n[:1]} {v['샤프']:.2f} ({v['수익'] * 100:+.0f}% · {v['낙폭'] * 100:.0f}% · 비중 {v['비중']:.2f})" for n, v in row.items()), flush=True)
    # 평소 틀
    P = FK.load()
    fc, sc = K.COSTS["기본"]
    std = {}
    for name in ("N 지금 앙상블", "C 조정에서 줄이지 않음", "R 되오름에서 사지 않음", "S 200일 하나"):
        eqs = []
        for s, pk in P.items():
            sp = pd.read_csv(C.ML / f"spot_{s}.csv", parse_dates=["date"], index_col="date").close.astype(float)
            e = forms(sp)[0][name].reindex(pk[0].index).ffill().fillna(0.0).to_numpy()
            eqs.append(K.sim(pk, fc, sc, spot_t=e, short_t=np.zeros(len(pk[0])))[0])
        ev = K.evaluate(sum(eqs) / 2)
        std[name] = {sp_: {k: ev[sp_][k] for k in ("배", "샤프", "MDD")} for sp_ in ("전체", "찾는 기간", "확인 기간")}
        print(f"평소 틀 {name:16s} | 전체 {ev['전체']['배']:5.1f}배 {ev['전체']['샤프']:.2f} {ev['전체']['MDD'] * 100:.0f}% | 찾는 {ev['찾는 기간']['배']:5.2f}배 {ev['찾는 기간']['샤프']:.2f} | 확인 {ev['확인 기간']['배']:.2f}배 {ev['확인 기간']['샤프']:.2f} {ev['확인 기간']['MDD'] * 100:.0f}% | 해 " + " ".join(f"{v * 100:+.0f}" for v in ev["해"].values()), flush=True)
    out["평소틀"] = std
    okC = wins["C 조정에서 줄이지 않음"] > 5 and std["C 조정에서 줄이지 않음"]["확인 기간"]["샤프"] > std["N 지금 앙상블"]["확인 기간"]["샤프"]
    verdict = "조정에서 떨어내지 않는 쪽이 낫다(후보)" if okC else "떨어내기를 고쳐도 낫지 않다"
    print(f"여섯 칸 가운데 지금 앙상블을 이긴 칸: {wins} → {verdict}")
    out.update(이긴칸=wins, 판정=verdict)
    (C.OUT / "loop96.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
