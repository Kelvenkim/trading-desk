# -*- coding: utf-8 -*-
"""인스타 'Mean Reversion' z-점수 전략 검증.
z = (가격 - N봉 평균) / N봉 표준편차. z < -2 롱, z > +2 숏, z가 0(평균)으로 돌아오면 청산. 손절 없음 (영상 그대로).
변형: N = 20/50/100, 진입 2.0/2.5, 최대 보유(시간 손절) 있음/없음.
비용: ETH 왕복 0.1%, EURUSD 왕복 0.012% (스프레드 약 1pip 가정).
비교: 같은 횟수·같은 방향·같은 보유 시간으로 무작위 진입 200번."""
import os, sys, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "hyung_formula"))
from bt import klines
import yfinance as yf

def load():
    out = {}
    for iv in ["15m", "1h"]:
        d = klines(interval=iv); out[f"ETH {iv}"] = (d.set_index("t").c, 0.001)
    fx = yf.download("EURUSD=X", period="729d", interval="1h", progress=False, auto_adjust=True)["Close"].squeeze().dropna()
    out["EURUSD 1h"] = (fx, 0.00012)
    return out

def run(c, N, ent, maxh, cost):
    p = c.values; mu = c.rolling(N).mean().values; sd = c.rolling(N).std().values
    z = (p - mu) / sd; tr = []; i = N; n = len(p)
    while i < n - 1:
        if np.isnan(z[i]): i += 1; continue
        side = 1 if z[i] < -ent else (-1 if z[i] > ent else 0)
        if not side: i += 1; continue
        e = p[i]; j = i + 1
        while j < n - 1:
            if (side == 1 and z[j] >= 0) or (side == -1 and z[j] <= 0): break
            if maxh and j - i >= maxh: break
            j += 1
        tr.append((i, j, side, side * (p[j] / e - 1) - cost)); i = j + 1
    return tr

def rand(c, tr, cost, rng, reps=200):
    p = c.values; n = len(p); res = []
    for _ in range(reps):
        s = []
        for i, j, side, _ in tr:
            h = j - i; k = rng.integers(0, n - h - 1)
            s.append(side * (p[k + h] / p[k] - 1) - cost)
        res.append(np.mean(s))
    return float(np.mean(res)), float(np.percentile(res, 95))

if __name__ == "__main__":
    rng = np.random.default_rng(5); rows = []
    for name, (c, cost) in load().items():
        mid = len(c) // 2
        for N in (20, 50, 100):
            for ent in (2.0, 2.5):
                for maxh in (0, 4 * N):
                    tr = run(c, N, ent, maxh, cost)
                    if not tr: continue
                    r = np.array([t[3] for t in tr]); y1 = np.array([t[3] for t in tr if t[0] < mid]); y2 = np.array([t[3] for t in tr if t[0] >= mid])
                    eq = np.cumprod(1 + r); mdd = (eq / np.maximum.accumulate(eq) - 1).min()
                    rm, r95 = rand(c, tr, cost, rng)
                    gross = (r + cost).mean()
                    rows.append(dict(시장=name, N=N, 진입=ent, 시간손절=maxh or "없음", 거래수=len(r), 승률=round((r > 0).mean() * 100, 1),
                                     평균수익_비용전=round(gross * 100, 3), 평균수익=round(r.mean() * 100, 3), 누적=round((eq[-1] - 1) * 100, 1), MDD=round(mdd * 100, 1),
                                     전반=round(y1.mean() * 100, 3) if len(y1) else None, 후반=round(y2.mean() * 100, 3) if len(y2) else None,
                                     최악=round(r.min() * 100, 2), 무작위평균=round(rm * 100, 3), 무작위상위5=round(r95 * 100, 3)))
    df = pd.DataFrame(rows); df.to_csv("result.csv", index=False)
    pd.set_option("display.width", 250); print(df.to_string(index=False))
