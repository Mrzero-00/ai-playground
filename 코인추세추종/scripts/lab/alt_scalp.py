"""다른 코인 10개로 확인 — 단타 (RESEARCH.md 같은 이름, 2026-12-01 등록).
scalp_all(S1 ~ S8) · scalp_more(N1 ~ N8, N10 ~ N13) · regime_scalp(장 방향 돌파)의 규칙을 값 그대로 코인 10개에 돌리고, 미리 정한 후보(H1 ~ H6)를 판정한다.
사용법: python3 scripts/lab/alt_scalp.py [코인 …]   → data/lab/alt_scalp.json   (코인을 주면 그 코인만 돌려 몇 칸을 찍는다 — 구현 확인용)
"""
import json
import sys
from datetime import datetime
from multiprocessing import Pool

import numpy as np
import pandas as pd

import common as C
import regime_scalp as RS
import scalp_all as SA
import scalp_more as SM
from bb_tp import TFS as RTFS, yearly
from indicators import sma
from shortterm import daily_equity, stats

COINS = ["BNB", "XRP", "ADA", "LTC", "TRX", "ETC", "LINK", "DOGE", "XLM", "SOL"]
END = pd.Timestamp("2026-11-24")  # BTC · ETH 1분봉과 같은 끝(2026-11-23 까지)
S_NAMES = ("S1 짧은 모멘텀", "S2 짧은 되돌림", "S3 이동평균 5/20", "S4 RSI 되돌림", "S5 볼린저 되돌림", "S6 볼린저 돌파", "S7 돈치안 돌파")
RCOST = {"0": 0.0, "0.10%": 0.001, "0.25%": 0.0025}
H = {"H1 뉴욕 개장 범위 돌파 롱숏 5분": ("하루 · N10 시가 범위 돌파 뉴욕 5분 · 롱숏", "0.05%"), "H1 뉴욕 개장 범위 돌파 롱숏 15분": ("하루 · N10 시가 범위 돌파 뉴욕 15분 · 롱숏", "0.05%"),
     "H1 뉴욕 개장 범위 돌파 롱숏 30분": ("하루 · N10 시가 범위 돌파 뉴욕 30분 · 롱숏", "0.05%"), "H1 뉴욕 개장 범위 돌파 롱숏 60분": ("하루 · N10 시가 범위 돌파 뉴욕 60분 · 롱숏", "0.05%"),
     "H2 4시간 볼린저 돌파 롱숏": ("4시간 · S6 볼린저 돌파 · 롱숏", "0.05%"), "H3 4시간 이동평균 5/20 롱숏": ("4시간 · S3 이동평균 5/20 · 롱숏", "0.05%"),
     "H4 장 방향 돌파 4시간 손절 2%": ("4시간 · R 장 방향 돌파 손절 2% 롱 1배", "0.10%"), "H4 장 방향 돌파 4시간 손절 5%": ("4시간 · R 장 방향 돌파 손절 5% 롱 1배", "0.10%"),
     "H4 장 방향 돌파 1일 손절 2%": ("1일 · R 장 방향 돌파 손절 2% 롱 1배", "0.10%"), "H4 장 방향 돌파 1일 손절 5%": ("1일 · R 장 방향 돌파 손절 5% 롱 1배", "0.10%"),
     "H5 하락장 하단 이탈 숏만 1시간 손절 5%": ("1시간 · R 장 방향 돌파 손절 5% 숏만", "0.10%"), "H5 하락장 하단 이탈 숏만 4시간 손절 2%": ("4시간 · R 장 방향 돌파 손절 2% 숏만", "0.10%"),
     "H5 하락장 하단 이탈 숏만 4시간 손절 5%": ("4시간 · R 장 방향 돌파 손절 5% 숏만", "0.10%"), "H6 4시간 슈퍼트렌드 롱만": ("4시간 · N3 슈퍼트렌드 · 롱만", "0.05%")}


def work(s):
    m = SM.load(s)
    m = m[m.index < END]
    rows = {}

    def put(key, r):
        r["통과"] = SM.judge(r)
        rows[key] = r

    lv = SM.day_levels(m)
    for tn, rule in SM.TFS.items():
        b = SM.bars(m, rule)
        b.index.freq = None
        r = SM.rets(b.close)
        for ls in (False, True):
            mode = "롱숏" if ls else "롱만"
            for name in S_NAMES:
                put(f"{tn} · {name} · {mode}", SM.evaluate(b.index, r, SA.positions(b, name, ls)))
            for name in SM.BAR:
                put(f"{tn} · {name} · {mode}", SM.evaluate(b.index, r, SM.positions(b, name, ls, lv)))
    r1 = SM.rets(m.close)
    for ls in (False, True):
        put(f"하루 · S8 변동성 돌파 · {'롱숏' if ls else '롱만'}", SM.evaluate(m.index, r1, SA.larry(m, ls)))
    for sn, sess, mins, ok, L in SM.sessions(m):
        for W in (5, 15, 30, 60):
            for ls in (False, True):
                put(f"하루 · N10 시가 범위 돌파 {sn} {W}분 · {'롱숏' if ls else '롱만'}", SM.evaluate(m.index, r1, SM.orb(m, sess, mins, ok, W, ls)))
        for ls in (False, True):
            put(f"하루 · N11 장중 모멘텀 {sn} · {'롱숏' if ls else '롱만'}", SM.evaluate(m.index, r1, SM.idm(m, sess, mins, ok, L, ls)))
    hr = m.index.hour.to_numpy()
    for nm, hs in (("21 ~ 23시", (21, 22)), ("22 ~ 24시", (22, 23))):
        hold = np.isin(hr, hs)
        put(f"하루 · N12 시간대 {nm} UTC · 롱만", SM.evaluate(m.index, r1, np.r_[hold[1:], False].astype(float)))
    for g in (0.005, 0.01, 0.02):
        for stop in (False, True):
            put(f"봇 · N13 그리드 {g * 100:g}% {'손절' if stop else '손절 없음'} · 롱만", SM.grid(m, g, stop))
    # (다) 장 방향 돌파 단타 — regime_scalp 와 같은 셈, 코인 하나의 몫
    start, end = m.index[0].normalize(), m.index[-1].normalize() - pd.Timedelta(days=1)
    yrs = (end - start).days / 365
    gd = RS.day_dir(s)
    for tf, rule in RTFS.items():
        b = SM.bars(m, rule)
        b = b[b.index < end + pd.Timedelta(days=1)]
        c = b.close
        mid, sd = sma(c, 20), c.rolling(20).std()
        g = gd.reindex(b.index.normalize()).fillna(0).to_numpy()
        el, es, no = (c > mid + 2 * sd).to_numpy() & (g > 0), (c < mid - 2 * sd).to_numpy() & (g < 0), np.zeros(len(b), bool)
        for sname, stop in RS.STOPS.items():
            for label, (a, z, k) in {"롱 1배": (el, es, 1), "롱 2배": (el, es, 2), "롱만": (el, no, 1), "숏만": (no, es, 1)}.items():
                r, f, tr, amb = RS.sim(b, m, a, z, stop, k, True)
                row = {"거래(연)": len(tr) / yrs, "익절비율": float(np.mean([t[3] for t in tr])) if tr else None, "거래당 비용 전": float(np.mean([t[2] for t in tr])) if tr else None}
                for cn, cv in RCOST.items():
                    e = daily_equity(b.index, r, f, cv)
                    e = e[(e.index >= start) & (e.index <= end)]
                    e = e / e.iloc[0]
                    st = stats(e)
                    row[cn] = {"연 수익": st["연복리"], "해마다": {str(y): v for y, v in yearly(e).items()}, "MDD": st["MDD"], "샤프": st["샤프"]}
                rows[f"{tf} · R 장 방향 돌파 {sname} {label}"] = row
    return s, rows, SA.bench(m)


def main():
    if len(sys.argv) > 1:  # 구현 확인: 주어진 코인의 후보 칸만 찍는다
        for s in sys.argv[1:]:
            _, rows, bm = work(s)
            print(s, {k: round(v, 3) for k, v in bm.items() if not isinstance(v, dict)})
            for hn, (key, cn) in H.items():
                print(f"   {hn:32s} {cn} 연 {rows[key][cn]['연 수익'] * 100:+6.1f}% · 해마다 " + " ".join(f"{v * 100:+.0f}" for v in rows[key][cn]["해마다"].values()))
        return
    with Pool(5) as pool:
        res = pool.map(work, COINS)
    per = {s: rows for s, rows, _ in res}
    agg = {}
    for key in per[COINS[0]]:
        a = {}
        for cn in ("0", "0.05%", "0.10%", "0.25%"):
            if cn not in per[COINS[0]][key]:
                continue
            v = {s: per[s][key][cn]["연 수익"] for s in COINS}
            ym = {y: float(np.mean([per[s][key][cn]["해마다"][y] for s in COINS])) for y in per[COINS[0]][key][cn]["해마다"]}
            a[cn] = {"+": int(sum(x > 0 for x in v.values())), "중앙값": float(np.median(list(v.values()))), "코인": v, "해마다 평균": ym}
        if "통과" in per[COINS[0]][key]:
            a["통과"] = int(sum(per[s][key]["통과"] for s in COINS))
        agg[key] = a
    verdict = {}
    for hn, (key, cn) in H.items():
        a = agg[key][cn]
        crit = {"1 코인 7개 이상 +": a["+"] >= 7, "2 중앙값 > 0": a["중앙값"] > 0, "3 해마다 평균 넷 이상 +": sum(v > 0 for v in a["해마다 평균"].values()) >= 4}
        verdict[hn] = dict(칸=key, 비용=cn, 판정=crit, 확인=all(crit.values()))
    (C.OUT / "alt_scalp.json").write_text(json.dumps({"made": datetime.now().isoformat(timespec="seconds"), "coins": COINS, "bench": {s: b for s, _, b in res}, "agg": agg, "verdict": verdict, "per": per},
                                                     ensure_ascii=False, indent=1))
    print("== 비교(코인마다 일봉 봇 연 / 보유 연): " + " · ".join(f"{s} {b['일봉 봇 연 수익'] * 100:+.0f}/{b['보유 연 수익'] * 100:+.0f}" for s, _, b in res))
    print("== 미리 정한 후보 — 코인 10개: + 인 수 · 중앙값 · 해마다 평균 · 코인마다 연 수익(" + " ".join(COINS) + ")")
    for hn, v in verdict.items():
        a = agg[v["칸"]][v["비용"]]
        other = "0.10%" if v["비용"] == "0.05%" else "0.25%"
        o = agg[v["칸"]][other]
        print(f"   {hn:32s} {v['비용']} + {a['+']:2d}/10 · 중앙 {a['중앙값'] * 100:+6.1f}% · 해마다 " + " ".join(f"{x * 100:+.0f}" for x in a["해마다 평균"].values())
              + " | " + " ".join(f"{a['코인'][s] * 100:+.0f}" for s in COINS) + f" | {other} + {o['+']}/10 중앙 {o['중앙값'] * 100:+.1f}% | 비용 전 + {agg[v['칸']]['0']['+']}/10 중앙 {agg[v['칸']]['0']['중앙값'] * 100:+.1f}%"
              + f" | {'확인' if v['확인'] else '확인 안 됨 ' + ''.join('O' if x else 'X' for x in v['판정'].values())}")
    sc = {k: a for k, a in agg.items() if "0.05%" in a}
    print(f"== 단타 칸 {len(sc)}개(코인 10개): 비용 전 중앙값 + {sum(a['0']['중앙값'] > 0 for a in sc.values())} · 0.05% 중앙값 + {sum(a['0.05%']['중앙값'] > 0 for a in sc.values())} · 0.10% 중앙값 + {sum(a['0.10%']['중앙값'] > 0 for a in sc.values())}"
          f" · 0.05% 에서 7개 이상 + {sum(a['0.05%']['+'] >= 7 for a in sc.values())} · 0.10% 에서 7개 이상 + {sum(a['0.10%']['+'] >= 7 for a in sc.values())}")
    print("== 0.10% 에서 + 인 코인이 많은 칸 20개(새 가설일 뿐): + 수 · 중앙값 0.05% / 0.10% · 통과 코인 수 · 해마다 평균(0.10%)")
    for k, a in sorted(sc.items(), key=lambda kv: (-kv[1]["0.10%"]["+"], -kv[1]["0.10%"]["중앙값"]))[:20]:
        print(f"   {k:40s} {a['0.10%']['+']:2d}/10 · {a['0.05%']['중앙값'] * 100:+6.1f}% / {a['0.10%']['중앙값'] * 100:+6.1f}% · 통과 {a['통과']} · " + " ".join(f"{x * 100:+.0f}" for x in a["0.10%"]["해마다 평균"].values()))
    rc = {k: a for k, a in agg.items() if " · R " in k}
    print("== 장 방향 돌파(0.10%): + 수 · 중앙값 · 해마다 평균 | 0.25% + 수")
    for k, a in rc.items():
        print(f"   {k:34s} {a['0.10%']['+']:2d}/10 · {a['0.10%']['중앙값'] * 100:+6.1f}% · " + " ".join(f"{x * 100:+.0f}" for x in a["0.10%"]["해마다 평균"].values()) + f" | {a['0.25%']['+']}/10")


if __name__ == "__main__":
    main()
