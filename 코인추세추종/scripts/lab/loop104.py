"""LOOP.md 104회차: BTC 추세 거르개(103회차)의 굳기 — 부트스트랩 · 넓은 코인 · 이웃 꼴과 깎은 샤프 · 판단 시각 · 2020 이전 · 'BTC 라서' 인가 · 어긋난 날.
사용법: python3 scripts/lab/loop104.py   → data/lab/loop104.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import futkit as FK
import loop19 as L19
import loop68 as L68
import loop72 as L72
import loop76 as L76
import loop77 as L77
import loop93 as L93
import loop103 as L3
import loopkit as K

FC, SC = K.COSTS["기본"]
NS = (20, 50, 100, 200)
SPLIT = "2024-01-01"
COST = 0.0015


def ens(c, k=1.0):
    return sum((c > c.rolling(int(n * k), min_periods=int(n * k)).mean()).astype(float) for n in NS) / 4


def sh(r):
    r = np.asarray(r)
    return float(r.mean() / r.std() * np.sqrt(365)) if len(r) > 2 and r.std() > 0 else 0.0


def mdd(r):
    eq = (1 + pd.Series(np.asarray(r))).cumprod()
    return float((eq / eq.cummax() - 1).min())


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    P = FK.load()
    e = {s: pk[0].ens.fillna(0.0).to_numpy() for s, pk in P.items()}
    idx = {s: pk[0].index for s, pk in P.items()}
    zeros = {s: np.zeros(len(pk[0])) for s, pk in P.items()}
    btc_eq = K.sim(P["BTC"], FC, SC, short_t=zeros["BTC"])[0]

    def eth_eq(w):
        return K.sim(P["ETH"], FC, SC, spot_t=w, short_t=zeros["ETH"])[0]

    eb = L3.on(pd.Series(e["BTC"], index=idx["BTC"]), idx["ETH"])
    eth_n, eth_m = eth_eq(e["ETH"]), eth_eq(np.minimum(e["ETH"], eb))
    pn, pm = (btc_eq + eth_n) / 2, (btc_eq + eth_m) / 2
    rn, rm = pn.pct_change().dropna(), pm.pct_change().dropna()

    # 1. 부트스트랩
    bt = dict(전체=L72.boot_diff(rm, rn), 찾는=L72.boot_diff(rm[rm.index < SPLIT], rn[rn.index < SPLIT]), 확인=L72.boot_diff(rm[rm.index >= SPLIT], rn[rn.index >= SPLIT]),
              ETH몫=L72.boot_diff(eth_m.pct_change().dropna(), eth_n.pct_change().dropna()))
    for k, b in bt.items():
        print(f"① {k} 샤프 차이(M1 − N) {b['차이']:+.3f} [95% {b['아래']:+.3f}, {b['위']:+.3f}] · 양수 비율 {b['양수비율'] * 100:.0f}%", flush=True)
    c1 = bt["전체"]["아래"] > 0
    out["부트스트랩"] = bt

    # 2. 넓은 코인(오래된 무기한)
    px, vol, fd = L68.load()
    old = [c for c in json.loads((C.ML / "perps_universe.json").read_text()) if c in px.columns and c != "BTC"]
    r = px.pct_change()
    E = {c: ens(px[c].dropna()).reindex(px.index) for c in px.columns}
    ok = {c: px[c].dropna().rolling(200, min_periods=200).mean().reindex(px.index).notna() for c in px.columns}
    ebw = L3.E_BTC.reindex(px.index).ffill().fillna(0.0)
    mkt = (1 + r[old + ["BTC"]].mean(axis=1).fillna(0.0)).cumprod()
    filters = {"BTC": ebw, "ETH": E["ETH"].fillna(0.0), "시장 지수": ens(mkt).fillna(0.0)}
    for f in ("BNB", "XRP", "LTC", "ADA", "TRX"):
        filters[f] = E[f].fillna(0.0)

    def bot(c, w):
        w = w.where(ok[c], 0.0).fillna(0.0)
        ws = w.shift(1).fillna(0.0)
        return (ws * (r[c].fillna(0.0) - fd[c].fillna(0.0)) - COST * w.diff().abs().shift(1).fillna(0.0)).where(ok[c])

    periods = {"2020-07 ~ 2023-12": ("2020-07-01", "2023-12-31"), "2024-01 ~ 2026-11": ("2024-01-01", K.END)}
    BN = pd.DataFrame({c: bot(c, E[c].fillna(0.0)) for c in old})
    BF = {fn: pd.DataFrame({c: bot(c, np.minimum(E[c].fillna(0.0), fv)) for c in old if c != fn}) for fn, fv in filters.items()}
    r2 = {}
    for pn_, (a, b) in periods.items():
        valid = [c for c in old if BN[c][a:b].notna().sum() >= 180]
        dn = np.array([sh(BN[c][a:b].dropna()) for c in valid])
        dm = np.array([sh(BF["BTC"][c][a:b].dropna()) for c in valid])
        ddn = np.array([mdd(BN[c][a:b].dropna()) for c in valid])
        ddm = np.array([mdd(BF["BTC"][c][a:b].dropna()) for c in valid])
        bas = {"N": BN[valid][a:b].mean(axis=1).dropna()}
        for fn in filters:
            cols = [c for c in valid if c != fn]
            bas[fn] = BF[fn][cols][a:b].mean(axis=1).dropna()
        others = [sh(bas[f]) for f in ("BNB", "XRP", "LTC", "ADA", "TRX")]
        r2[pn_] = dict(코인=len(valid), 샤프오른비율=float((dm > dn).mean()), 샤프차이가운데=float(np.median(dm - dn)), 낙폭얕은비율=float((ddm > ddn).mean()), N가운데=float(np.median(dn)), M1가운데=float(np.median(dm)),
                       묶음={k: dict(샤프=sh(v), 연=float((1 + v).prod() ** (365 / len(v)) - 1), 낙폭=mdd(v)) for k, v in bas.items()}, 다른코인평균=float(np.mean(others)))
        x = r2[pn_]
        print(f"② {pn_} · 코인 {len(valid)}개 | 샤프가 오른 코인 {x['샤프오른비율'] * 100:.0f}% · 낙폭이 얕아진 코인 {x['낙폭얕은비율'] * 100:.0f}% · 샤프 가운데 {x['N가운데']:.2f} → {x['M1가운데']:.2f} | 같은 비중 묶음(샤프 · 연 · 낙폭): "
              + " | ".join(f"{k} {v['샤프']:.2f} · {v['연'] * 100:+.0f}% · {v['낙폭'] * 100:.0f}%" for k, v in x["묶음"].items() if k in ("N", "BTC", "ETH", "시장 지수")) + f" | 다른 큰 코인 다섯으로 거른 것 평균 {x['다른코인평균']:.2f}", flush=True)
    c2 = all(v["샤프오른비율"] > 0.60 and v["묶음"]["BTC"]["샤프"] > v["묶음"]["N"]["샤프"] for v in r2.values())
    out["넓은코인"] = r2

    # 3. 이웃 꼴 · 깎은 샤프 · 과최적화 확률
    bs = L3.BTC
    var = {}
    for k in (0.5, 0.75, 1.0, 1.5, 2.0):
        f = L3.on(ens(bs, k), idx["ETH"])
        var[f"min · BTC 기간 ×{k:g}"] = np.minimum(e["ETH"], f)
        var[f"곱 · BTC 기간 ×{k:g}"] = e["ETH"] * f
    for n in NS:
        var[f"min · BTC SMA {n}"] = np.minimum(e["ETH"], L3.on((bs > bs.rolling(n, min_periods=n).mean()).astype(float), idx["ETH"]))
    base = sh(rn)
    cols, names, above = [], [], 0
    for name, w in var.items():
        pr = ((btc_eq + eth_eq(w)) / 2).pct_change().dropna()
        s = sh(pr)
        above += s > base
        cols.append((pr - rn).to_numpy())
        names.append(name)
        print(f"③ {name:20s} | 샤프 {s:.3f}({s - base:+.3f}) · 찾는 {sh(pr[pr.index < SPLIT]):.2f} · 확인 {sh(pr[pr.index >= SPLIT]):.2f} · 낙폭 {mdd(pr) * 100:.0f}%", flush=True)
    X = np.column_stack(cols)
    inow = names.index("min · BTC 기간 ×1")
    d = L93.dsr(X[:, inow], X.mean(axis=0) / X.std(axis=0))
    pb = L93.cscv(X)
    print(f"③ N 샤프 {base:.3f} · 이웃 열넷 가운데 N 보다 높은 것 {above}/14 | 덤(M1 − N)의 샤프 {d['샤프']:+.2f} · 깎은 샤프 {d['DSR'] * 100:.0f}%(넘어야 할 값 {d['넘어야할샤프']:+.2f} · 깎지 않으면 {d['PSR0'] * 100:.0f}%) | 과최적화 확률 {pb['PBO'] * 100:.0f}% · 안쪽 1등 {pb['안쪽샤프']:+.2f} → 바깥 {pb['바깥샤프']:+.2f} · 바깥에서 − {pb['바깥에서음수'] * 100:.0f}%")
    c3 = above >= 12 and d["DSR"] > 0.95
    out["이웃"] = dict(높은꼴=int(above), DSR=d, PBO=pb["PBO"], 안쪽=pb["안쪽샤프"], 바깥=pb["바깥샤프"], 바깥음수=pb["바깥에서음수"])

    # 4. 판단 시각
    m1 = {s: K.spot1m(s) for s in ("BTC", "ETH")}
    r4, wins = {}, 0
    for h in L19.HOURS:
        pk = {s: L19.build(s, h, m1[s]) for s in ("BTC", "ETH")}
        eh = {s: pk[s][0].ens.fillna(0.0) for s in pk}
        z = {s: np.zeros(len(pk[s][0])) for s in pk}
        b = K.sim(pk["BTC"], FC, SC, start=L19.T0, short_t=z["BTC"])[0]
        en = K.sim(pk["ETH"], FC, SC, start=L19.T0, short_t=z["ETH"])[0]
        wm = np.minimum(eh["ETH"].to_numpy(), eh["BTC"].reindex(pk["ETH"][0].index).ffill().fillna(0.0).to_numpy())
        em = K.sim(pk["ETH"], FC, SC, start=L19.T0, spot_t=wm, short_t=z["ETH"])[0]
        sn, sm = K.stats((b + en) / 2), K.stats((b + em) / 2)
        r4[str(h)] = dict(N=sn, M1=sm)
        wins += sm["샤프"] > sn["샤프"]
        print(f"④ {h:2d}시 UTC | N {sn['배']:5.1f}배 {sn['샤프']:.2f} {sn['MDD'] * 100:.0f}% | M1 {sm['배']:5.1f}배 {sm['샤프']:.2f} {sm['MDD'] * 100:.0f}%", flush=True)
    c4 = wins == 6
    out["판단시각"] = dict(이긴시각=int(wins), 시각=r4)

    # 5. 2020 이전의 다른 코인(현물 값)
    r5, w5 = {}, []
    for sym in L77.ALTS:
        d0 = L76.series(sym)
        first = pd.read_csv(C.ML / f"spot_{sym}.csv", usecols=[0], parse_dates=[0]).iloc[0, 0]
        start = str((first + pd.Timedelta(days=200)).date())
        pack = L76.mkpack(d0, 0.0)
        dd = pack[0]
        ea = dd.ens.fillna(0.0).to_numpy()
        z = np.zeros(len(dd))
        a = L76.st(K.sim(pack, FC, SC, start=start, spot_t=ea, short_t=z)[0])
        b = L76.st(K.sim(pack, FC, SC, start=start, spot_t=np.minimum(ea, L3.on(L3.E_BTC, dd.index)), short_t=z)[0])
        r5[sym] = dict(시작=start, N=dict(배=a["배"], 샤프=a["샤프"], 낙폭=a["낙폭"]), M1=dict(배=b["배"], 샤프=b["샤프"], 낙폭=b["낙폭"]))
        if b["샤프"] > a["샤프"]:
            w5.append(sym)
        print(f"⑤ {sym:4s} {start} ~ 2019-12 | N {a['배']:.2f}배 {a['샤프']:+.2f} {a['낙폭'] * 100:.0f}% | M1 {b['배']:.2f}배 {b['샤프']:+.2f} {b['낙폭'] * 100:.0f}%", flush=True)
    c5 = len(w5) >= 6
    out["이전"] = dict(코인=r5, 이긴코인=w5)

    # 어긋난 날의 다음 날 수익(기준 없음)
    dis = {}
    for sym in ("ETH",) + L77.ALTS:
        c = pd.read_csv(C.ML / f"spot_{sym}.csv", parse_dates=["date"], index_col="date").close.astype(float)
        ec, ebb = ens(c), L3.E_BTC.reindex(c.index).ffill()
        nxt = c.pct_change().shift(-1)
        row = {}
        for pn_, (a, b) in {"2020-04 ~ 2023-12": ("2020-04-01", "2023-12-31"), "2024-01 ~ 2026-11": ("2024-01-01", K.END)}.items():
            cut, keep = (ec > ebb)[a:b], ((ec > 0) & (ec <= ebb))[a:b]
            x = nxt[a:b]
            row[pn_] = dict(눌린날=float(cut.mean()), 눌린날연=float(x[cut].mean() * 365), 그대로연=float(x[keep].mean() * 365), 그대로날=float(keep.mean()))
        dis[sym] = row
    print("어긋난 날(제 앙상블 > BTC 앙상블)의 다음 날 수익(연 %) / 그렇지 않고 든 날: " + " · ".join(f"{s} {v['2020-04 ~ 2023-12']['눌린날연'] * 100:+.0f}/{v['2020-04 ~ 2023-12']['그대로연'] * 100:+.0f} → {v['2024-01 ~ 2026-11']['눌린날연'] * 100:+.0f}/{v['2024-01 ~ 2026-11']['그대로연'] * 100:+.0f}" for s, v in dis.items()))
    print("   눌린 날의 몫: " + " · ".join(f"{s} {v['2020-04 ~ 2023-12']['눌린날'] * 100:.0f}% → {v['2024-01 ~ 2026-11']['눌린날'] * 100:.0f}%" for s, v in dis.items()))
    out["어긋난날"] = dis
    conds = {"① 부트스트랩": bool(c1), "② 넓은 코인": bool(c2), "③ 이웃 · 깎은 샤프": bool(c3), "④ 판단 시각": bool(c4), "⑤ 2018 ~ 19": bool(c5)}
    n = sum(conds.values())
    verdict = "굳다 — 후보(모의로 지켜볼 만하다)" if n == 5 else f"굳지 않다({n}/5)"
    print(f"조건: {conds} → {verdict}")
    out.update(조건=conds, 판정=verdict)
    (C.OUT / "loop104.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
