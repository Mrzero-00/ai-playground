"""LOOP.md 1회차: 숏 추적 손절 · 본전 지키기. 사용법: python3 scripts/lab/loop01.py → data/lab/loop01.json"""
import json
from datetime import datetime

import common as C
import loopkit as K

CELLS = {"V0 지금 봇": {}, "손절 5%": dict(sl=0.05)}
CELLS.update({f"추적 {x * 100:g}%": dict(trail=x) for x in (0.03, 0.05, 0.08, 0.10)})
CELLS.update({f"손절 5% + 본전 지키기 {y * 100:g}%": dict(sl=0.05, be=y) for y in (0.03, 0.05, 0.10)})


def main():
    P, rows = K.load(), {}
    for name, kw in CELLS.items():
        ev, cnt, _, coins = K.run(P, **kw)
        rows[name] = dict(kw=kw, 기본=ev, 견고성=K.run(P, cost="견고성", **kw)[0], 가=K.run(P, basis="가", **kw)[0]["전체"]["배"], 가청산=K.run(P, basis="가", **kw)[2], 횟수=cnt, 코인=coins)
    cand = [n for n in rows if n not in ("V0 지금 봇", "손절 5%")]
    pick = max(cand, key=lambda n: rows[n]["기본"]["찾는 기간"]["샤프"])
    ok = {}
    for ref in ("V0 지금 봇", "손절 5%"):
        a, b, ha, hb = rows[pick]["기본"]["확인 기간"], rows[ref]["기본"]["확인 기간"], rows[pick]["견고성"]["확인 기간"], rows[ref]["견고성"]["확인 기간"]
        ok[ref] = bool(a["샤프"] > b["샤프"] and a["배"] >= b["배"] and a["MDD"] >= b["MDD"] - 0.05 and ha["샤프"] > hb["샤프"])
    out = {"made": datetime.now().isoformat(timespec="seconds"), "rows": rows, "고른 칸": pick, "판정": ok, "통과": all(ok.values())}
    (C.OUT / "loop01.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    for name, r in rows.items():
        a, f, v, h = r["기본"]["전체"], r["기본"]["찾는 기간"], r["기본"]["확인 기간"], r["견고성"]["확인 기간"]
        c = r["횟수"]
        print(f"{name:22s} 전체 {a['배']:5.1f}배 {a['샤프']:.2f} {a['MDD'] * 100:.0f}% | 찾는 {f['배']:5.2f}배 {f['샤프']:.2f} {f['MDD'] * 100:.0f}% | 확인 {v['배']:.2f}배 {v['샤프']:.2f} {v['MDD'] * 100:.0f}% | 견고성 확인 {h['배']:.2f}배 {h['샤프']:.2f}"
              f" | (가) {r['가']:.1f}배 {r['가청산'] or ''} | 손절 {c['손절']} 추적 {c['추적']} 본전 {c['본전']} 신호 {c['신호정리']} 숏인 날 {c['숏인날']} | BTC {r['코인']['BTC']:.1f} ETH {r['코인']['ETH']:.1f} | 해 " + " ".join(f"{x * 100:+.0f}" for x in r["기본"]["해"].values()))
    print("고른 칸(찾는 기간 샤프):", pick, "· 판정", ok, "· 통과" if out["통과"] else "· 기각")


if __name__ == "__main__":
    main()
