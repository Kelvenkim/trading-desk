"""책 기준 OB — 주식(한국 시총 상위 30)으로 확인 (11/29 형: '주식으로 봐줘')
코인에서 고른 최선안(CHoCH + FVG + 상위 시간봉 추세 · OB 위끝 지정가 · 손절 OB 끝 · 익절 2R)을 그대로 가져와 '새 시장'에서 확인.
규칙은 book_ob.py와 같음. 바뀐 것은 시장 조건뿐:
  비용   : 매수 0.015% · 매도 0.015% + 거래세 0.20% · 슬리피지 한쪽 0.10%  → 왕복 약 0.43%
  최소 손절폭 : 왕복 비용의 3배 = 1.3% (코인에서 0.3% = 수수료 3배였던 원칙 그대로)
  상위 시간봉 : 1시간봉 → 일봉 추세(전날까지 닫힌 일봉) · 일봉 → 주봉 추세(지난주까지 닫힌 주봉)
  공매도 : 개인은 어려움 → 롱만 결과를 본다 (숏은 참고)
자료: 1시간봉 2023-11 ~ 2026-11 (야후, 하루 6봉) · 일봉 2005-01 ~ 2026-11 (네이버 수정주가)
python research/orderblock/book_ob_stock.py
"""
import sys, json
from itertools import product
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research/structure")); sys.path.insert(0, str(ROOT / "research/orderblock"))
import bos_test as B
import book_ob as M

SP = Path("/tmp/claude-0/-home-claude/408fe676-46d3-5fb0-93c5-0e3b3b48f96d/scratchpad/regime/data")
U = json.loads((SP / "top30.json").read_text())
M.FEE = 0.0043 / 2
M.MINRISK = float(sys.argv[1]) if len(sys.argv) > 1 else 0.013


def prep(d, rule, avail):
    d = d[["open", "high", "low", "close"]].dropna()
    S = B.structure(d)
    dh = d.resample(rule).agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    SH = B.structure(dh)
    tr = pd.Series(np.sign(SH["ev"]).astype(float), index=dh.index + avail).replace(0, np.nan).ffill()
    S["tr4"] = tr.reindex(d.index, method="ffill").fillna(0).values
    h, l, K = S["h"], S["l"], B.K; n = len(h)
    S["sh"] = [(p + K, h[p]) for p in range(K, n - K) if h[p] == h[p - K:p + K + 1].max()]
    S["sl"] = [(p + K, l[p]) for p in range(K, n - K) if l[p] == l[p - K:p + K + 1].min()]
    return S


def load_daily(code):
    d = pd.DataFrame(json.loads((SP / f"{code}.json").read_text()), columns=["d", "open", "high", "low", "close", "v"])
    d = d[(d.open > 0) & (d.v > 0)]; d.index = pd.to_datetime(d.d); return d


def run(tf):
    if tf == "1h":
        SS = {s["code"]: prep(pd.read_parquet(ROOT / f"research/orderblock/data/kr1h/{s['code']}.parquet").tz_convert("Asia/Seoul").tz_localize(None),
                              "1D", pd.Timedelta(days=1)) for s in U}
        cut = pd.Timestamp("2025-05-28")
    else:
        SS = {s["code"]: prep(load_daily(s["code"]), "W-FRI", pd.Timedelta(days=1)) for s in U}
        cut = pd.Timestamp("2016-01-01")
    ST = {c: M.setups(S) for c, S in SS.items()}
    rows, keep = [], {}
    for ev_, flt, ent, ex in product(("BOS", "CHoCH", "both"), ("none", "fvg", "htf", "fvg+htf"), ("edge", "mid"), ("2R", "3R", "liq", "trail", "leg")):
        T = []
        for code, S in SS.items():
            busy = -1
            for st in ST[code]:
                i, s, kind, lo_, hi_, fvg = st
                if i < busy or (ev_ != "both" and kind != ev_) or ("fvg" in flt and not fvg) or ("htf" in flt and S["tr4"][i] != s): continue
                r = M.trade(S, st, ent, ex)
                if r: r["code"] = code; T.append(r); busy = S["t"].get_loc(r["t"]) + r["bars"]
        T = pd.DataFrame(T)
        if not len(T): continue
        key = f"{ev_}|{flt}|{ent}|{ex}"; keep[key] = T
        L = T[T.s > 0]
        for lab, X in (("롱만", L), ("롱+숏", T)):
            A, Bq = X[X.t < cut], X[X.t >= cut]
            rows.append(dict(tf=tf, side=lab, key=key, ev=ev_, flt=flt, ent=ent, ex=ex, n=len(X), win=(X.R > 0).mean() if len(X) else np.nan,
                             avgR=X.R.mean(), IS_n=len(A), IS_R=A.R.mean(), OOS_n=len(Bq), OOS_R=Bq.R.mean(),
                             stocks_pos=sum(g.R.mean() > 0 for _, g in X.groupby("code")), risk_med=X.risk.median() * 100 if len(X) else np.nan))
    return pd.DataFrame(rows), keep


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    BEST = "CHoCH|fvg+htf|edge|2R"
    for tf in ("1h", "1d"):
        R, keep = run(tf)
        R.to_csv(Path(__file__).parent / f"book_ob_stock_{tf}.csv", index=False)
        print(f"\n######## {tf} · 최소 손절 {M.MINRISK*100:.1f}%")
        print("[코인 최선안 그대로]"); print(R[R.key == BEST].round(3).to_string(index=False))
        L = R[R.side == "롱만"]
        print("[롱만 · 차원별 평균 R]")
        for col in ("ev", "flt", "ent", "ex"): print(L.groupby(col)[["IS_R", "OOS_R"]].mean().round(3).T.to_string())
        q = L[(L.n >= 40)].assign(mh=L[["IS_R", "OOS_R"]].min(axis=1)).sort_values("mh", ascending=False).head(8)
        print("[롱만 · 두 기간 다 좋은 순 (거래 ≥ 40)]"); print(q[["key", "n", "win", "avgR", "IS_n", "IS_R", "OOS_n", "OOS_R", "stocks_pos", "risk_med"]].round(3).to_string(index=False))
        pd.to_pickle(keep, f"/tmp/book_ob_stock_{tf}.pkl")
