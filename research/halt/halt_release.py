"""가설: 장중 −3% 급락 규칙을, 장 마감 때 회복하면 다음 날 풀어준다 (11/26 Claude 아이디어, 12/1 시험)
SPY 1995~ 일봉. '회복' = 장중 저가가 전날 종가 대비 −3% 이하인데 종가는 −1% 위로 마감.
다음 날 시가에 샀다고 보고 그날 시가→종가, 5일, 다음 날 장중 최저, 다음 날 또 −3% 깨질 확률을 비교.
python research/halt/halt_release.py"""
import yfinance as yf
d = yf.download("SPY", start="1995-01-01", progress=False, auto_adjust=True)
d.columns = [c[0] for c in d.columns]
pc = d.Close.shift(1)
low, cl = d.Low / pc - 1, d.Close / pc - 1
nx = d.Close.shift(-1) / d.Open.shift(-1) - 1
n5 = d.Close.shift(-5) / d.Open.shift(-1) - 1
nlow = d.Low.shift(-1) / d.Open.shift(-1) - 1
A, B = (low <= -0.03) & (cl > -0.01), (low <= -0.03) & (cl <= -0.01)
for nm, m in (("회복", A), ("미회복", B), ("전체", low > -9)):
    print(nm, int(m.sum()), f"다음날 시가→종가 {nx[m].mean():+.2%} · 오른 비율 {(nx[m] > 0).mean():.0%} · 5일 {n5[m].mean():+.2%} · "
          f"다음날 장중 최저 {nlow[m].mean():+.2%} · 다음날 또 −3% {(nlow <= -0.03)[m].mean():.0%}")
