"""LOOP.md 21회차: 하락장에서 시각에 따라 숏의 값이 다른가 — 시각별 진입 값의 유리함 · 4시간 토막별 수익.
사용법: python3 scripts/lab/loop21.py   → data/lab/loop21.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K

HOURS = (0, 4, 8, 12, 16, 20)
SPANS = {"찾는 기간": ("2020-01-01", "2023-12-31"), "확인 기간": ("2024-01-01", K.END)}


def tstat(x):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    return (float(x.mean()), float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))) if len(x) > 2 and x.std() > 0 else 0.0, int(len(x)))


def main():
    P = K.load()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    for s, pack in P.items():
        d = pack[0]
        h = pd.read_csv(C.ML / f"perp1h_{s}.csv", parse_dates=["time"], index_col="time")[["open", "close"]].astype(float)
        h = h[~h.index.duplicated()].sort_index()
        o = h.open.groupby([h.index.normalize(), h.index.hour]).first().unstack()  # 날짜 × 시각의 시가
        o = o.dropna()
        adv = np.log(o).sub(np.log(o).mean(axis=1), axis=0)  # 그 시각 시가 − 그날 24개 시가 평균(로그)
        nxt = np.log(o.shift(-1)[0])  # 다음 날 0시 시가
        blocks = pd.DataFrame({f"{a:02d}~{a + 4:02d}": (np.log(o[a + 4]) if a < 20 else nxt) - np.log(o[a]) for a in HOURS})
        bear = (d.g < 0).shift().reindex(o.index).fillna(False).astype(bool)  # 전날 마감 기준 하락장
        up3 = (d.close.pct_change() > 0.03).shift().reindex(o.index).fillna(False).astype(bool)  # 전날 3% 넘게 오름
        sets = {"하락장인 날": bear, "되튄 다음 날(하락장)": bear & up3, "월요일(하락장)": bear & (o.index.weekday == 0), "모든 날": pd.Series(True, index=o.index)}
        for sn, mask in sets.items():
            for pn, (a, b) in SPANS.items():
                k = mask & (o.index >= a) & (o.index <= b)
                row = {"날 수": int(k.sum()), "유리함": {str(x): tstat(adv.loc[k, x]) for x in HOURS}, "토막": {c: tstat(blocks.loc[k, c]) for c in blocks}}
                out["rows"][f"{s} · {sn} · {pn}"] = row
                print(f"[{s}] {sn} · {pn} ({row['날 수']}일)")
                print("    진입 유리함(%, t): " + " | ".join(f"{x:2d}시 {row['유리함'][str(x)][0] * 100:+.3f} ({row['유리함'][str(x)][1]:+.1f})" for x in HOURS))
                print("    4시간 토막 수익(%, t): " + " | ".join(f"{c} {v[0] * 100:+.3f} ({v[1]:+.1f})" for c, v in row["토막"].items()), flush=True)
    ok = {pn: all(out["rows"][f"{s} · 하락장인 날 · {pn}"]["유리함"]["0"][0] > 0 and out["rows"][f"{s} · 하락장인 날 · {pn}"]["유리함"]["0"][1] > 2 for s in P) for pn in SPANS}
    out["읽기"] = "버릇이 있다" if all(ok.values()) else ("그 기간의 일" if any(ok.values()) else "버릇이라 할 수 없다")
    out["기간별"] = ok
    print("읽기:", out["읽기"], ok)
    (C.OUT / "loop21.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
