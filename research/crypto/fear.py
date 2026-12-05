"""12/5 형 요청: 공포지수(코인 공포·탐욕 지수, VIX)가 반등을 미리 알려주나
 ① 재진입 1,149번(reentry.py)에 공포지수를 붙여 '반등에 당함'과 관계 보기
 ② 공포지수 구간별로 다음 5·10·20일 비트코인 수익 (반등이 '미리' 나오나)
 코인 공포·탐욕: alternative.me (0=극단 공포, 100=극단 탐욕, 2018-02~) · VIX: yfinance ^VIX"""
import json, numpy as np, pandas as pd
F = json.load(open("/home/claude/scratch/fng.json"))["data"]
fng = pd.Series({pd.Timestamp(int(x["timestamp"]), unit="s").date(): int(x["value"]) for x in F}).sort_index()
vix = pd.read_pickle("/home/claude/scratch/vix.pkl"); vix.index = vix.index.date
vix = vix.reindex(pd.date_range(min(vix.index), max(fng.index)).date).ffill()
ev = pd.read_pickle("/home/claude/scratch/reentry.pkl")
ev["fng"] = ev.date.map(fng); ev["fng7"] = ev.date.map(fng - fng.shift(7))
vx = pd.Series(vix.values, index=vix.index); v20 = vx.rolling(20).mean()
ev["vix"] = ev.date.map(vx); ev["vixx"] = ev.date.map(vx / v20)
# 추세 방향 기준: 숏(하락 추세)이면 공포가 '추세 쪽 극단', 롱이면 탐욕이 극단 → crowd = 추세 쪽으로 쏠린 정도
ev["crowd"] = np.where(ev.side < 0, 100 - ev.fng, ev.fng)
ev["era"] = np.where(pd.to_datetime(ev.date) < "2022-01-01", "18-21", "22-26")
ev["win"] = (ev.ret > 0).astype(int)
ev = ev.dropna(subset=["fng"])
print(f"공포지수 붙은 재진입 {len(ev)}번\n")
def tab(col, bins, labels):
    ev["b"] = pd.cut(ev[col], bins, labels=labels)
    t = ev.groupby(["b", "era"], observed=True).agg(n=("ret", "size"), 평균=("ret", "mean"), 승률=("win", "mean")).round(3)
    print(t.unstack(1)); print()
print("== 추세 쪽 쏠림 (숏일 때 공포, 롱일 때 탐욕) — 높을수록 군중이 추세 쪽 극단"); tab("crowd", [-1, 50, 70, 85, 101], ["~50", "50~70", "70~85", "85~"])
for side, nm in ((-1, "숏 재진입 — 공포 지수 그대로"), (1, "롱 재진입")):
    print("==", nm)
    sub = ev[ev.side == side]; sub = sub.assign(b=pd.cut(sub.fng, [-1, 20, 40, 60, 80, 101], labels=["극공포~20", "20~40", "40~60", "60~80", "극탐욕80~"]))
    print(sub.groupby(["b", "era"], observed=True).agg(n=("ret", "size"), 평균=("ret", "mean"), 승률=("win", "mean")).round(3).unstack(1)); print()
print("== VIX 급등 (VIX / 20일 평균)"); tab("vixx", [0, 0.9, 1.1, 1.3, 9], ["~0.9", "0.9~1.1", "1.1~1.3", "1.3~"])
print("== 30일 추세 약함(5% 미만) 빼고 남은 재진입에서도 공포가 차이 나나")
s2 = ev[ev.ret30 >= 0.05].copy(); s2["b"] = pd.cut(s2.crowd, [-1, 70, 85, 101], labels=["~70", "70~85", "85~"])
print(s2.groupby(["b", "era"], observed=True).agg(n=("ret", "size"), 평균=("ret", "mean"), 승률=("win", "mean")).round(3).unstack(1)); print()
# ② 미리 나오나: 비트코인 다음 수익
C = pd.read_pickle("/home/claude/scratch/coins.pkl")["BTC-USD"].Close; C.index = C.index.date
df = pd.DataFrame({"fng": fng, "c": C.reindex(fng.index)}).dropna()
for k in (5, 10, 20): df[f"f{k}"] = df.c.shift(-k) / df.c - 1
df["b"] = pd.cut(df.fng, [-1, 10, 20, 40, 60, 80, 101], labels=["~10", "10~20", "20~40", "40~60", "60~80", "80~"])
df["era"] = np.where(pd.to_datetime(df.index) < "2022-01-01", "18-21", "22-26")
print("== 공포·탐욕 구간별 비트코인 다음 5·10·20일 수익 (평균 / 오른 비율)")
g = df.groupby(["b", "era"], observed=True)
print(pd.concat([g.size().rename("일수"), g.f10.mean().round(3).rename("10일 평균"), g.f10.apply(lambda x: (x > 0).mean()).round(2).rename("10일 오른비율"), g.f20.mean().round(3).rename("20일 평균")], axis=1).unstack(1))
print("\n오늘(12/5) 코인 공포·탐욕:", fng.iloc[-1], "· 최근 7일:", fng.iloc[-7:].tolist())
ev.to_pickle("/home/claude/scratch/reentry_fear.pkl")
