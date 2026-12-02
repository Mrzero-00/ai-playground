"""LOOP.md 68회차: 알트 바구니 대 BTC 의 추세(시장 중립) — 차이 지수의 SMA 앙상블로 알트 롱 · BTC 숏 / 알트 숏 · BTC 롱.
사용법: python3 scripts/lab/loop68.py   → data/lab/loop68.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K
from loop39 import boot, st

START, SPLIT = "2020-07-01", "2024-01-01"
NS = (20, 50, 100, 200)


def load():
    coins = set()
    for f in ("perps_universe.json", "perps_universe_new.json"):
        u = json.loads((C.ML / f).read_text())
        coins |= {c for c, v in u.items() if v.get("종류", "COIN") in (None, "COIN")}
    coins = sorted(c for c in coins if (C.ML / f"perp_{c}.csv").exists() and (C.ML / f"funding_{c}.csv").exists())
    px, vol, fd = {}, {}, {}
    for s in coins:
        d = pd.read_csv(C.ML / f"perp_{s}.csv", parse_dates=["date"], index_col="date")
        f = pd.read_csv(C.ML / f"funding_{s}.csv")
        ts = pd.to_datetime(f.time, utc=True).dt.tz_localize(None) - pd.Timedelta(seconds=1)
        fd[s] = f.rate.astype(float).groupby(ts.dt.normalize()).sum()
        last = fd[s].index.max()
        px[s], vol[s] = d.close.astype(float)[d.index <= last], d.quote_volume.astype(float)[d.index <= last]
    px = pd.DataFrame(px)
    px = px[(px.index >= "2019-12-01") & (px.index <= K.END)]
    return px, pd.DataFrame(vol).reindex(px.index), pd.DataFrame(fd).reindex(px.index)


def basket(px, vol, fd, top=None):
    """(알트 바구니의 하루 값 수익, 하루 펀딩, 코인 수) — 상장 30일 지난 코인 같은 비중. top 이면 지난 30일 거래대금 상위 top 개."""
    alts = [c for c in px.columns if c != "BTC"]
    P, F = px[alts], fd[alts]
    r = P.pct_change(fill_method=None)
    ok = P.notna() & (P.notna().rolling(30).sum() >= 30)
    ok = ok.shift(1, fill_value=False)  # 어제까지의 자료로 오늘 담을 코인
    if top:
        v30 = vol[alts].rolling(30).mean().shift(1)
        rank = v30.where(ok).rank(axis=1, ascending=False)
        ok = ok & (rank <= top)
    n = ok.sum(axis=1)
    ar = (r.where(ok)).sum(axis=1) / n.replace(0, np.nan)
    af = (F.where(ok)).sum(axis=1) / n.replace(0, np.nan)
    return ar.fillna(0.0), af.fillna(0.0), n


def run(ar, af, br, bf, mode, fc):
    spread = (1 + ar - br).cumprod()
    e = sum((spread > spread.rolling(n, min_periods=n).mean()).astype(float) for n in NS) / len(NS)
    x = {"A1 양쪽": 2 * e - 1, "A2 알트 숏 쪽만": -(1 - e), "A3 알트 롱 쪽만": e, "늘 알트 숏 · BTC 롱": e * 0 - 1, "늘 알트 롱 · BTC 숏": e * 0 + 1}[mode]
    xs = x.shift(1).fillna(0.0)
    gross = xs * 0.5 * ((ar - af) - (br - bf))
    cost = (x - xs).abs().shift(1).fillna(0.0) * fc + xs.abs() * 0.5 * 0.05 / 7 * fc
    r = (gross - cost)[START:]
    return r, float((x - xs).abs()[START:].sum() / (len(r) / 365)), float((xs[START:] > 0).mean()), float((xs[START:] < 0).mean())


def spans(r):
    return {"전체": r, "찾는 기간": r[r.index < SPLIT], "확인 기간": r[r.index >= SPLIT]}


def main():
    px, vol, fd = load()
    br, bf = px["BTC"].pct_change(fill_method=None).fillna(0.0), fd["BTC"].fillna(0.0)
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    B = {"전부": basket(px, vol, fd), "상위 20": basket(px, vol, fd, 20)}
    print("알트 수(해마다 평균): " + " ".join(f"{y} {B['전부'][2][B['전부'][2].index.year == y].mean():.0f}" for y in range(2020, 2027)))
    R = {}
    for name, bk, mode in (("A1 양쪽", "전부", "A1 양쪽"), ("A2 알트 숏 쪽만", "전부", "A2 알트 숏 쪽만"), ("A3 알트 롱 쪽만", "전부", "A3 알트 롱 쪽만"), ("A1t 양쪽 · 상위 20", "상위 20", "A1 양쪽"),
                           ("(견줌) 늘 알트 숏 · BTC 롱", "전부", "늘 알트 숏 · BTC 롱"), ("(견줌) 늘 알트 롱 · BTC 숏", "전부", "늘 알트 롱 · BTC 숏")):
        ar, af, _ = B[bk]
        r, turn, lg, sh = run(ar, af, br, bf, mode, 0.001)
        rh = run(ar, af, br, bf, mode, 0.0025)[0]
        lo, hi, pz = boot(r)
        row = dict(기본={sp: st(x) for sp, x in spans(r).items()}, 견고성={sp: st(x) for sp, x in spans(rh).items()}, 부트=dict(lo=lo, hi=hi, 영아래=pz), 회전=turn, 롱인날=lg, 숏인날=sh,
                   해={y: float((1 + r[r.index.year == y]).prod() - 1) for y in range(2020, 2027)})
        R[name] = row
        b, h = row["기본"], row["견고성"]
        print(f"{name:22s} | 전체 연 {b['전체']['연'] * 100:+6.1f}% 샤프 {b['전체']['샤프']:+.2f} [{lo:+.2f}, {hi:+.2f}] 낙폭 {b['전체'].get('낙폭', 0) * 100:.0f}% | 찾는 {b['찾는 기간']['연'] * 100:+6.1f}% {b['찾는 기간']['샤프']:+.2f} | 확인 {b['확인 기간']['연'] * 100:+6.1f}% {b['확인 기간']['샤프']:+.2f} 낙폭 {b['확인 기간'].get('낙폭', 0) * 100:.0f}%"
              f" | 견고성 확인 {h['확인 기간']['연'] * 100:+6.1f}% {h['확인 기간']['샤프']:+.2f} | 알트 롱인 날 {lg * 100:.0f}% · 숏인 날 {sh * 100:.0f}% · 회전 {turn:.0f} | 해 " + " ".join(f"{v * 100:+.0f}" for v in row["해"].values()), flush=True)
    out["rows"] = R
    cand = {n: r for n, r in R.items() if n.startswith("A")}
    pick = max(cand, key=lambda n: cand[n]["기본"]["찾는 기간"]["샤프"])
    r = cand[pick]
    conds = dict(확인샤프=r["기본"]["확인 기간"]["샤프"] > 0.5, 견고성=r["견고성"]["확인 기간"]["연"] > 0, 구간=r["부트"]["lo"] > 0)
    verdict = "모의 검증 후보(시장 중립 다리)" if all(conds.values()) else "기각"
    print(f"고른 칸: {pick} (찾는 기간 샤프 {r['기본']['찾는 기간']['샤프']:+.2f}) → {conds} → {verdict}")
    out.update(고른칸=pick, 조건=conds, 판정=verdict)
    (C.OUT / "loop68.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
