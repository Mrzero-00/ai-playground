"""LOOP.md 39회차: 펀딩 줄 세우기 굳기 1 — 2021 빼고 · 부트스트랩 · 롱/숏 쪽 · 값 줄 세우기(되돌림 · 모멘텀) · 수익을 걷어 낸 펀딩.
사용법: python3 scripts/lab/loop39.py   → data/lab/loop39.json
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

import common as C
import loopkit as K
from loop38 import panel

FC = 0.001


def sim_sig(px, fd, sig, k, fc=FC, offset=0, side="둘", market=False):
    """신호 sig(날짜 × 코인 배열, 낮은 k 롱 · 높은 k 숏)로 7일마다. side '롱' · '숏' 이면 그쪽만. market 이면 있는 코인 모두 같은 비중 롱 0.5. 하루 수익 Series."""
    r, f, P_, H_ = px.pct_change().to_numpy(), fd.to_numpy(), px.to_numpy(), px.attrs["high"]
    n_days, n = r.shape
    pos, E, entry = np.zeros(n), 1.0, np.zeros(n)
    start = int(np.searchsorted(px.index, pd.Timestamp(K.START))) - 1
    out, idx = [], []
    for t in range(start, n_days - 1):
        E0 = E  # 비용을 빼기 전 — 그날 수익에 다시 맞춘 비용이 들어가게(39 · 40회차 첫 실행은 비용이 빠져 있었다)
        if (t - offset) % 7 == 0:
            ok = np.where(np.isfinite(P_[t]) & (np.isfinite(sig[t]) if not market else True))[0]
            tgt = np.zeros(n)
            if market:
                tgt[ok] = 0.5 / len(ok) * E
            elif len(ok) > 2 * k:
                order = ok[np.argsort(sig[t][ok], kind="stable")]
                if side in ("둘", "롱"):
                    tgt[order[:k]] = 0.5 / k * E
                if side in ("둘", "숏"):
                    tgt[order[-k:]] = -0.5 / k * E
            E -= fc * np.abs(tgt - pos).sum()
            pos, entry = tgt, P_[t].copy()
        rr, ff = np.nan_to_num(r[t + 1]), np.nan_to_num(f[t + 1])
        liq = (pos < 0) & (H_[t + 1] >= entry * 1.995)
        if liq.any():
            rr = rr.copy()
            rr[liq] = entry[liq] * 1.995 / P_[t][liq] - 1
        E += float((pos * (rr - ff)).sum())
        pos = pos * (1 + rr)
        pos[liq] = 0.0
        out.append(E / E0 - 1)
        idx.append(px.index[t + 1])
    return pd.Series(out, index=idx)


def tranche(px, fd, sig, k, **kw):
    """요일 일곱을 같은 비중으로 담은 묶음의 하루 수익(각 몫의 평가액을 더한 것)."""
    eqs = [(1 + sim_sig(px, fd, sig, k, offset=o, **kw)).cumprod() for o in range(7)]
    return (sum(eqs) / 7).pct_change().fillna(sum(e.iloc[0] for e in eqs) / 7 - 1)


def st(r):
    r = r.dropna()
    if len(r) < 30 or r.std() == 0:
        return dict(연=0.0, 샤프=0.0)
    return dict(연=float((1 + r).prod() ** (365 / len(r)) - 1), 샤프=float(r.mean() / r.std() * np.sqrt(365)), 낙폭=float(((1 + r).cumprod() / (1 + r).cumprod().cummax() - 1).min()))


def boot(r, block=20, reps=2000, seed=11):
    x = r.dropna().to_numpy()
    n = len(x)
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(n / block))
    idx = (rng.integers(0, n, size=(reps, nb))[:, :, None] + np.arange(block)[None, None, :]).reshape(reps, -1)[:, :n] % n
    s = x[idx].mean(axis=1) / x[idx].std(axis=1) * np.sqrt(365)
    return float(np.quantile(s, 0.025)), float(np.quantile(s, 0.975)), float((s <= 0).mean())


def spans(r):
    return {"전체": r, "2021 빼고": r[r.index.year != 2021], "찾는 기간": r[r.index <= "2023-12-31"], "찾는 기간(2021 빼고)": r[(r.index <= "2023-12-31") & (r.index.year != 2021)], "확인 기간": r[r.index >= "2024-01-01"]}


def resid(fund14, ret14):
    """날마다 코인들의 펀딩을 지난 14일 수익에 회귀하고 남은 것."""
    out = np.full(fund14.shape, np.nan)
    for t in range(fund14.shape[0]):
        ok = np.isfinite(fund14[t]) & np.isfinite(ret14[t])
        if ok.sum() >= 6:
            b, a = np.polyfit(ret14[t][ok], fund14[t][ok], 1)
            out[t, ok] = fund14[t][ok] - (a + b * ret14[t][ok])
    return out


def main():
    px, fd = panel()
    out = {"made": datetime.now().isoformat(timespec="seconds")}
    f14 = fd.rolling(14, min_periods=14).mean().to_numpy()
    base = tranche(px, fd, f14, 3)
    print("== ① 펀딩 줄 세우기(L 14 · k 3, 요일 일곱 묶음): 구간마다 연 · 샤프 · 샤프 95% 구간 · 0 아래")
    out["구간"] = {}
    for n, r in spans(base).items():
        s, (lo, hi, pz) = st(r), boot(r)
        out["구간"][n] = dict(s, lo=lo, hi=hi, 영아래=pz)
        print(f"{n:16s} | 연 {s['연'] * 100:+6.1f}% · 샤프 {s['샤프']:+.2f} [{lo:+.2f}, {hi:+.2f}] · 0 아래 {pz * 100:.0f}% · 낙폭 {s['낙폭'] * 100:.0f}%")
    print("   해마다: " + " ".join(f"{y} {((1 + base[base.index.year == y]).prod() - 1) * 100:+.0f}%" for y in range(2020, 2027)))
    e, e21 = out["구간"]["2021 빼고"], None
    read1 = "2021 없이도 선다" if (e["샤프"] > 0.5 and e["lo"] > 0) else ("2021 없이는 우연과 가를 수 없다" if e["샤프"] > 0 else "2021 의 것")
    out["읽기1"] = read1
    print("읽기 ①:", read1)
    print("== ② 롱 쪽 · 숏 쪽 · 시장(같은 비중 0.5)")
    mk = tranche(px, fd, f14, 3, market=True)
    lg, sh = tranche(px, fd, f14, 3, side="롱"), tranche(px, fd, f14, 3, side="숏")
    out["쪽"] = {}
    for n, r in (("시장(12개 같은 비중 0.5)", mk), ("롱 쪽(펀딩 낮은 3개 0.5)", lg), ("숏 쪽(펀딩 높은 3개 −0.5)", sh), ("롱 쪽 − 시장", lg - mk), ("숏 쪽 + 시장(= 시장 − 높은 바구니)", sh + mk)):
        row = {sp: st(x) for sp, x in spans(r).items()}
        out["쪽"][n] = row
        print(f"{n:26s} | " + " | ".join(f"{sp} 연 {v['연'] * 100:+.0f}% 샤프 {v['샤프']:+.2f}" for sp, v in row.items()))
    print("== ③ 신호 바꾸기(같은 12개 · k 3 · 7일마다, 요일 일곱 묶음)")
    ret = {L: px.pct_change(L).to_numpy() for L in (7, 14, 28)}
    sigs = {"펀딩 L 14": f14, "수익을 걷어 낸 펀딩": resid(f14, ret[14])}
    for L in (7, 14, 28):
        sigs[f"되돌림 {L}일"] = ret[L]
        sigs[f"모멘텀 {L}일"] = -ret[L]
    out["신호"] = {}
    for n, sg in sigs.items():
        r = base if n == "펀딩 L 14" else tranche(px, fd, sg, 3)
        row = {sp: st(x) for sp, x in spans(r).items()}
        out["신호"][n] = dict(row, 펀딩상관=float(r.corr(base)))
        print(f"{n:14s} | " + " | ".join(f"{sp} 연 {v['연'] * 100:+.0f}% 샤프 {v['샤프']:+.2f}" for sp, v in row.items()) + f" | 펀딩 줄 세우기와 상관 {r.corr(base):+.2f}")
    rk = lambda a: pd.DataFrame(a).rank(axis=1)
    cc = rk(f14).corrwith(rk(ret[14]), axis=1).dropna()
    out["순위상관"] = float(cc.mean())
    print(f"펀딩 순위와 지난 14일 수익 순위의 상관(날마다 평균): {cc.mean():+.2f}")
    S = out["신호"]
    best_ret = max((n for n in S if n.startswith(("되돌림", "모멘텀"))), key=lambda n: min(S[n]["찾는 기간"]["샤프"], S[n]["확인 기간"]["샤프"]))
    okr = S["수익을 걷어 낸 펀딩"]["찾는 기간"]["샤프"] > 0.5 and S["수익을 걷어 낸 펀딩"]["확인 기간"]["샤프"] > 0.5
    okb = all(S["펀딩 L 14"][sp]["샤프"] > S[best_ret][sp]["샤프"] for sp in ("찾는 기간", "확인 기간"))
    read3 = "펀딩만의 정보가 있다" if (okr and okb) else "값 줄 세우기의 다른 얼굴일 수 있다"
    out["읽기3"] = dict(읽기=read3, 가장좋은값신호=best_ret, 걷어낸것=okr, 값신호보다=okb)
    print(f"읽기 ③: {read3} (값 줄 세우기 가운데 가장 고른 것: {best_ret} · 걷어 낸 펀딩 두 기간 0.5 넘음 {okr} · 펀딩이 그것보다 두 기간 모두 높음 {okb})")
    (C.OUT / "loop39.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
