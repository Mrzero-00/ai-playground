"""숏 손절 폭 3 · 5 · 8 · 10% 와 4시간마다 확인 (RESEARCH.md 같은 이름, 2026-12-01 등록). short_2h.sim 을 그대로 쓴다(장중 확인 간격만 4시간).
사용법: python3 scripts/lab/short_sl.py   → data/lab/short_sl.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import short_2h as H
import short_tp as T

START, END, PERIODS, COSTS = T.START, T.END, T.PERIODS, T.COSTS
WIDTHS = (0.03, 0.05, 0.08, 0.10)
CAD = {"D": "다음 날 다시", "H1": "4시간마다(일봉 신호)", "H2": "4시간마다(장 다시 계산)", "H3": "익절 뒤 4시간 · 손절 뒤 다음 날"}
BASE = "V0 기준 (B1, 익절 · 손절 없음)"
CELLS = [(BASE, None, None, "D")] + [(f"손절 {w * 100:g}% 만 · {CAD[c]}", None, w, c) for w in WIDTHS for c in ("D", "H1", "H2")] \
    + [(f"익절 3% + 손절 5% · {CAD[c]}", 0.03, 0.05, c) for c in ("H1", "H2", "H3")]


def main():
    P = T.load()
    rows = {}
    for name, tp, sl, cad in CELLS:
        row = rows.setdefault(name, dict(tp=tp, sl=sl, cad=cad))
        for cn, (fc, sc) in COSTS.items():
            for basis in ("가", "나"):
                res = {s: H.sim(p, tp, sl, cad, fc, sc, basis, step=4) for s, p in P.items()}
                port = sum(r[0] for r in res.values()) / len(res)
                ends = {y: float(port[port.index.year == y].iloc[-1]) for y in range(2020, 2027)}
                row.setdefault(cn, {})[basis] = dict(
                    T.stats(port), 기간={pn: T.stats(port[(port.index >= pd.Timestamp(a) - pd.Timedelta(days=1)) & (port.index <= b)]) for pn, (a, b) in PERIODS.items()},
                    해={str(y): ends[y] / (ends[y - 1] if y > 2020 else 1.0) - 1 for y in ends}, 뒤2021=T.stats(port[port.index >= "2020-12-31"]),
                    코인={s: float(r[0].iloc[-1]) for s, r in res.items()}, 횟수={k: int(sum(r[1][k] for r in res.values())) for k in ("익절", "손절", "신호정리", "청산", "장중진입")},
                    청산날짜={s: r[2] for s, r in res.items() if r[2]})
    b = rows[BASE]
    for name, r in rows.items():
        if name == BASE:
            continue
        crit = {"1 샤프 · MDD (두 기간)": all(r["기본"]["나"]["기간"][p]["샤프"] > b["기본"]["나"]["기간"][p]["샤프"] and r["기본"]["나"]["기간"][p]["MDD"] >= b["기본"]["나"]["기간"][p]["MDD"] - 0.05 for p in PERIODS),
                "2 견고성 비용": all(r["견고성"]["나"]["기간"][p]["샤프"] > b["견고성"]["나"]["기간"][p]["샤프"] for p in PERIODS),
                "3 마지막 평가액 ≥ V0": r["기본"]["나"]["배"] >= b["기본"]["나"]["배"]}
        r["판정"], r["통과"] = crit, all(crit.values())
    npass = sum(rows[f"손절 {w * 100:g}% 만 · {CAD['D']}"]["통과"] for w in WIDTHS)
    out = {"made": datetime.now().isoformat(timespec="seconds"), "기간": [START, END], "rows": rows, "손절 폭 견고성": {"다음 날 다시에서 통과한 폭 수": int(npass), "도움이 된다고 봄": bool(npass >= 3)}}
    (C.OUT / "short_sl.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"== {START} → {END} · USDT · 기본 비용 · 청산 기준 (나) | (가)")
    for name, r in rows.items():
        a, k, h = r["기본"]["나"], r["기본"]["가"], r["견고성"]["나"]
        p1, p2 = a["기간"]["2020~2021"], a["기간"]["2022~2026"]
        print(f"   {name:40s} {a['배']:6.1f}배 샤프 {a['샤프']:.2f} MDD {a['MDD'] * 100:4.0f}% | 앞 {p1['샤프']:.2f}/{p1['MDD'] * 100:.0f}% 뒤 {p2['샤프']:.2f}/{p2['MDD'] * 100:.0f}% 뒤연 {p2['연복리'] * 100:+.1f}%"
              f" | 2021~ {a['뒤2021']['배']:5.2f}배 {a['뒤2021']['샤프']:.2f} | 견고성 {h['배']:5.1f}배 {h['샤프']:.2f} (앞 {h['기간']['2020~2021']['샤프']:.2f} 뒤 {h['기간']['2022~2026']['샤프']:.2f}) | (가) {k['배']:5.1f}배 {k['청산날짜'] or '-'}"
              f" | 익절 {a['횟수']['익절']} 손절 {a['횟수']['손절']} 신호 {a['횟수']['신호정리']} 장중 {a['횟수']['장중진입']} · BTC {a['코인']['BTC']:.1f} ETH {a['코인']['ETH']:.1f}"
              f" | {'기준' if name == BASE else ('통과' if r['통과'] else '기각 ' + ''.join('O' if v else 'X' for v in r['판정'].values()))}")
    print("== 해마다 수익 (기본 비용, (나))")
    for name, r in rows.items():
        print(f"   {name:40s} " + " ".join(f"{v * 100:+6.0f}%" for v in r["기본"]["나"]["해"].values()))
    print("== 손절 폭 견고성:", out["손절 폭 견고성"])


if __name__ == "__main__":
    main()
