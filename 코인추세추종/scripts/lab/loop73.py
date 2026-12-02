"""LOOP.md 73회차: 실제 코인 아닌 무기한 자료로 71 · 72회차의 어림을 확인(따라가기 · 닫힌 때 · 크기 · 실제 몫).
사용법: python3 scripts/lab/loop73.py   → data/lab/loop73.json   (자료: fetch_tradfi.py)
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loop71 as L

TF = C.ML / "tradfi"
END = "2026-11-18"
PAIR = {"XAUUSDT": "금", "CLUSDT": "원유", "SPYUSDT": "S&P", "QQQUSDT": "나스닥"}
FUND71 = {"S&P": 0.0, "나스닥": 0.0, "금": 0.12, "원유": 0.0}


def daily(sym):
    return pd.read_csv(TF / f"perp_{sym}.csv", parse_dates=["date"], index_col="date").astype(float)


def hourly(sym):
    h = pd.read_csv(TF / f"h1_{sym}.csv")
    h.index = pd.to_datetime(h.pop("time"), utc=True)
    return h.astype(float)


def funding(sym):
    f = pd.read_csv(TF / f"funding_{sym}.csv")
    f.index = pd.to_datetime(f.pop("time"), utc=True, format="mixed")
    return f.rate.astype(float)


def ny_close(h):
    """뉴욕 16시에 닫힌 1시간봉의 종가 → 뉴욕 날짜."""
    ny = h.tz_convert("America/New_York")
    c = ny[ny.index.hour == 15].close
    c.index = pd.DatetimeIndex(c.index.date)
    return c


def track(perp, under):
    j = pd.concat([perp.rename("무기한"), under.rename("기초")], axis=1).dropna()
    j = j[j.index <= END]
    d = j.pct_change().dropna()
    w = j.resample("W-FRI").last().pct_change().dropna()
    yrs = (j.index[-1] - j.index[0]).days / 365
    tot = j.iloc[-1] / j.iloc[0] - 1
    return dict(시작=str(j.index[0].date()), 끝=str(j.index[-1].date()), 날=len(j), 하루상관=float(d.corr().iloc[0, 1]), 주상관=float(w.corr().iloc[0, 1]), 주=len(w),
                무기한수익=float(tot["무기한"]), 기초수익=float(tot["기초"]), 차이연=float(((1 + tot["무기한"]) / (1 + tot["기초"])) ** (1 / yrs) - 1),
                하루차이표준편차=float((d["무기한"] - d["기초"]).std()), 비율처음=float(j["무기한"].iloc[0] / j["기초"].iloc[0]), 비율끝=float(j["무기한"].iloc[-1] / j["기초"].iloc[-1]))


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    uni = json.loads((TF / "universe.json").read_text())
    A = L.assets()

    # 1. 따라가기
    t1 = {}
    for sym, name in PAIR.items():
        perp = daily(sym).close if sym == "XAUUSDT" else ny_close(hourly(sym))
        t1[sym] = track(perp, A[name])
        r = t1[sym]
        print(f"① {sym:8s} 대 {name:4s} | {r['시작']} ~ {r['끝']} ({r['날']}일 · {r['주']}주) | 상관 하루 {r['하루상관']:.3f} · 주 {r['주상관']:.3f} | 수익 무기한 {r['무기한수익'] * 100:+.1f}% · 기초 {r['기초수익'] * 100:+.1f}% → 차이 연 {r['차이연'] * 100:+.1f}%p | 하루 차이의 표준편차 {r['하루차이표준편차'] * 100:.2f}%")
    c1 = {s: (r["주상관"] >= 0.95 and abs(r["차이연"]) <= 0.03) for s, r in t1.items()}
    out["따라가기"] = t1

    # 2. 닫힌 때(지수 무기한)
    t2 = {}
    for sym, name in (("SPYUSDT", "S&P"), ("QQQUSDT", "나스닥")):
        h = hourly(sym)
        h = h[h.index <= pd.Timestamp(END, tz="UTC") + pd.Timedelta(days=1)]
        r = np.log(h.close).diff().dropna()
        ny = r.index.tz_convert("America/New_York")
        sess = (ny.dayofweek < 5) & (ny.hour >= 9) & (ny.hour <= 15)
        share = float((r[~sess] ** 2).sum() / (r ** 2).sum())
        hours = float((~sess).mean())
        vol = h.quote_volume.reindex(r.index)
        vshare = float(vol[~sess].sum() / vol.sum())
        cu = h.close
        fri = cu[(cu.index.dayofweek == 4) & (cu.index.hour == 20)]   # 금 21시 UTC 에 닫힌 봉
        moves, hit = [], []
        idx = A[name]
        for ts, p0 in fri.items():
            t1_ = ts + pd.Timedelta(days=2, hours=1)   # 일 21시에 열려 22시에 닫힌 봉
            if t1_ not in cu.index:
                continue
            mv = float(cu[t1_] / p0 - 1)
            d0, d1 = pd.Timestamp(ts.date()), pd.Timestamp(ts.date()) + pd.Timedelta(days=3)
            if d0 in idx.index and d1 in idx.index and abs(mv) > 0:
                hit.append(np.sign(mv) == np.sign(idx[d1] / idx[d0] - 1))
            moves.append(mv)
        mv = np.array(moves)
        t2[sym] = dict(정규장밖_움직임몫=share, 정규장밖_시간몫=hours, 정규장밖_거래대금몫=vshare, 주말수=len(mv), 주말_평균절대=float(np.abs(mv).mean()), 주말_가장큰=float(mv[np.abs(mv).argmax()]), 월요일방향일치=float(np.mean(hit)) if hit else None, 견준주말=len(hit))
        x = t2[sym]
        print(f"② {sym} | 정규장 밖: 시간의 {hours * 100:.0f}% · 움직임(제곱합)의 {share * 100:.0f}% · 거래대금의 {vshare * 100:.0f}% | 주말(금 21시 ~ 일 22시 UTC) {len(mv)}번: 평균 |{x['주말_평균절대'] * 100:.2f}%| · 가장 큰 {x['주말_가장큰'] * 100:+.2f}% · 월요일 지수 종가 방향과 맞은 비율 {x['월요일방향일치'] * 100:.0f}% ({len(hit)}번)")
    out["닫힌때"] = t2

    # 3. 크기
    med = {}
    for sym in uni:
        f = TF / f"perp_{sym}.csv"
        if f.exists():
            d = pd.read_csv(f)
            if len(d) >= 5:
                med[sym] = float(d.quote_volume.astype(float).tail(30).median())
    s = pd.Series(med).sort_values(ascending=False)
    core = {k: med.get(k) for k in ("XAUUSDT", "XAGUSDT", "CLUSDT", "SPYUSDT", "QQQUSDT", "IWMUSDT")}
    print(f"③ 하루 거래대금(최근 30일 가운데 값, USDT): 종목 {len(s)}개 · 1억 넘는 것 {(s > 1e8).sum()}개 · 1천만 넘는 것 {(s > 1e7).sum()}개 · 1백만 넘는 것 {(s > 1e6).sum()}개 · 가운데 종목 {s.median() / 1e6:.2f}백만")
    print("   위 15: " + " ".join(f"{k[:-4]} {v / 1e6:.0f}" for k, v in s.head(15).items()) + " (백만)")
    print("   여섯: " + " ".join(f"{k[:-4]} {v / 1e6:.1f}백만(최소 주문 {uni[k]['최소주문']} · 단위 {uni[k]['수량단위']})" for k, v in core.items()))
    c3 = all(core[k] > 1e7 for k in PAIR)
    out["크기"] = dict(여섯=core, 순위=s.head(40).to_dict(), 일억=int((s > 1e8).sum()), 천만=int((s > 1e7).sum()), 백만=int((s > 1e6).sum()), 종목=len(s))

    # 4. 실제 몫 대 어림 몫
    t4 = {}
    for sym, name in PAIR.items():
        px = A[name]
        px = px[px > 0]
        e = sum((px > px.rolling(n, min_periods=n).mean()).astype(float) for n in L.NS) / len(L.NS)
        d = daily(sym)
        d = d[d.index <= END]
        days = d.index
        ee = e.reindex(pd.date_range(px.index[0], END)).ffill().reindex(days).ffill().fillna(0.0)
        es = ee.shift(1).fillna(0.0)                      # 어제 기초 자산 종가로 정한 비중을 오늘 일봉 동안 든다
        f = funding(sym)
        fd = f.groupby(f.index.tz_convert(None).normalize()).sum().reindex(days).fillna(0.0)
        pr = d.close.pct_change().fillna(0.0)
        cost = 0.001 * (ee - es).abs().shift(1).fillna(0.0)
        real = es * (pr - fd) - cost
        proxy = L.sleeve(A[name], FUND71[name], 0.001)[0].reindex(days).fillna(0.0)
        real, proxy, es2, pr2, fd2 = real.iloc[1:], proxy.iloc[1:], es.iloc[1:], pr.iloc[1:], fd.iloc[1:]
        yrs = len(real) / 365
        t4[sym] = dict(시작=str(days[1].date()), 날=len(real), 평균비중=float(es2.mean()), 실제=float((1 + real).prod() - 1), 어림=float((1 + proxy).prod() - 1),
                       실제값몫=float((1 + es2 * pr2).prod() - 1), 실제펀딩=float((es2 * fd2).sum()), 실제펀딩연=float(fd2.mean() * 365), 든동안펀딩연=float((es2 * fd2).sum() / es2.sum() * 365) if es2.sum() > 0 else 0.0, 가정펀딩연=FUND71[name], 들기만=float((1 + pr2).prod() - 1), 해=yrs)
        x = t4[sym]
        print(f"④ {sym:8s} | {x['시작']} ~ ({x['날']}일, 평균 비중 {x['평균비중']:.2f}) | 실제 몫 {x['실제'] * 100:+.1f}% (값 {x['실제값몫'] * 100:+.1f}% · 낸 펀딩 {x['실제펀딩'] * 100:.1f}%) · 어림 몫 {x['어림'] * 100:+.1f}% → 차이 {(x['실제'] - x['어림']) * 100:+.1f}%p | 실제 펀딩 연 {x['실제펀딩연'] * 100:+.1f}% · 든 동안 {x['든동안펀딩연'] * 100:+.1f}% (가정 {x['가정펀딩연'] * 100:.0f}%) | 무기한을 들기만 {x['들기만'] * 100:+.1f}%")
    c4 = {s: abs(r["실제"] - r["어림"]) <= 0.03 for s, r in t4.items()}
    out["실제몫"] = t4
    # 진단(판정을 바꾸지 않는다): 잰 것에 맞춰 금 펀딩 20% · 원유 빼고 다시 본 71회차 P2
    import futkit as FK
    import loop72 as L2
    P = FK.load()
    R = L2.build(P, {**L2.BASE_F, "금": 0.20}, 0.001, "기본")
    Rh = L2.build(P, {**L2.HARD_F, "금": 0.20}, 0.0025, "견고성")
    keep = [c for c in R.columns if c != "원유"]
    adj, adjh = L.spans(L.blend(R[keep], "변동성 반비례")), L.spans(L.blend(Rh[keep], "변동성 반비례", 0.0025))
    p0 = L.spans(L.blend(R[["BTC", "ETH"]], "같은 비중"))
    print(f"⑤ (진단) 금 펀딩 20% · 원유 뺀 다섯 몫 변동성 반비례 | 전체 연 {adj['전체']['연'] * 100:+.1f}% 샤프 {adj['전체']['샤프']:.2f} 낙폭 {adj['전체']['낙폭'] * 100:.0f}% | 찾는 {adj['찾는 기간']['샤프']:.2f} | 확인 {adj['확인 기간']['연'] * 100:+.1f}% {adj['확인 기간']['샤프']:.2f} 낙폭 {adj['확인 기간']['낙폭'] * 100:.0f}% | 견고성 확인 {adjh['확인 기간']['샤프']:.2f} | 코인만 P0: 전체 {p0['전체']['샤프']:.2f} · 찾는 {p0['찾는 기간']['샤프']:.2f} · 확인 {p0['확인 기간']['샤프']:.2f}")
    out["고친P2"] = dict(기본=adj, 견고성=adjh)
    conds = {"① 따라간다": c1, "③ 크기": bool(c3), "④ 어림이 맞다": c4}
    ok = all(c1.values()) and c3 and all(c4.values())
    verdict = "71 · 72회차의 어림은 쓸 만하다" if ok else "어긋난 곳이 있다"
    print(f"조건: {conds} → {verdict}")
    out.update(조건={"따라간다": c1, "크기": bool(c3), "어림": c4}, 판정=verdict)
    (C.OUT / "loop73.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
