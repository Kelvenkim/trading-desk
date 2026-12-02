"""SOXL/SOXS 매일 방향 맞히기 백테스트.
질문: 오늘 SOXL(반도체 3배)과 SOXS(반도체 -3배) 중 어느 쪽이 오를까?
= 필라델피아 반도체지수(^SOX)가 오를까 내릴까.

두 가지 타이밍 (미래 정보 사용 없음):
  A. 종가 결정: t일 종가까지 보고 결정 -> t일 종가 매수 -> t+1 종가 (종가→종가)
  B. 시가 결정: t일 시가(갭)까지 보고 결정 -> t일 시가→종가 (당일)
설계 구간 1995-2015 / 검증 구간 2016-2026 (^SOX), 실제 ETF 손익 2010-03~
"""
import sys, numpy as np, pandas as pd, yfinance as yf
from math import comb, sqrt, erf
PK = sys.argv[1] if len(sys.argv) > 1 else "/tmp/sox_ohlc.pkl"
try:
    raw = pd.read_pickle(PK)
except Exception:
    raw = yf.download(["^SOX", "SOXL", "SOXS", "^VIX"], start="1994-01-01", progress=False, auto_adjust=True)
    raw.to_pickle(PK)
S = pd.DataFrame({k: raw[k]["^SOX"] for k in ["Open", "High", "Low", "Close"]}).dropna()
c, o = S.Close, S.Open
r = c.pct_change()                  # 종가→종가
nxt = r.shift(-1)                   # 내일 수익률 (A 정답)
oc = c / o - 1                      # 당일 시가→종가 (B 정답)
gap = o / c.shift(1) - 1
vix = raw["Close"]["^VIX"].reindex(S.index).ffill()

def rsi(x, n):
    d = x.diff(); u = d.clip(lower=0).ewm(alpha=1/n).mean(); v = (-d.clip(upper=0)).ewm(alpha=1/n).mean()
    return 100 - 100 / (1 + u / v)

ma = {n: c.rolling(n).mean() for n in (5, 10, 20, 50, 200)}
R2 = rsi(c, 2)
hi20 = c.rolling(20).max(); lo20 = c.rolling(20).min()
# 신호: +1 = SOXL, -1 = SOXS  (t일 종가까지 정보)
A = {
 "항상 SOXL (기준)": pd.Series(1, index=c.index),
 "어제 오름→SOXL (추세 따라)": np.sign(r),
 "어제 내림→SOXL (반대로)": -np.sign(r),
 "5일선 위→SOXL": np.where(c > ma[5], 1, -1),
 "20일선 위→SOXL": np.where(c > ma[20], 1, -1),
 "50일선 위→SOXL": np.where(c > ma[50], 1, -1),
 "200일선 위→SOXL": np.where(c > ma[200], 1, -1),
 "20일선>50일선 (골든)": np.where(ma[20] > ma[50], 1, -1),
 "RSI2<30 SOXL / >70 SOXS": np.where(R2 < 30, 1, np.where(R2 > 70, -1, 0)),
 "200일선 위 & RSI2<10만 SOXL": np.where((c > ma[200]) & (R2 < 10), 1, 0),
 "20일 신고가→SOXL 신저가→SOXS": np.where(c >= hi20, 1, np.where(c <= lo20, -1, 0)),
 "하루 -3% 이상 급락 다음날 SOXL": np.where(r <= -0.03, 1, 0),
 "하루 +3% 이상 급등 다음날 SOXL": np.where(r >= 0.03, 1, 0),
 "VIX 30 이상→SOXL": np.where(vix >= 30, 1, 0),
}
B = {
 "항상 SOXL (기준)": pd.Series(1, index=c.index),
 "갭상승→SOXL (갭 따라)": np.sign(gap),
 "갭하락→SOXL (갭 메우기)": -np.sign(gap),
 "갭 ±1% 이상만 따라": np.where(gap >= .01, 1, np.where(gap <= -.01, -1, 0)),
 "갭 ±1% 이상만 반대": np.where(gap >= .01, -1, np.where(gap <= -.01, 1, 0)),
 "어제 종가 20일선 위→SOXL": pd.Series(np.where(c > ma[20], 1, -1), index=c.index).shift(1),
}

def pval(k, n, p0):   # 정규근사 단측
    if n == 0: return float("nan")
    z = (k - n * p0) / sqrt(n * p0 * (1 - p0)); return 0.5 * (1 - erf(z / sqrt(2)))

def evaluate(sig, ans, lo, hi):
    s = pd.Series(np.asarray(sig, float), index=c.index).loc[lo:hi]
    a = ans.loc[lo:hi]
    m = (s != 0) & s.notna() & a.notna() & (a != 0)
    s, a = s[m], a[m]
    n = len(s); k = int((np.sign(a) == s).sum())
    base = (a > 0).mean() if (s > 0).mean() > .5 else (a < 0).mean()
    # 기준: 같은 날들에서 "그 방향 고정"으로 찍었을 때 맞는 비율
    p_up = (a > 0).mean()
    p0 = (s > 0).mean() * p_up + (s < 0).mean() * (1 - p_up)
    return n, k / n if n else np.nan, p0, pval(k, n, p0), (s * a).mean() * 1e4

def table(sigs, ans, name):
    out = [f"\n## {name}\n", "| 규칙 | 구간 | 거래일 | 적중률 | 찍기 기준 | 차이 | p값 | 하루 평균 (지수, bp) |", "|---|---|---|---|---|---|---|---|"]
    for lab, sg in sigs.items():
        for lo, hi, nm in (("1995", "2015", "설계 95-15"), ("2016", "2026", "검증 16-26")):
            n, h, p0, p, bp = evaluate(sg, ans, lo, hi)
            out.append(f"| {lab} | {nm} | {n} | {h:.1%} | {p0:.1%} | {h-p0:+.1%} | {p:.3f} | {bp:+.1f} |")
    return "\n".join(out)

# 실제 ETF 손익 (2010-03~): 신호대로 SOXL 또는 SOXS 보유, 바꿀 때 0.1% 비용
L = raw["Close"]["SOXL"].reindex(c.index); Sx = raw["Close"]["SOXS"].reindex(c.index)
rl, rs = L.pct_change().shift(-1), Sx.pct_change().shift(-1)
def etf_curve(sig, lo="2010-04-01"):
    s = pd.Series(np.asarray(sig, float), index=c.index).fillna(0)
    ret = np.where(s > 0, rl, np.where(s < 0, rs, 0.0))
    ret = pd.Series(ret, index=c.index).loc[lo:].fillna(0)
    cost = (s.loc[lo:].diff().abs() > 0) * 0.001
    ret = ret - cost
    eq = (1 + ret).cumprod(); yrs = len(ret) / 252
    dd = (eq / eq.cummax() - 1).min()
    return eq.iloc[-1] ** (1 / yrs) - 1, dd, eq.iloc[-1]

def main():
    lines = ["# SOXL/SOXS 매일 방향 백테스트", f"데이터: ^SOX {S.index[0].date()} ~ {S.index[-1].date()}, SOXL/SOXS 2010-03~",
             f"지수가 오른 날 비율: 설계 {(r.loc['1995':'2015']>0).mean():.1%} / 검증 {(r.loc['2016':]>0).mean():.1%}"]
    lines.append(table(A, nxt, "A. 종가에 결정 → 다음날 종가까지 보유"))
    lines.append(table(B, oc, "B. 시가(갭) 보고 결정 → 당일 시가→종가"))
    lines += ["\n## 실제 SOXL/SOXS로 굴렸을 때 (2010-04 ~ 현재, 교체 비용 0.1%)", "| 규칙 | 연복리 | 최대 낙폭 | 1달러 → |", "|---|---|---|---|"]
    for lab, sg in A.items():
        cg, dd, f = etf_curve(sg)
        lines.append(f"| {lab} | {cg:+.1%} | {dd:.0%} | {f:,.2f} |")
    # 최근 1년
    lines += ["\n## 최근 1년 (2025-12 ~) 실제 ETF", "| 규칙 | 연복리 | 최대 낙폭 |", "|---|---|---|"]
    for lab, sg in A.items():
        cg, dd, f = etf_curve(sg, "2025-12-01")
        lines.append(f"| {lab} | {cg:+.1%} | {dd:.0%} |")
    txt = "\n".join(lines); print(txt)
    open("research/soxl/result.md", "w").write(txt + "\n")
main()
