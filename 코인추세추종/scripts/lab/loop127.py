"""LOOP.md 127회차: 선물 다리를 못 쓰게 될 때 물러설 자리 — 업비트 원화 시장의 숏 없는 봇(이 루프의 틀 그대로) 대 바이낸스 꼴의 원화 환산.
사용법: python3 scripts/lab/loop127.py   → data/lab/loop127.json   (자료: data/KRW-BTC.csv · KRW-ETH.csv — 이미 있음)
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loopkit as K
from loop82 import wk_sharpe

FC, SC = K.COSTS["기본"]
DATA = C.ML.parent
END = "2026-11-22"


def krw_pack(sym, idx):
    d = pd.read_csv(DATA / f"KRW-{sym}.csv", parse_dates=["date"], index_col="date")[["high", "close"]].astype(float)
    d = d[d.index <= END].reindex(idx)
    out = pd.DataFrame(index=d.index)
    out["close"] = out["s_close"] = d.close
    out["s_high"] = d.high
    out["ens"] = C.ensemble(d.close)
    out["g"], out["fund"] = 0.0, 0.0
    z = np.zeros(len(out), int)
    return (out, [], [], [], z, z)


def stat(eq):
    ev = K.evaluate(eq)
    return dict(배=ev["전체"]["배"], 샤프=ev["전체"]["샤프"], 주샤프=float(wk_sharpe(eq)), MDD=ev["전체"]["MDD"], 찾는=ev["찾는 기간"]["샤프"], 확인=ev["확인 기간"]["샤프"], 확인배=ev["확인 기간"]["배"],
                해={str(y): float(g.iloc[-1] / g.iloc[0] - 1) for y, g in eq.groupby(eq.index.year) if y >= 2020})


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    raw = {s: pd.read_csv(DATA / f"KRW-{s}.csv", parse_dates=["date"], index_col="date").index for s in ("BTC", "ETH")}
    idx = raw["BTC"].intersection(raw["ETH"])
    idx = idx[idx <= END]
    print(f"업비트 일봉: BTC {len(raw['BTC'])}일 · ETH {len(raw['ETH'])}일 · 함께 있는 날 {len(idx)}일({idx[0].date()} ~ {idx[-1].date()})")
    U = {s: krw_pack(s, idx) for s in ("BTC", "ETH")}
    e = {s: U[s][0].ens.to_numpy() for s in U}
    eb = U["BTC"][0].ens.reindex(U["ETH"][0].index).ffill().to_numpy()

    def upbit(cost, filt=False):
        w = {"BTC": e["BTC"], "ETH": np.minimum(e["ETH"], eb) if filt else e["ETH"]}
        return sum(K.sim(U[s], 0.0, cost, spot_t=w[s], short_t=np.zeros(len(w[s])))[0] for s in U) / 2

    for cost in (0.0010, 0.0015, 0.0025):
        out["rows"][f"업비트 원화 · 숏 없는 봇 · 비용 {cost * 100:.2f}%"] = stat(upbit(cost))
    out["rows"]["업비트 원화 · 숏 없는 봇 + 거르개 · 비용 0.10%"] = stat(upbit(0.0010, True))
    hold = sum(0.5 * U[s][0].close[K.START:] / U[s][0].close[:K.START].iloc[-1] for s in U)
    out["rows"]["업비트 원화 · 사서 들고 있기"] = stat(hold.dropna())
    P = FK.load()
    now = sum(K.sim(pk, FC, SC)[0] for pk in P.values()) / 2
    spot = sum(K.sim(pk, FC, SC, short_t=np.zeros(len(pk[0])))[0] for pk in P.values()) / 2
    spot10 = sum(K.sim(pk, FC, 0.0010, short_t=np.zeros(len(pk[0])))[0] for pk in P.values()) / 2
    I = (pd.read_csv(DATA / "KRW-BTC.csv", parse_dates=["date"], index_col="date").close.astype(float).reindex(now.index) / P["BTC"][0].s_close.reindex(now.index)).ffill()
    for name, q in (("바이낸스 · 숏 없는 봇(비용 0.15%) → 원화", spot), ("바이낸스 · 숏 없는 봇(비용 0.10%) → 원화", spot10), ("바이낸스 · 지금 봇 → 원화", now)):
        out["rows"][name] = stat(q * I / I.iloc[0])
    for name, v in out["rows"].items():
        print(f"{name:34s} | {v['배']:5.1f}배 · 샤프 {v['샤프']:.2f}(주 {v['주샤프']:.2f}) · 낙폭 {v['MDD'] * 100:.0f}% · 찾는 {v['찾는']:.2f} · 확인 {v['확인']:.2f}({v['확인배']:.2f}배) | 해마다 " + " ".join(f"{y[2:]} {x * 100:+.0f}%" for y, x in v["해"].items()), flush=True)
    a, b = out["rows"]["업비트 원화 · 숏 없는 봇 · 비용 0.10%"], out["rows"]["바이낸스 · 숏 없는 봇(비용 0.15%) → 원화"]
    read = "물러설 자리는 지금 꼴의 굳은 부분보다 못하지 않다" if a["배"] > b["배"] and a["주샤프"] > b["주샤프"] else f"물러설 자리가 낮다(평가액 {a['배']:.1f} 대 {b['배']:.1f}배 · 주 단위 샤프 {a['주샤프']:.2f} 대 {b['주샤프']:.2f})"
    print("읽기: " + read)
    out["읽기"] = read
    (C.OUT / "loop127.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
