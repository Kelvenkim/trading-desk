"""B 검증: 지수 시가 데이터는 2000년대에 '전일 종가 복사'가 많아 못 믿음.
그래서 실제로 살 수 있는 SOXL 자체의 시가/종가로 다시 확인.
규칙: SOXL 시가가 전일 종가보다 +g% 이상 → 시가에 SOXL, -g% 이하 → 시가에 SOXS, 당일 종가 청산.
"""
import sys, numpy as np, pandas as pd
raw = pd.read_pickle(sys.argv[1])
o, c = raw["Open"]["SOXL"], raw["Close"]["SOXL"]
so, sc = raw["Open"]["SOXS"], raw["Close"]["SOXS"]
d = pd.DataFrame({"gap": o / c.shift(1) - 1, "L": c / o - 1, "S": sc / so - 1}).dropna().loc["2010-04":]
print("| 갭 기준(SOXL) | 구간 | 거래일 | 적중률 | 하루 평균(비용 0.1% 뺌) | 연복리 | 최대 낙폭 |\n|---|---|---|---|---|---|---|")
for g in (0.0, 0.03, 0.05):
    for lo, hi, nm in (("2010", "2017", "앞 10-17"), ("2018", "2026", "뒤 18-26"), ("2025-12", "2026", "최근 1년")):
        x = d.loc[lo:hi]
        sig = np.where(x.gap >= g, 1, np.where(x.gap <= -g, -1, 0)) if g else np.sign(x.gap)
        ret = np.asarray(np.where(sig > 0, x.L, np.where(sig < 0, x.S, 0.0)) - (sig != 0) * 0.001, float)
        m = sig != 0; n = int(m.sum())
        hit = np.asarray((sig > 0) & (x.L > 0).values | (sig < 0) & (x.S > 0).values)[m].mean()
        eq = np.cumprod(1 + ret); yrs = len(x) / 252
        dd = (eq / np.maximum.accumulate(eq) - 1).min()
        print(f"| ±{g:.0%} | {nm} | {n} | {hit:.1%} | {ret[m].mean()*100:+.2f}% | {eq[-1]**(1/yrs)-1:+.1%} | {dd:.0%} |")
