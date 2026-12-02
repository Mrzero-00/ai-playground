"""LOOP.md 99회차: 모의 장부 점검(paper/ · paper_ml/ · paper_futures/ · paper_cand/ — 읽기만).
사용법: python3 scripts/lab/loop99.py   → data/lab/loop99.json
"""
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import common as C
from indicators import sma
from regime3 import hyst, ztrail

ROOT = Path(__file__).resolve().parents[2]


def main():
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    sig = {}
    for s in ("BTC", "ETH"):
        sp = pd.read_csv(C.ML / f"spot_{s}.csv", parse_dates=["date"], index_col="date").close.astype(float)
        pp = pd.read_csv(C.ML / f"perp_{s}.csv", parse_dates=["date"], index_col="date").close.astype(float)
        sig[s] = dict(ens=sum((sp > sma(sp, n)).astype(float) for n in (20, 50, 100, 200)) / 4, g=pd.Series(hyst(ztrail(pp, 30)), index=pp.index), spot=sp, perp=pp)
    # 1 · 2. 현물 모의 · ML 모의
    for name in ("paper", "paper_ml"):
        e = pd.read_csv(ROOT / name / "equity.csv", parse_dates=["날짜"])
        res = {}
        for mk, g in e.groupby("마켓"):
            s = mk.split("-")[1]
            same = n = 0
            for _, r in g.iterrows():
                bar = r.날짜 - pd.Timedelta(days=1)
                if bar in sig[s]["ens"].index:
                    n += 1
                    same += abs(float(sig[s]["ens"][bar]) - float(r.비중)) < 1e-9
            res[mk] = dict(시작=str(g.날짜.iloc[0].date()), 끝=str(g.날짜.iloc[-1].date()), 날=len(g), 비중평균=float(g.비중.mean()), 비중같은날=same, 견준날=n, 평가액=float(g.평가액.iloc[-1] / g.평가액.iloc[0] - 1), 보유=float(g.보유시_평가액.iloc[-1] / g.평가액.iloc[0] - 1))
            v = res[mk]
            print(f"[{name}] {mk} {v['시작']} ~ {v['끝']}({v['날']}일) | 비중 평균 {v['비중평균']:.2f} · 다시 셈한 앙상블과 같은 날 {same}/{n} | 모의 평가액 {v['평가액'] * 100:+.1f}% · 그냥 보유 {v['보유'] * 100:+.1f}%")
        out[name] = res
    # 3. 선물 모의 · 후보 모의
    for name in ("paper_futures", "paper_cand"):
        e = pd.read_csv(ROOT / name / "equity.csv", parse_dates=["날짜"])
        res = {}
        for (m, mk), g in e.groupby(["방식", "마켓"]):
            a, b = g.날짜.iloc[0], g.날짜.iloc[-1]
            pp = sig[mk]["perp"]
            ca, cb = a - pd.Timedelta(days=1), b - pd.Timedelta(days=1)
            px = float(pp[cb] / pp[ca] - 1) if ca in pp.index and cb in pp.index else None
            res[f"{m} · {mk}"] = dict(시작=str(a.date()), 끝=str(b.date()), 목표평균=float(g.목표.mean()), 평가액=float(g.평가액.iloc[-1] / 5000 - 1), 펀딩누적=float(g.펀딩누적.iloc[-1]), 값변화=px, 목표값들=sorted(set(g.목표.round(2).tolist())))
            v = res[f"{m} · {mk}"]
            print(f"[{name}] {m} · {mk} {v['시작']} ~ {v['끝']} | 목표 {v['목표값들']} | 평가액 {v['평가액'] * 100:+.2f}% · 펀딩 누적 {v['펀딩누적']:+.2f} USDT | 같은 기간 무기한 값 {px * 100:+.2f}%" + (f" → 1배 숏이면 {-px * 100:+.2f}%" if v["목표평균"] < 0 else ""))
        out[name] = res
    # 4. 선물 모의의 체결
    t = pd.read_csv(ROOT / "paper_futures" / "trades.csv")
    adv = t["중간가대비_불리"].astype(str).str.rstrip("%").astype(float) / 100
    fee = t.수수료.astype(float) / t.명목.astype(float).abs()
    out["체결"] = dict(건수=len(t), 불리평균=float(adv.mean()), 불리가운데=float(adv.median()), 불리가장큼=float(adv.max()), 수수료율=float(fee.median()), 명목가운데=float(t.명목.astype(float).abs().median()))
    c = out["체결"]
    print(f"[paper_futures 체결] {c['건수']}건(명목 가운데 {c['명목가운데']:,.0f} USDT) | 중간가 대비 불리: 평균 {c['불리평균'] * 1e4:.2f}bp · 가운데 {c['불리가운데'] * 1e4:.2f}bp · 가장 큼 {c['불리가장큼'] * 1e4:.2f}bp | 수수료율 {c['수수료율'] * 100:.3f}%")
    print("   방식별 건수: " + " · ".join(f"{k} {v}" for k, v in t.groupby("방식").size().items()) + " | 구분: " + " · ".join(f"{k} {v}" for k, v in t.groupby("구분").size().items()))
    p = out["paper"]
    same = sum(v["비중같은날"] for v in p.values())
    n = sum(v["견준날"] for v in p.values())
    out["읽기"] = dict(비용="비용 가정이 맞거나 넉넉하다" if c["불리평균"] <= 0.0005 else "모의 체결의 불리가 가정보다 크다", 판단="모의도 틀과 같은 판단을 한다" if n and same / n > 0.9 else "모의의 판단이 틀과 어긋난 날이 있다", 같은날=same, 견준날=n)
    print(f"읽기: {out['읽기']['비용']} · {out['읽기']['판단']}({same}/{n})")
    (C.OUT / "loop99.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
