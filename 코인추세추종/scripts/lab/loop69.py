"""LOOP.md 69회차: 코인 사이 요인 여섯 — 무기한 650개를 주마다 줄 세워 아래 5분위 롱 · 위 5분위 숏(시장 중립), 두 방향 모두.
사용법: python3 scripts/lab/loop69.py   → data/lab/loop69.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loop68 as L68
from loop39 import boot, st
from loop40 import panel, tranche

START, SPLIT = "2020-07-01", "2024-01-01"


def spans(r):
    r = r[r.index >= START]
    return {"전체": r, "찾는 기간": r[r.index < SPLIT], "확인 기간": r[r.index >= SPLIT]}


def main():
    px0, vol, _ = L68.load()
    coins = [c for c in px0.columns if c != "BTC"]
    px, fd = panel(coins)
    r = px.pct_change(fill_method=None)
    seen = px.notna().rolling(30).sum() >= 30
    sig = {"MAX30": r.rolling(30, min_periods=30).max(), "VOL30": r.rolling(30, min_periods=30).std(), "DV30": np.log(vol[coins].reindex(px.index).rolling(30, min_periods=30).mean().replace(0, np.nan)),
           "MOM30": px.pct_change(30, fill_method=None), "REV7": px.pct_change(7, fill_method=None), "FUND14": fd.rolling(14, min_periods=14).mean()}
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": {}}
    print(f"알트 {len(coins)}개")
    for name, s in sig.items():
        s = s.where(seen).to_numpy()
        res = {}
        for lab, sg in (("낮은 쪽 롱 · 높은 쪽 숏", s), ("높은 쪽 롱 · 낮은 쪽 숏", -s)):
            rr = tranche(px, fd, sg, kfrac=0.2)
            rh = tranche(px, fd, sg, kfrac=0.2, fc=0.0025)
            lo, hi, pz = boot(rr[rr.index >= START])
            res[lab] = dict(기본={sp: st(x) for sp, x in spans(rr).items()}, 견고성={sp: st(x) for sp, x in spans(rh).items()}, 부트=dict(lo=lo, hi=hi, 영아래=pz),
                            해={y: float((1 + rr[rr.index.year == y]).prod() - 1) for y in range(2020, 2027)})
        pick = max(res, key=lambda k: res[k]["기본"]["찾는 기간"]["샤프"])
        a = res[pick]
        conds = dict(확인샤프=a["기본"]["확인 기간"]["샤프"] > 0.5, 견고성=a["견고성"]["확인 기간"]["연"] > 0, 구간=a["부트"]["lo"] > 0)
        verdict = "모의 검증 후보" if all(conds.values()) else "기각"
        out["rows"][name] = dict(방향=pick, 판정=verdict, 조건=conds, **{k: v for k, v in res.items()})
        for lab, v in res.items():
            b, h = v["기본"], v["견고성"]
            print(f"{name:7s} {lab:14s}{' ◀' if lab == pick else '  '} | 전체 연 {b['전체']['연'] * 100:+6.1f}% 샤프 {b['전체']['샤프']:+.2f} [{v['부트']['lo']:+.2f}, {v['부트']['hi']:+.2f}] 낙폭 {b['전체'].get('낙폭', 0) * 100:.0f}%"
                  f" | 찾는 {b['찾는 기간']['연'] * 100:+6.1f}% {b['찾는 기간']['샤프']:+.2f} | 확인 {b['확인 기간']['연'] * 100:+6.1f}% {b['확인 기간']['샤프']:+.2f} | 견고성 확인 {h['확인 기간']['연'] * 100:+6.1f}% {h['확인 기간']['샤프']:+.2f} | 해 " + " ".join(f"{x * 100:+.0f}" for x in v["해"].values()), flush=True)
        print(f"   → {name}: 방향 '{pick}' · {conds} → {verdict}")
    (C.OUT / "loop69.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
