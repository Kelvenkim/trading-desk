# -*- coding: utf-8 -*-
"""z-점수 평균회귀 + 미리 정한 수정 3가지 검증.
 S 손절: 진입 시점 σ의 1.5배만큼 반대로 가면 손절 (꼬리 손실 차단)
 T 추세 필터: 긴 평균(4N봉) 위에서는 롱만, 아래에서는 숏만 = 상승장 눌림 매수 / 하락장 반등 매도
 ST 둘 다
1년차(앞 절반)로 고르고 2년차(뒤 절반)에서 확인. 무작위 비교 200번."""
import numpy as np, pandas as pd
from zs import load, rand

def run(c, N, ent, cost, stop, trend):
    p = c.values; mu = c.rolling(N).mean().values; sd = c.rolling(N).std().values
    lt = c.rolling(4 * N).mean().values
    z = (p - mu) / sd; tr = []; i = 4 * N; n = len(p)
    while i < n - 1:
        side = 1 if z[i] < -ent else (-1 if z[i] > ent else 0)
        if side and trend and ((side == 1 and p[i] < lt[i]) or (side == -1 and p[i] > lt[i])): side = 0
        if not side: i += 1; continue
        e = p[i]; sl = e - side * 1.5 * sd[i]; j = i + 1; x = None
        while j < n - 1:
            if stop and ((side == 1 and p[j] <= sl) or (side == -1 and p[j] >= sl)): x = p[j]; break
            if (side == 1 and z[j] >= 0) or (side == -1 and z[j] <= 0): x = p[j]; break
            if j - i >= 4 * N: x = p[j]; break
            j += 1
        x = p[j] if x is None else x
        tr.append((i, j, side, side * (x / e - 1) - cost)); i = j + 1
    return tr

def st(r):
    if len(r) == 0: return dict(n=0)
    eq = np.cumprod(1 + r); return dict(n=len(r), 승률=round((r > 0).mean() * 100, 1), 평균=round(r.mean() * 100, 3),
        누적=round((eq[-1] - 1) * 100, 1), MDD=round((eq / np.maximum.accumulate(eq) - 1).min() * 100, 1), 최악=round(r.min() * 100, 2))

if __name__ == "__main__":
    rng = np.random.default_rng(9); rows = []
    for name, (c, cost) in load().items():
        mid = len(c) // 2
        for N in (20, 50):
            for v, (s, t) in {"원본": (0, 0), "S 손절": (1, 0), "T 추세필터": (0, 1), "ST 둘다": (1, 1)}.items():
                tr = run(c, N, 2.0, cost, s, t)
                r1 = np.array([x[3] for x in tr if x[0] < mid]); r2 = np.array([x[3] for x in tr if x[0] >= mid])
                y2 = [x for x in tr if x[0] >= mid]
                rm, r95 = rand(c, y2, cost, rng) if y2 else (np.nan, np.nan)
                a, b = st(r1), st(r2)
                rows.append(dict(시장=name, N=N, 버전=v, 전반_n=a.get("n"), 전반_승률=a.get("승률"), 전반_평균=a.get("평균"), 전반_MDD=a.get("MDD"),
                                 후반_n=b.get("n"), 후반_승률=b.get("승률"), 후반_평균=b.get("평균"), 후반_MDD=b.get("MDD"), 후반_최악=b.get("최악"),
                                 무작위평균=round(rm * 100, 3), 무작위상위5=round(r95 * 100, 3)))
    df = pd.DataFrame(rows); df.to_csv("result2.csv", index=False)
    pd.set_option("display.width", 250); print(df.to_string(index=False))
