"""실전 B1 + 숏 익절 3% · 손절 5% (RESEARCH.md 같은 이름, 2026-12-01 등록).
B1: 현물 비중 e + 하락장이면 쉬는 (1 − e) 를 1배 숏, e 나 숏 목표가 바뀐 날에만 거래. 여기에 숏을 무기한 1시간봉으로 보며 익절 · 손절을 더한다.
갚은 뒤 다시 잡기 R1 다음 하락장까지 쉼 · R2 다음 날 다시 · R3 익절 뒤 다음 날 · 손절 뒤 다음 하락장. 코인마다 따로, USDT, 실제 펀딩.
사용법: python3 scripts/lab/short_tp.py   → data/lab/short_tp.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import levlong as LV
import regime_futures as R
from regime3 import hyst, ztrail

START, END = "2020-01-01", R.END
PERIODS = LV.PERIODS
COSTS = {"기본": (0.001, 0.0015), "견고성": (0.0025, 0.003)}  # (선물, 현물) 편도
LIQ = 1 + 1 - LV.MM  # 1배 격리 숏: 진입가 × 1.995
CELLS = [("V0 기준 (B1, 익절 · 손절 없음)", None, None, "R2"),
         ("익절 3% + 손절 5% · R1 다음 하락장까지 쉼", 0.03, 0.05, "R1"), ("익절 3% + 손절 5% · R2 다음 날 다시", 0.03, 0.05, "R2"), ("익절 3% + 손절 5% · R3 익절 뒤 다음 날 · 손절 뒤 쉼", 0.03, 0.05, "R3"),
         ("익절 3% 만 · R1", 0.03, None, "R1"), ("익절 3% 만 · R2", 0.03, None, "R2"), ("손절 5% 만 · R1", None, 0.05, "R1"), ("손절 5% 만 · R2", None, 0.05, "R2")]
BASE = CELLS[0][0]


def load():
    D = LV.load()
    out = {}
    for s, d in D.items():
        d["g"] = hyst(ztrail(d.close, 30))
        h = pd.read_csv(C.ML / f"perp1h_{s}.csv", parse_dates=["time"], index_col="time")[["open", "high", "low"]].astype(float)
        h = h[~h.index.duplicated()].sort_index()
        days = h.index.normalize()
        lo, hi = np.searchsorted(days, d.index, "left"), np.searchsorted(days, d.index, "right")
        out[s] = (d, h.open.tolist(), h.high.tolist(), h.low.tolist(), lo, hi)
    return out


def sim(pack, tp, sl, rule, fc, sc, basis):
    d, ho, hh, hl, lo, hi = pack
    F, S, e, g, fund, shi = (d[k].to_numpy() for k in ("close", "s_close", "ens", "g", "fund", "s_high"))
    i0 = int(np.searchsorted(d.index, pd.Timestamp(START))) - 1
    cash, sq, hq, entry, e_last, m_last, blocked = 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, False
    eq, cnt, liqs, short_pnl = [1.0], dict(익절=0, 손절=0, 신호정리=0, 청산=0, 숏인날=0), [], 0.0
    for i in range(i0, len(d) - 1):
        E = cash + sq * S[i] + hq * (entry - F[i])
        bear = g[i] < 0
        if not bear:
            blocked = False
        want = (1 - e[i]) if (bear and not blocked) else 0.0
        if e[i] != e_last or want != m_last or (hq == 0 and want > 0):
            diff = e[i] * E - sq * S[i]
            if abs(diff) > 1e-12:
                cash -= diff + sc * abs(diff)
                sq = e[i] * E / S[i]
            N, cur = want * E, hq * F[i]
            if N == 0:
                if hq > 0:
                    cash += hq * (entry - F[i]) - fc * cur
                    short_pnl -= fc * cur / E
                    hq, cnt["신호정리"] = 0.0, cnt["신호정리"] + 1
            elif hq == 0:
                hq, entry = N / F[i], F[i]
                cash -= fc * N
                short_pnl -= fc * N / E
            elif N < cur - 1e-12:  # 줄일 때는 다 갚고 다시 잡는다
                cash += hq * (entry - F[i]) - fc * (cur + N)
                short_pnl -= fc * (cur + N) / E
                hq, entry = N / F[i], F[i]
            elif N > cur + 1e-12:
                add = (N - cur) / F[i]
                entry = (entry * hq + F[i] * add) / (hq + add)
                hq += add
                cash -= fc * (N - cur)
                short_pnl -= fc * (N - cur) / E
            e_last, m_last = e[i], want
        j = i + 1
        E0, mark0 = cash + sq * S[i] + hq * (entry - F[i]), F[i]
        if hq > 0:
            px = None
            for k in range(lo[j], hi[j]):
                if sl and hh[k] >= entry * (1 + sl):
                    px, why = max(ho[k], entry * (1 + sl)), "손절"
                elif hh[k] >= entry * LIQ and (basis == "가" or shi[j] >= entry * LIQ):
                    px, why = entry * LIQ, "청산"
                elif tp and hl[k] <= entry * (1 - tp):
                    px, why = min(ho[k], entry * (1 - tp)), "익절"
                if px is not None:
                    break
            if px is not None:
                cash += hq * (entry - px) - (fc * hq * px if why != "청산" else 0.0)
                short_pnl += (hq * (mark0 - px) - (fc * hq * px if why != "청산" else 0.0)) / E0
                cnt[why] += 1
                if why == "청산":
                    liqs.append(str(d.index[j].date()))
                blocked = rule == "R1" or (rule == "R3" and why != "익절")
                hq, m_last = 0.0, 0.0
            else:
                f = hq * F[j] * fund[j]
                cash += f
                short_pnl += (hq * (mark0 - F[j]) + f) / E0
                cnt["숏인날"] += 1
        eq.append(cash + sq * S[j] + hq * (entry - F[j]))
    idx = d.index[i0:]
    return pd.Series(eq, index=idx), cnt, liqs, short_pnl


def stats(eq):
    r = eq.pct_change().iloc[1:].fillna(0.0)
    yrs = (eq.index[-1] - eq.index[0]).days / 365
    return {"배": float(eq.iloc[-1] / eq.iloc[0]), "연복리": float((eq.iloc[-1] / eq.iloc[0]) ** (1 / yrs) - 1), "샤프": float(r.mean() / r.std() * np.sqrt(365)) if r.std() > 0 else 0.0,
            "MDD": float((eq / eq.cummax() - 1).min())}


def main():
    P = load()
    rows = {}
    for name, tp, sl, rule in CELLS:
        row = rows.setdefault(name, {})
        for cn, (fc, sc) in COSTS.items():
            for basis in ("가", "나"):
                res = {s: sim(p, tp, sl, rule, fc, sc, basis) for s, p in P.items()}
                port = sum(r[0] for r in res.values()) / len(res)
                ends = {y: float(port[port.index.year == y].iloc[-1]) for y in range(2020, 2027)}
                sm = dict(stats(port), 기간={pn: stats(port[(port.index >= pd.Timestamp(a) - pd.Timedelta(days=1)) & (port.index <= b)]) for pn, (a, b) in PERIODS.items()},
                          해={str(y): ends[y] / (ends[y - 1] if y > 2020 else 1.0) - 1 for y in ends}, 코인={s: float(r[0].iloc[-1]) for s, r in res.items()},
                          횟수={k: int(sum(r[1][k] for r in res.values())) for k in ("익절", "손절", "신호정리", "청산")},
                          숏인날={s: r[1]["숏인날"] / (len(r[0]) - 1) for s, r in res.items()}, 청산날짜={s: r[2] for s, r in res.items() if r[2]},
                          숏다리합={s: float(r[3]) for s, r in res.items()})
                if cn == "기본" and basis == "나":
                    sm["2026 달마다"] = {f"{t:%m}": float(v) for t, v in (port[port.index.year == 2026].groupby(port[port.index.year == 2026].index.to_period("M")).last() / ends[2025]).to_timestamp().items()}
                row.setdefault(cn, {})[basis] = sm
    b = rows[BASE]
    for name, r in rows.items():
        if name == BASE:
            continue
        crit = {"1 샤프 · MDD (두 기간)": all(r["기본"]["나"]["기간"][p]["샤프"] > b["기본"]["나"]["기간"][p]["샤프"] and r["기본"]["나"]["기간"][p]["MDD"] >= b["기본"]["나"]["기간"][p]["MDD"] - 0.05 for p in PERIODS),
                "2 견고성 비용": all(r["견고성"]["나"]["기간"][p]["샤프"] > b["견고성"]["나"]["기간"][p]["샤프"] for p in PERIODS),
                "3 마지막 평가액 ≥ V0": r["기본"]["나"]["배"] >= b["기본"]["나"]["배"]}
        r["판정"], r["통과"] = crit, all(crit.values())
    (C.OUT / "short_tp.json").write_text(json.dumps({"made": datetime.now().isoformat(timespec="seconds"), "기간": [START, END], "rows": rows}, ensure_ascii=False, indent=1))
    print(f"== {START} → {END} · USDT · 기본 비용 · 청산 기준 (나) 현물 가격 | (가) 선물 1시간봉")
    for name, r in rows.items():
        a, k, h = r["기본"]["나"], r["기본"]["가"], r["견고성"]["나"]
        p1, p2 = a["기간"]["2020~2021"], a["기간"]["2022~2026"]
        print(f"   {name:36s} {a['배']:6.1f}배 연 {a['연복리'] * 100:+5.1f}% 샤프 {a['샤프']:.2f} MDD {a['MDD'] * 100:4.0f}% | 앞 {p1['샤프']:.2f}/{p1['MDD'] * 100:.0f}% 뒤 {p2['샤프']:.2f}/{p2['MDD'] * 100:.0f}% 뒤연 {p2['연복리'] * 100:+.1f}%"
              f" | 견고성 {h['배']:5.1f}배 {h['샤프']:.2f} | (가) {k['배']:5.1f}배 MDD {k['MDD'] * 100:.0f}% 청산 {k['청산날짜'] or '-'} | 익절 {a['횟수']['익절']} 손절 {a['횟수']['손절']} 신호 {a['횟수']['신호정리']}"
              f" · 숏인 날 BTC {a['숏인날']['BTC'] * 100:.0f}% ETH {a['숏인날']['ETH'] * 100:.0f}% · 숏 다리 합 BTC {a['숏다리합']['BTC'] * 100:+.0f}% ETH {a['숏다리합']['ETH'] * 100:+.0f}% · BTC {a['코인']['BTC']:.1f}배 ETH {a['코인']['ETH']:.1f}배"
              f" | {'기준' if name == BASE else ('통과' if r['통과'] else '기각 ' + ''.join('O' if v else 'X' for v in r['판정'].values()))}")
    print("== 해마다 수익 (기본 비용, (나))")
    for name, r in rows.items():
        print(f"   {name:36s} " + " ".join(f"{v * 100:+6.0f}%" for v in r["기본"]["나"]["해"].values()))
    print("== 2026 달마다 (연초 = 1)")
    for name, r in rows.items():
        print(f"   {name:36s} " + " ".join(f"{v:.2f}" for v in r["기본"]["나"]["2026 달마다"].values()))


if __name__ == "__main__":
    main()
