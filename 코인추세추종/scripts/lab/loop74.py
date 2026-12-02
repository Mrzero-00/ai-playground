"""LOOP.md 74회차: 코인 아닌 추세 묶음을 긴 창(1973 ~ )에서 — 나스닥 · 일본(달러) · 미국 장기채(· 한국 2002 ~ ).
사용법: python3 scripts/lab/loop74.py   → data/lab/loop74.json   (자료: fetch_long.py)
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loop71 as L

LONG = C.ML / "long"
END = L.END
NS = L.NS
OOS = ("1973-01-01", "2021-03-31")
DEC = {"1973 ~ 79": ("1973-01-01", "1979-12-31"), "80년대": ("1980-01-01", "1989-12-31"), "90년대": ("1990-01-01", "1999-12-31"), "2000년대": ("2000-01-01", "2009-12-31"), "2010 ~ 2021-03": ("2010-01-01", "2021-03-31")}
BEAR = {"1973 ~ 74": ("1973-01-01", "1974-12-31"), "1987": ("1987-08-01", "1987-12-31"), "2000 ~ 02": ("2000-03-01", "2002-10-31"), "2007 ~ 09": ("2007-10-01", "2009-03-31"), "2020": ("2020-02-01", "2020-04-30"), "2022": ("2022-01-01", "2022-12-31")}


def fred(sid):
    s = pd.read_csv(LONG / f"{sid}.csv", parse_dates=[0], index_col=0, na_values=["."]).iloc[:, 0]
    return pd.to_numeric(s, errors="coerce").dropna()


def bond():
    """미국 장기채 값 어림: 하루 수익 = −듀레이션 × 금리 변화(이자 빼고 값만). 20년 금리, 없던 때는 30년 · 10년."""
    out = None
    for sid, n in (("DGS20", 20), ("DGS30", 30), ("DGS10", 10)):
        y = fred(sid) / 100
        yp = y.shift(1)
        ok = (y.index.to_series().diff().dt.days <= 5).to_numpy()   # 빈 구간을 건넌 변화는 쓰지 않는다
        D = (1 - (1 + yp / 2) ** (-2 * n)) / yp
        r = (-D * (y - yp)).where(ok)
        out = r if out is None else out.combine_first(r)
    out = out.dropna()
    return (1 + out).cumprod()


def assets():
    nk = (fred("NIKKEI225") / fred("DEXJPUS")).dropna()
    return {"나스닥": fred("NASDAQCOM"), "일본": nk, "장기채": bond(), "한국": fred("NASDAQNQKR")}


def sleeve(px, fund=0.0, fc=0.001, mode="롱"):
    """→ 달력 날의 하루 수익. fund 는 연 펀딩(숫자 또는 날짜별 값). mode: 롱 / 롱숏 / 사두기."""
    px = px[px > 0]
    e = sum((px > px.rolling(n, min_periods=n).mean()).astype(float) for n in NS) / len(NS)
    ok = px.rolling(max(NS), min_periods=max(NS)).mean().notna()
    days = pd.date_range(px.index[0], END)
    p, e, ok = px.reindex(days).ffill(), e.reindex(days).ffill().fillna(0.0), ok.astype(float).reindex(days).ffill().fillna(0.0) > 0
    x = {"롱": e, "롱숏": (2 * e - 1).where(ok, 0.0), "사두기": pd.Series(1.0, index=days)}[mode]
    xs = x.shift(1).fillna(0.0)
    f = fund.reindex(days).ffill().fillna(0.0) if isinstance(fund, pd.Series) else fund
    return xs * (p.pct_change().fillna(0.0) - f / 365) - fc * (x - xs).abs().shift(1).fillna(0.0)


def blend(R, start, end=END, cost=0.001, win=60):
    R = R[(R.index >= pd.Timestamp(start) - pd.Timedelta(days=120)) & (R.index <= end)]
    X, idx, n = R.to_numpy(), R.index, R.shape[1]
    sd = R.rolling(win).std().to_numpy()
    w, out = np.full(n, 1 / n), []
    for t in range(len(idx)):
        fee = 0.0
        if t > 0 and idx[t].day == 1:
            tg = np.full(n, 1 / n)
            if np.all(np.isfinite(sd[t - 1])) and (sd[t - 1] > 0).all():
                tg = (1 / sd[t - 1]) / (1 / sd[t - 1]).sum()
            fee = cost * np.abs(tg - w).sum()
            w = tg
        g = w * (1 + X[t])
        out.append(g.sum() * (1 - fee) - 1)
        w = g / g.sum()
    return pd.Series(out, index=idx)[start:]


def sh(x):
    x = np.asarray(x)
    return float(x.mean() / x.std() * np.sqrt(365)) if x.std() > 0 else 0.0


def boot(r, block=20, n=2000, seed=74):
    rng = np.random.default_rng(seed)
    x = r.to_numpy()
    T = len(x)
    nb = int(np.ceil(T / block))
    d = [sh(x[(rng.integers(0, T - block + 1, nb)[:, None] + np.arange(block)[None, :]).ravel()[:T]]) for _ in range(n)]
    return float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))


def row(r):
    s = L.st(r)
    return dict(연=s["연"], 샤프=s["샤프"], 낙폭=s["낙폭"], 변동성=s["변동성"])


def main():
    A = assets()
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    three = ["나스닥", "일본", "장기채"]
    tb = fred("DTB3") / 100

    def table(fund, fc, mode, names, start, end=END):
        R = pd.DataFrame({k: sleeve(A[k], fund, fc, mode) for k in names}).fillna(0.0)
        return blend(R, start, end, fc), R

    base, Rb = table(0.0, 0.001, "롱", three, OOS[0])
    hard, _ = table(0.03, 0.0025, "롱", three, OOS[0])
    tbill, _ = table(tb, 0.001, "롱", three, OOS[0])
    hold, Rh = table(0.0, 0.001, "사두기", three, OOS[0])
    ls, _ = table(0.0, 0.001, "롱숏", three, OOS[0])
    cut = lambda s, w: s[w[0]:w[1]]
    res = {}
    for name, s in (("추세 롱(기본)", base), ("추세 롱(펀딩 3% · 비용 0.25%)", hard), ("추세 롱(펀딩 = 3달 국채 금리)", tbill), ("사 두기", hold), ("추세 롱 · 숏", ls)):
        o, full = row(cut(s, OOS)), row(s)
        dec = {k: sh(cut(s, w)) for k, w in DEC.items()}
        bear = {k: float((1 + cut(s, w)).prod() - 1) for k, w in BEAR.items()}
        ci = boot(cut(s, OOS))
        res[name] = dict(창밖=o, 전체=full, 구간=dec, 내린장=bear, 구간95=ci)
        print(f"{name:26s} | 창 밖 1973 ~ 2021-03: 연 {o['연'] * 100:+5.1f}% 샤프 {o['샤프']:.2f} [{ci[0]:+.2f}, {ci[1]:+.2f}] 낙폭 {o['낙폭'] * 100:.0f}% 변동성 {o['변동성'] * 100:.0f}% | 구간 샤프 " + " ".join(f"{v:+.2f}" for v in dec.values())
              + " | 내린 장 " + " ".join(f"{v * 100:+.0f}" for v in bear.values()) + f" | 1973 ~ 2026 샤프 {full['샤프']:.2f} 낙폭 {full['낙폭'] * 100:.0f}%", flush=True)
    per = {}
    for k in three + ["한국"]:
        a = sleeve(A[k], 0.0, 0.001, "롱")
        b = sleeve(A[k], 0.0, 0.001, "사두기")
        w = OOS if k != "한국" else ("2002-01-01", "2021-03-31")
        per[k] = dict(추세=row(cut(a, w)), 사두기=row(cut(b, w)), 창=w)
        print(f"  몫 {k}: 추세 연 {per[k]['추세']['연'] * 100:+.1f}% 샤프 {per[k]['추세']['샤프']:.2f} 낙폭 {per[k]['추세']['낙폭'] * 100:.0f}% · 사 두기 연 {per[k]['사두기']['연'] * 100:+.1f}% 샤프 {per[k]['사두기']['샤프']:.2f} 낙폭 {per[k]['사두기']['낙폭'] * 100:.0f}% ({w[0][:4]} ~ {w[1][:7]})")
    # 진단(판정을 바꾸지 않는다): 몫마다 구간 샤프 — 추세 / 사 두기, 그리고 2000 뒤만
    dec2 = {**DEC, "2000 ~ 2021-03": ("2000-01-01", "2021-03-31"), "2021-04 ~ 2026-11": (L.START, END)}
    perdec = {}
    for k in three:
        a, b = sleeve(A[k], 0.0, 0.001, "롱"), sleeve(A[k], 0.0, 0.001, "사두기")
        perdec[k] = {n: (sh(cut(a, w)), sh(cut(b, w))) for n, w in dec2.items()}
        print(f"  {k} 구간 샤프(추세/사 두기): " + " · ".join(f"{n} {v[0]:+.2f}/{v[1]:+.2f}" for n, v in perdec[k].items()))
    bd = {n: (sh(cut(base, w)), sh(cut(hold, w))) for n, w in dec2.items()}
    print("  묶음 구간 샤프(추세/사 두기): " + " · ".join(f"{n} {v[0]:+.2f}/{v[1]:+.2f}" for n, v in bd.items()))
    out["몫구간"] = perdec
    out["묶음구간"] = bd
    four = three + ["한국"]
    f4, _ = table(0.0, 0.001, "롱", four, "2002-01-01")
    f4h, _ = table(0.0, 0.001, "사두기", four, "2002-01-01")
    w4 = ("2002-01-01", "2021-03-31")
    r4, r4h = row(cut(f4, w4)), row(cut(f4h, w4))
    print(f"네 자산(한국 더함) 2002 ~ 2021-03: 추세 연 {r4['연'] * 100:+.1f}% 샤프 {r4['샤프']:.2f} 낙폭 {r4['낙폭'] * 100:.0f}% · 사 두기 연 {r4h['연'] * 100:+.1f}% 샤프 {r4h['샤프']:.2f} 낙폭 {r4h['낙폭'] * 100:.0f}%")

    # 코인 추세(P0)와의 상관
    import futkit as FK
    import loop72 as L2
    R = L2.build(FK.load(), L2.BASE_F, 0.001, "기본")
    p0 = L.blend(R[["BTC", "ETH"]], "같은 비중")
    j = pd.concat([cut(base, (L.START, END)).rename("밖"), p0.rename("코인")], axis=1).dropna()
    m = (1 + j).resample("ME").prod() - 1
    cd, cm = float(j.corr().iloc[0, 1]), float(m.corr().iloc[0, 1])
    inw = row(j["밖"])
    print(f"2021-04 ~ 2026-11: 코인 아닌 추세 묶음 연 {inw['연'] * 100:+.1f}% 샤프 {inw['샤프']:.2f} · 코인만과의 상관 하루 {cd:+.2f} · 달 {cm:+.2f} ({len(m)}달)")
    b, h, hd = res["추세 롱(기본)"], res["사 두기"], res["추세 롱(펀딩 3% · 비용 0.25%)"]
    conds = {"① 긴 기간 +": bool(b["창밖"]["샤프"] >= 0.4 and b["구간95"][0] > 0 and all(v > 0 for v in b["구간"].values())),
             "② 박한 가정": bool(hd["창밖"]["샤프"] > 0.2),
             "③ 사 두기보다": bool(b["창밖"]["샤프"] >= h["창밖"]["샤프"] and b["창밖"]["낙폭"] > h["창밖"]["낙폭"]),
             "④ 덜 닮음": bool(cd < 0.3 and cm < 0.3)}
    n = sum(conds.values())
    verdict = "두 다리가 선다" if n == 4 else f"서지 않는다({n}/4)"
    so = b["창밖"]["샤프"]
    imp = {k: float(np.sqrt(v ** 2 + so ** 2)) for k, v in (("F1 지금 값 1.01", 1.01), ("판별기 가운데 0.83", 0.83))}
    print(f"조건: {conds} → {verdict} | 상관 0 일 때의 어림 샤프: " + " · ".join(f"{k} → {v:.2f}" for k, v in imp.items()))
    out.update(묶음=res, 몫=per, 네자산=dict(추세=r4, 사두기=r4h), 상관=dict(하루=cd, 달=cm, 달수=len(m)), 창안=inw, 조건=conds, 판정=verdict, 어림샤프=imp)
    (C.OUT / "loop74.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
