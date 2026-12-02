"""LOOP.md 86회차: 백테스트 틀이 실전 봇을 재현하는가 — 실전 장부(live_binance/, 읽기만)와 디스크의 일봉으로 다시 셈한 판단 · 손익을 대조.
키 · 주문 · 계정 조회 없음(공개 펀딩 내역만 받는다). 사용법: python3 scripts/lab/loop86.py   → data/lab/loop86.json
"""
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import common as C
from indicators import sma
from regime3 import hyst, ztrail

LIVE = Path(__file__).resolve().parents[2] / "live_binance"
BUF = {"BTC": (0.001, 0.01), "ETH": (0.001, 0.01)}   # 수량 단위 · 여유


def funding_recent(sym):
    """공개 펀딩 내역(최근 100번). (시각, 값)"""
    req = urllib.request.Request(f"https://fapi.binance.com/fapi/v1/fundingRate?symbol={sym}USDT&limit=100", headers={"User-Agent": "python-urllib"})
    rows = json.load(urllib.request.urlopen(req, timeout=30))
    return pd.Series({pd.Timestamp(r["fundingTime"], unit="ms").floor("s"): float(r["fundingRate"]) for r in rows})


def main():
    eq = pd.read_csv(LIVE / "equity.csv", parse_dates=["날짜"])
    tr = pd.read_csv(LIVE / "trades.csv")
    out = {"made": datetime.now().isoformat(timespec="seconds"), "판단": [], "수량": [], "평가액": [], "비용": []}
    same, n = 0, 0
    worst = 0.0
    for sym in ("BTC", "ETH"):
        sp = pd.read_csv(C.ML / f"spot_{sym}.csv", parse_dates=["date"], index_col="date").close.astype(float)
        pp = pd.read_csv(C.ML / f"perp_{sym}.csv", parse_dates=["date"], index_col="date").close.astype(float)
        ens = sum((sp > sma(sp, n_)).astype(float) for n_ in (20, 50, 100, 200)) / 4
        g = pd.Series(hyst(ztrail(pp, 30)), index=pp.index)
        fr = funding_recent(sym)
        e = eq[eq.코인 == sym]
        last = e.groupby("날짜").last()      # 그날의 마지막 줄
        first = e.groupby("날짜").first()
        # 1. 판단
        for d, r in first.iterrows():
            bar = d - pd.Timedelta(days=1)
            if bar not in ens.index or bar not in g.index:
                continue
            ok = abs(float(ens[bar]) - float(r.현물비중)) < 1e-9 and int(g[bar]) == int(r.장)
            same += ok
            n += 1
            out["판단"].append(dict(코인=sym, 날짜=str(d.date()), 실전비중=float(r.현물비중), 틀비중=float(ens[bar]), 실전장=int(r.장), 틀장=int(g[bar]), 같음=bool(ok)))
        # 2. 수량: 숏 잡은 체결마다
        t = tr[(tr.코인 == sym) & (tr.구분 == "숏 잡기")]
        qty = 0.0
        for _, x in t.iterrows():
            day = pd.Timestamp(x.시각[:10])
            Erow = e[e.날짜 == day].iloc[-1]
            qty = float(Erow.숏수량)
            E = float(Erow.평가액)
            px = float(x.가격)
            target = E / px
            rule = np.floor(E / (px * (1 + BUF[sym][1])) / BUF[sym][0] + 1e-9) * BUF[sym][0]
            out["수량"].append(dict(코인=sym, 시각=x.시각[:16], 몫평가액=E, 값=px, 실전수량=qty, 틀목표=target, 비=qty / target, 봇규칙으로=float(rule)))
            print(f"② {sym} {x.시각[:16]} 몫 {E:8.2f} USDT · 값 {px:,.2f} | 실전 숏 {qty} · 틀의 목표 {target:.5f} → {qty / target * 100:.1f}% (봇 규칙으로 다시 셈 {rule:.3f})")
            out["비용"].append(dict(코인=sym, 시각=x.시각[:16], USDT=float(x.USDT), 수수료율=float(x.수수료) / float(x.USDT)))
        # 3. 평가액: 날마다(그날 첫 줄 − 앞날 마지막 줄)
        days = sorted(first.index)
        for a, b in zip(days[:-1], days[1:]):
            q = float(last.loc[a].숏수량)
            ca, cb = a - pd.Timedelta(days=1), b - pd.Timedelta(days=1)
            if ca not in pp.index or cb not in pp.index:
                continue
            fd = fr[(fr.index > a) & (fr.index <= b)]            # 그 사이의 펀딩(00:00 UTC b 포함)
            model = -q * (pp[cb] - pp[ca]) + q * pp[cb] * fd.sum()
            live = float(first.loc[b].평가액) - float(last.loc[a].평가액)
            gap = (live - model) / float(last.loc[a].평가액)
            worst = max(worst, abs(gap)) if a > days[0] else worst
            out["평가액"].append(dict(코인=sym, 구간=f"{a.date()} → {b.date()}", 숏=q, 실전변화=live, 틀변화=float(model), 차이비=float(gap), 첫구간=bool(a == days[0])))
            print(f"③ {sym} {a.date()} → {b.date()} 숏 {q} | 실전 평가액 변화 {live:+.4f} · 틀의 셈(값 변화 + 펀딩 {q * pp[cb] * fd.sum():+.4f}) {model:+.4f} → 차이 {live - model:+.4f} USDT (평가액의 {gap * 100:+.3f}%)" + (" [시작 날 — 장부의 시각이 다르다]" if a == days[0] else ""))
        # 같은 기간 수익: 실전 대 틀(목표를 다 잡았다고 볼 때)
        a, b = days[1], days[-1]
        live_r = float(first.loc[b].평가액) / float(last.loc[a].평가액) - 1
        ca, cb = a - pd.Timedelta(days=1), b - pd.Timedelta(days=1)
        fd = fr[(fr.index > a) & (fr.index <= b)].sum()
        frame_r = -(pp[cb] / pp[ca] - 1) + fd
        q = float(last.loc[a].숏수량)
        hedge = q * pp[ca] / float(last.loc[a].평가액)
        out[f"수익_{sym}"] = dict(구간=f"{a.date()} → {b.date()}", 실전=live_r, 틀=float(frame_r), 실전숏비=float(hedge), 틀에숏비곱=float(frame_r * hedge), 값변화=float(pp[cb] / pp[ca] - 1))
        print(f"   {sym} {a.date()} → {b.date()}: 무기한 값 {(pp[cb] / pp[ca] - 1) * 100:+.2f}% | 실전 몫 수익 {live_r * 100:+.2f}% · 틀(몫 전부 1배 숏) {frame_r * 100:+.2f}% · 실전의 숏 크기({hedge * 100:.0f}%)를 곱하면 {frame_r * hedge * 100:+.2f}%")
    fees = [c["수수료율"] for c in out["비용"]]
    print(f"① 판단: {n}번(날 × 코인) 가운데 틀과 같은 것 {same}번")
    print(f"④ 수수료율: " + " · ".join(f"{f * 100:.3f}%" for f in fees) + " (틀의 가정은 수수료 + 미끄러짐 0.10%)")
    read = "틀이 봇을 재현한다" if same == n and worst <= 0.001 else "어긋난 곳이 있다"
    print(f"읽기: 판단 {same}/{n} · 평가액 변화 차이의 가장 큰 값 {worst * 100:.3f}%(시작 날 뺌) → {read}")
    out.update(판단같음=same, 판단수=n, 가장큰차이=worst, 읽기=read)
    (C.OUT / "loop86.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
