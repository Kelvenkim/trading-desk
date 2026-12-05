"""12/5 형 요청: 추적 손절(이익 실현) 뒤 같은 방향 재진입이 '반등'에 당하는 경우의 공통점 찾기
신호: 일봉 종가 50일선 위 롱·아래 숏. 추적 손절 T(가장 좋았던 가격에서 T 되돌림, 일봉 고저가로 확인).
손절 난 날 종가에 신호가 같으면 재진입(실계좌와 같음). 재진입 하나하나를 '사건'으로 기록:
  결과 good = 재진입 뒤 직전 최저점(숏)/최고점(롱)을 새로 깸 (추세 이어짐)
       bad  = 새로 깨기 전에 또 추적 손절 or 신호 반대 (반등에 당함)
  수익 = 재진입 거래 하나의 수익률(방향 반영, 비용 0.3% 왕복)
재진입 날(손절 난 날) 기준 특징 — 그날까지 데이터만 사용."""
import numpy as np, pandas as pd, sys
D = pd.read_pickle("/home/claude/scratch/coins.pkl")
import yfinance as yf
V = {}
for s in D:
    if "Volume" not in D[s]:
        V[s] = yf.Ticker(s).history(start="2017-06-01").Volume
def rsi(x, n=14):
    d = x.diff(); u = d.clip(lower=0).ewm(alpha=1/n).mean(); v = (-d.clip(upper=0)).ewm(alpha=1/n).mean(); return 100 - 100/(1+u/v)
rows = []
for sym in D:
    d = D[sym].copy(); d["Volume"] = V[sym].reindex(d.index)
    o, h, l, c, vol = (d[k].values for k in ("Open", "High", "Low", "Close", "Volume"))
    m50 = pd.Series(c).rolling(50).mean().values; m200 = pd.Series(c).rolling(200).mean().values
    R = rsi(pd.Series(c)).values; v20 = pd.Series(vol).rolling(20).mean().values
    sd20 = pd.Series(c).pct_change().rolling(20).std().values
    sg = np.where(c > m50, 1, -1); ts = np.zeros(len(c), int)
    for j in range(1, len(c)): ts[j] = j if sg[j] != sg[j - 1] else ts[j - 1]
    lo60 = pd.Series(l).rolling(60).min().shift(1).values; hi60 = pd.Series(h).rolling(60).max().shift(1).values
    for T in (0.07, 0.10):
        pos = 0; ext = None; entry = None; ev = None; old = None; trend_start = None; i0 = 260
        for i in range(i0, len(c)):
            want = 1 if c[i] > m50[i] else -1
            if pos:
                stop = ext * (1 - pos * T)
                hit = (pos > 0 and l[i] <= stop) or (pos < 0 and h[i] >= stop)
                if ev is not None and not ev.get("done") and ((pos < 0 and l[i] < ev["old_ext"]) or (pos > 0 and h[i] > ev["old_ext"])):
                    ev["good"] = 1; ev["done"] = True
                if hit or want != pos:
                    px = (max(o[i], stop) if pos < 0 else min(o[i], stop)) if hit else c[i]
                    ret = pos * (px / entry - 1) - 0.003
                    if ev is not None:
                        ev.update(ret=ret, days=i - ev["i"]); ev.setdefault("good", 0); rows.append(ev); ev = None
                    if hit and want == pos:            # 이익 실현(추적 손절) → 같은 날 종가에 재진입 = 사건
                        x = dict(sym=sym[:3], T=T, date=d.index[i].date(), i=i, side=pos, old_ext=ext,
                                 gain_prev=ret,                                   # 직전 거래 수익
                                 ma50_gap=pos * (c[i] / m50[i] - 1) * -1,          # 50일선에서 얼마나 멀리(추세 방향으로 +)
                                 bounce=pos * (c[i] / ext - 1) * -1 * -1,          # 최저(고)점 대비 이미 되돌린 폭(+)
                                 rsi=R[i] if pos > 0 else 100 - R[i],             # 추세 방향 기준 RSI (숏이면 뒤집음: 낮을수록 과매도)
                                 ret10=pos * (c[i] / c[i - 10] - 1),              # 최근 10일 추세 방향 수익
                                 ret30=pos * (c[i] / c[i - 30] - 1),
                                 days_ext=0, volx=vol[i] / v20[i] if v20[i] else np.nan,
                                 vol_ext=np.nan, sd20=sd20[i] * np.sqrt(365),
                                 close_pos=((c[i] - l[i]) / (h[i] - l[i]) if h[i] > l[i] else .5) if pos < 0 else ((h[i] - c[i]) / (h[i] - l[i]) if h[i] > l[i] else .5),   # 반등 쪽으로 마감한 정도(1=반등 방향 끝)
                                 body=pos * (c[i] / o[i] - 1) * -1,                # 그날 캔들이 반등 방향으로 얼마나(+)
                                 broke60=int((pos < 0 and ext < lo60[i]) or (pos > 0 and ext > hi60[i])),  # 직전 최저점이 60일 신저가였나
                                 above200=int(c[i] > m200[i]), trend_age=i - ts[i])
                        # 최저(고)점이 며칠 전? 그날 거래량은?
                        k = max(range(ts[i], i + 1), key=lambda j: -l[j] if pos < 0 else h[j])
                        x["days_ext"] = i - k; x["vol_ext"] = vol[k] / v20[k] if v20[k] else np.nan
                        ev = x; entry = c[i]; ext = c[i]; continue
                    pos = 0
                else:
                    ext = max(ext, h[i]) if pos > 0 else min(ext, l[i]); continue
            if not pos:
                pos = want; entry = c[i]; ext = c[i]
df = pd.DataFrame(rows)
df.to_pickle("/home/claude/scratch/reentry.pkl")
print(len(df), "사건"); print(df.groupby(["sym", "T"]).agg(n=("good", "size"), good=("good", "mean"), ret=("ret", "mean")).round(3))
