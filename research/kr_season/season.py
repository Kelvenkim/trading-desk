"""형 가설 (12/10): 12월~4월만 보유, 5~11월은 현금 — 코스피 지수로 계절 부분만 먼저 시험 (2007~)
매수 = 11월 마지막 거래일 종가, 매도 = 4월 마지막 거래일 종가. 지수(가격) 기준이라 배당 빠짐. 비용 왕복 0.3%(수수료+거래세) 반영."""
import yfinance as yf, pandas as pd, numpy as np
k = yf.download("^KS11", start="2006-11-01", progress=False, auto_adjust=True)["Close"].squeeze().dropna()
m = k.resample("ME").last()
rows = []
for y in range(2007, 2026):
    try:
        b = m[f"{y}-11"].iat[0]; s = m[f"{y+1}-04"].iat[0]; s_prev = m[f"{y}-04"].iat[0]
    except Exception:
        continue
    rows.append(dict(겨울=f"{y}/12~{y+1}/4", 겨울수익=s / b - 1 - 0.003, 여름=f"{y}/5~{y}/11", 여름수익=b / s_prev - 1))
d = pd.DataFrame(rows)
print(d.assign(겨울수익=lambda x: (x.겨울수익 * 100).round(1), 여름수익=lambda x: (x.여름수익 * 100).round(1)).to_string(index=False))
w = d.겨울수익; s = d.여름수익
print(f"\n겨울 {len(w)}번: 평균 {w.mean()*100:+.2f}% · 중앙 {w.median()*100:+.2f}% · 이긴 해 {(w>0).sum()}/{len(w)} · 누적 {(np.prod(1+w)-1)*100:+.0f}%")
print(f"여름 {len(s)}번: 평균 {s.mean()*100:+.2f}% · 중앙 {s.median()*100:+.2f}% · 이긴 해 {(s>0).sum()}/{len(s)} · 누적 {(np.prod(1+s)-1)*100:+.0f}%")
print(f"겨울 > 여름인 해: {(w.values > s.values[: len(w)]).sum()}/{len(w)}")
bh = k[k.index >= "2007-11-30"]; print(f"계속 보유 2007/11 말 → 지금: {(bh.iat[-1]/bh.iat[0]-1)*100:+.0f}% ({bh.index[-1].date()})")
# 최대 낙폭 (겨울만 보유 곡선)
eq = []; v = 1.0
for _, r in d.iterrows(): v *= 1 + r.겨울수익; eq.append(v)
eq = np.array(eq); print("겨울 전략 해마다 낙폭(연말 기준) 최저", round((eq / np.maximum.accumulate(eq) - 1).min() * 100, 1))
d.to_csv("research/kr_season/season_kospi.csv", index=False)
