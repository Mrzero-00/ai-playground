"""LOOP.md 17회차: 예산과 최소 주문 단위 — 실전의 수량 단위 · 최소 명목이 백테스트와 얼마나 벌어지게 하나.
바이낸스 규칙(2026-12-02 조회): 선물 BTC 0.001 · 50 USDT, 선물 ETH 0.001 · 20 USDT, 현물 최소 5 USDT. 숏 여유 BUF 1%(live_binance.py).
사용법: python3 scripts/lab/loop17.py   → data/lab/loop17.json
"""
import json
from datetime import datetime

import common as C
import loopkit as K

RULE = {"BTC": (0.001, 0.001, 50.0, 5.0, 0.01), "ETH": (0.001, 0.001, 20.0, 5.0, 0.01)}  # 선물 단위 · 최소 수량 · 최소 명목 · 현물 최소 · BUF
BUDGETS = (150, 300, 500, 1000, 1500, 5000, None)
T0 = "2024-01-01"
NOWPX = {"BTC": 60000.0, "ETH": 1700.0}


def main():
    P = K.load()
    M = {s: K.intraday_pack(P[s][0], K.spot1m(s)) for s in P}
    fc, sc = K.COSTS["기본"]
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}, "지금 가격에서": {}}
    for bn, kw in (("V0", {}), ("추적 7%", dict(trail=0.07))):
        free = sum(float(K.sim(p, fc, sc, start=T0, **kw)[0].iloc[-1]) for p in M.values()) / 2
        for B in BUDGETS:
            res = {}
            for s, p in M.items():
                lot = (B / 2,) + RULE[s] if B else None
                eq, cnt, _ = K.sim(p, fc, sc, start=T0, lot=lot, **kw)
                res[s] = (float(eq.iloc[-1]), K.stats(eq), cnt)
            port = sum(v[0] for v in res.values()) / 2
            row = dict(평가액=port, 제한없음대비=port / free, 코인={s: v[0] for s, v in res.items()},
                       잡은날비율={s: (v[2]["숏인날"] / v[2]["숏목표날"] if v[2]["숏목표날"] else None) for s, v in res.items()},
                       평균크기={s: (v[2]["크기비합"] / v[2]["숏목표날"] if v[2]["숏목표날"] else None) for s, v in res.items()})
            out["rows"][f"{bn} · {B or '제한 없음'}"] = row
            print(f"[{bn}] 예산 {str(B or '제한 없음'):>6} | {port:.2f}배 (제한 없음의 {port / free * 100:5.1f}%) | BTC {res['BTC'][0]:.2f}배 · ETH {res['ETH'][0]:.2f}배"
                  f" | 숏 잡은 날 ÷ 잡아야 하는 날: BTC {row['잡은날비율']['BTC'] * 100:.0f}% ETH {row['잡은날비율']['ETH'] * 100:.0f}% | 평균 크기(목표 대비): BTC {row['평균크기']['BTC'] * 100:.0f}% ETH {row['평균크기']['ETH'] * 100:.0f}%", flush=True)
    print("== 지금 가격(BTC 60,000 · ETH 1,700)에서 몫 크기마다 잡히는 숏(목표 대비 %) — 쉬는 돈 비중 1.0 · 0.75 · 0.5 · 0.25 일 때")
    for B in BUDGETS[:-1]:
        row = {}
        for s, (step, mn, notional, _, buf) in RULE.items():
            row[s] = []
            for idle in (1.0, 0.75, 0.5, 0.25):
                tgt = idle * B / 2
                q = int(tgt / (NOWPX[s] * (1 + buf)) / step + 1e-9) * step
                if q < mn or q * NOWPX[s] < notional:
                    q = 0.0
                row[s].append(q * NOWPX[s] / tgt)
        out["지금 가격에서"][str(B)] = row
        print(f"   예산 {B:>5} (몫 {B / 2:.0f}) | BTC " + " · ".join(f"{x * 100:3.0f}%" for x in row["BTC"]) + " | ETH " + " · ".join(f"{x * 100:3.0f}%" for x in row["ETH"]))
    (C.OUT / "loop17.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
