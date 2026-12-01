"""롱 최대 2배 · 숏 1배 양방향 — 여러 형태 (RESEARCH.md 같은 이름, 2026-12-01 등록).
신호는 실전 봇의 둘: e(현물 종가 SMA 20·50·100·200 앙상블 비중) · g(무기한 종가 판별기 (나), −2 ~ +2).
형태 P0(기준 = 실전 B1) · P1 ~ P3 · Q1 ~ Q3 · R1 · R2 × 롱을 두는 곳 (선) 전부 선물 · (현) 현물 우선.
바이낸스 USDT 무기한 일봉 · 실제 펀딩, 날마다 맞추는 비용, 격리 청산 (가) 선물 가격 · (나) 현물 가격. 코인마다 따로, USDT.
사용법: python3 scripts/lab/ls2x.py   → data/lab/ls2x.json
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
MM = LV.MM
COSTS = {"기본": (0.001, 0.0015), "견고성": (0.0025, 0.003)}  # (선물, 현물) 편도
FORMS = {"P0": "기준 = 실전 B1 (롱 e + 하락장 숏 1 − e)", "P1": "상승장이면 롱 2배", "P2": "강한 상승장에서만 롱 2배", "P3": "넷 다 위 + 상승장일 때만 2배",
         "Q1": "판별기 방향만 (+2 · 0 · −1)", "Q2": "판별기 정도 반영 (+2 · +1 · 0 · −0.5 · −1)", "Q3": "Q1 + 횡보장 박스권",
         "R1": "앙상블 대칭 (3e − 1)", "R2": "앙상블 2배 + 전부 아래면 숏"}
VENUES = {"선": "전부 선물", "현": "현물 우선"}
BASE = "P0|현"


def load():
    D = LV.load()
    for d in D.values():
        d["g"] = hyst(ztrail(d.close, 30))
        d["box"] = R.box(d, d.g.to_numpy())
    return D


def legs(d, form):
    """(롱 크기 0 ~ 2, 숏 크기 0 ~ 1) — 평가액 대비, t 종가 신호."""
    e, g = d.ens.fillna(0.0), d.g
    bull, bear = g > 0, g < 0
    if form[0] == "P":
        if form == "P3":
            L = e.where(~((e == 1) & bull), 2.0)
        else:
            L = e * {"P0": 1.0, "P1": np.where(bull, 2.0, 1.0), "P2": np.where(g == 2, 2.0, 1.0)}[form]
        return L, (1 - e) * bear
    if form == "Q1":
        x = 2.0 * bull - 1.0 * bear
    elif form == "Q2":
        x = g.map({2: 2.0, 1: 1.0, 0: 0.0, -1: -0.5, -2: -1.0})
    elif form == "Q3":
        x = d.box.where(~((d.box == 1) & bull), 2.0)
    elif form == "R1":
        x = 3 * e - 1
    else:
        x = (2 * e).where(e > 0, -1.0)
    return x.clip(lower=0), (-x).clip(lower=0)


def hybrid(d, L, S, fc, sc, basis):
    """현물 우선: 롱 1 까지 현물, 넘으면 현물 (2 − 롱) + 선물 2배 격리 롱(명목 2 × (롱 − 1)). 숏은 선물 1배 격리."""
    cut = d.index < pd.Timestamp(START) - pd.Timedelta(days=1)
    L, S = L.mask(cut, 0.0), S.mask(cut, 0.0)
    assert not ((L > 1) & (S > 0)).any() and (L + S <= 2 + 1e-9).all()
    s, n, m = L.where(L <= 1, 2 - L), (2 * (L - 1)).clip(lower=0), S
    sp, lp, mp = s.shift().fillna(0.0), n.shift().fillna(0.0), m.shift().fillna(0.0)
    rs, rf = d.s_close.pct_change().fillna(0.0), d.close.pct_change().fillna(0.0)
    long_leg, short_leg = lp * (rf - d.fund), -mp * (rf - d.fund)
    hi, lo, pc = (d.high, d.low, d.close.shift()) if basis == "가" else (d.s_high, d.s_low, d.s_close.shift())
    liq_l = (lp > 0) & (2 * (1 - lo / pc) >= 1 - MM * 2)
    liq_s = (mp > 0) & ((hi / pc - 1) >= 1 - MM)
    long_leg[liq_l], short_leg[liq_s] = -lp[liq_l] / 2, -mp[liq_s]  # 격리: 그 다리의 증거금만 잃는다
    trade = sc * s.diff().abs().shift().fillna(0.0) + fc * (n.diff().abs() + m.diff().abs()).shift().fillna(0.0)
    rebal = (sc * sp + fc * (lp + mp)) * (1 - (sp + lp - mp)).abs() * rf.abs()
    r = (sp * rs + long_leg + short_leg - trade - rebal)[d.index >= START]
    liq = (liq_l | liq_s)[d.index >= START]
    return (1 + r).cumprod(), [str(t.date()) for t in liq[liq].index], float(((lp - mp) * d.fund)[d.index >= START].sum())


def stats(eq):
    r = eq.pct_change().iloc[1:].fillna(0.0)
    yrs = (eq.index[-1] - eq.index[0]).days / 365
    return {"배": float(eq.iloc[-1] / eq.iloc[0]), "연복리": float((eq.iloc[-1] / eq.iloc[0]) ** (1 / yrs) - 1) if eq.iloc[-1] > 0 else -1.0,
            "샤프": float(r.mean() / r.std() * np.sqrt(365)) if r.std() > 0 else 0.0, "MDD": float((eq / eq.cummax() - 1).min())}


def run(D, form, venue, cn, basis):
    fc, sc = COSTS[cn]
    eqs, liqs, fund = [], {}, []
    for s, d in D.items():
        L, S = legs(d, form)
        eq, lq, fd = LV.sleeve(d, L - S, START, fc, basis) if venue == "선" else hybrid(d, L, S, fc, sc, basis)
        eqs.append(eq)
        fund.append(fd)
        if lq:
            liqs[s] = lq
    port = sum(eqs) / len(eqs)
    port = pd.concat([pd.Series([1.0], index=[port.index[0] - pd.Timedelta(days=1)]), port])
    return port, liqs, float(np.mean(fund))


def summarize(port):
    yrs = (port.index[-1] - port.index[0]).days / 365
    ends = {y: float(port[port.index.year == y].iloc[-1]) for y in range(2020, 2027)}
    return dict(stats(port), 기간={pn: stats(port[(port.index >= pd.Timestamp(a) - pd.Timedelta(days=1)) & (port.index <= b)]) for pn, (a, b) in PERIODS.items()},
                해={str(y): (ends[y] / (ends[y - 1] if y > 2020 else 1.0) - 1) if (y == 2020 or ends[y - 1] > 0) else None for y in ends}), yrs


def main():
    D = load()
    for d in D.values():  # 구현 확인: Q1 의 노출 = levlong 의 C 2배
        L, S = legs(d, "Q1")
        assert ((L - S) == LV.exposure(d, "C", 2)).all()
    rows = {}
    for form in FORMS:
        for venue in VENUES:
            row = rows.setdefault(f"{form}|{venue}", dict(form=form, venue=venue, name=FORMS[form]))
            for cn in COSTS:
                for basis in ("가", "나"):
                    port, liqs, fund = run(D, form, venue, cn, basis)
                    sm, yrs = summarize(port)
                    sm.update(청산=liqs, 청산수=sum(len(v) for v in liqs.values()), 펀딩=fund / yrs)
                    row.setdefault(cn, {})[basis] = sm
            ch, lev = 0, []
            for d in D.values():
                L, S = legs(d, form)
                k = d.index >= pd.Timestamp(START) - pd.Timedelta(days=1)
                ch += int(((L.diff().abs() + S.diff().abs()) > 0)[k].sum())
                lev.append(float((L[k] > 1).mean()))
            row.update(변경=ch, 롱1배넘는날=float(np.mean(lev)))
    # 비교: 바이낸스 현물 봇(e 만) · 현물 그냥 보유
    ref = {}
    for cn, (fc, sc) in COSTS.items():
        eqs = [hybrid(d, d.ens.fillna(0.0), d.ens * 0.0, fc, sc, "가")[0] for d in D.values()]
        port = sum(eqs) / len(eqs)
        ref.setdefault("바이낸스 현물 봇 (e 만)", {})[cn] = summarize(pd.concat([pd.Series([1.0], index=[port.index[0] - pd.Timedelta(days=1)]), port]))[0]
    hold = sum(d.s_close[d.index >= pd.Timestamp(START) - pd.Timedelta(days=1)] / d.s_close.asof(pd.Timestamp(START) - pd.Timedelta(days=1)) for d in D.values()) / len(D)
    ref["현물 그냥 보유"] = {"기본": summarize(hold)[0]}
    b = rows[BASE]
    for key, r in rows.items():
        if key == BASE:
            continue
        crit = {"1 샤프 · MDD (두 기간)": all(r["기본"]["가"]["기간"][p]["샤프"] > b["기본"]["가"]["기간"][p]["샤프"] and r["기본"]["가"]["기간"][p]["MDD"] >= b["기본"]["가"]["기간"][p]["MDD"] - 0.05 for p in PERIODS),
                "2 견고성 비용": all(r["견고성"]["가"]["기간"][p]["샤프"] > b["견고성"]["가"]["기간"][p]["샤프"] for p in PERIODS),
                "3 청산이 P0 보다 많지 않음": all(r["기본"][k]["청산수"] <= b["기본"][k]["청산수"] for k in ("가", "나"))}
        r["판정"], r["통과"] = crit, all(crit.values())
    (C.OUT / "ls2x.json").write_text(json.dumps({"made": datetime.now().isoformat(timespec="seconds"), "기간": [START, END], "forms": FORMS, "venues": VENUES, "rows": rows, "ref": ref},
                                                ensure_ascii=False, indent=1))

    def line(a):
        return f"{a['배']:7.1f}배 연 {a['연복리'] * 100:+6.1f}% 샤프 {a['샤프']:.2f} MDD {a['MDD'] * 100:5.1f}%"

    print(f"== {START} → {END} · USDT · 비용 기본(선물 0.10% · 현물 0.15%) · 청산 기준 (가) 선물 가격 | (나) 현물 가격")
    for k, v in ref.items():
        a = v["기본"]
        print(f"   {k:28s} {line(a)} | 2020~2021 샤프 {a['기간']['2020~2021']['샤프']:.2f} MDD {a['기간']['2020~2021']['MDD'] * 100:.0f}% · 2022~2026 샤프 {a['기간']['2022~2026']['샤프']:.2f} MDD {a['기간']['2022~2026']['MDD'] * 100:.0f}%")
    for key, r in rows.items():
        a, n, h = r["기본"]["가"], r["기본"]["나"], r["견고성"]["가"]
        p1, p2 = a["기간"]["2020~2021"], a["기간"]["2022~2026"]
        print(f"   {key:5s} {r['name']:36s} (가) {line(a)} 청산 {a['청산'] or '-'} | (나) {n['배']:6.1f}배 MDD {n['MDD'] * 100:.0f}% 청산 {n['청산'] or '-'}"
              f" | 견고성 {h['배']:6.1f}배 | 앞 {p1['샤프']:.2f}/{p1['MDD'] * 100:.0f}% 뒤 {p2['샤프']:.2f}/{p2['MDD'] * 100:.0f}% | 펀딩 {a['펀딩'] * 100:+.1f}% 변경 {r['변경']} 2배날 {r['롱1배넘는날'] * 100:.0f}%"
              f" | {'기준' if key == BASE else ('통과' if r['통과'] else '기각 ' + ''.join('O' if v else 'X' for v in r['판정'].values()))}")
    print("== 해마다 수익 (기본 비용, 청산 기준 (나) 현물 가격)")
    for k, v in ref.items():
        print(f"   {k:28s} " + " ".join(f"{x * 100:+7.0f}%" for x in v["기본"]["해"].values()))
    for key, r in rows.items():
        print(f"   {key:28s} " + " ".join("  청산 뒤" if x is None else f"{x * 100:+7.0f}%" for x in r["기본"]["나"]["해"].values()))


if __name__ == "__main__":
    main()
