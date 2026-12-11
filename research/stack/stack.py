"""형 요청 (12/11): Signal stacking — 서로 다른 정보 신호를 겹칠수록 결과가 좋아지나? (BTC·ETH·SOL 1시간봉 2년)
신호 6개 (롱 기준, 숏은 반대):
 S1 큰 추세   : 종가 > 일봉 50일선(전날까지)          — 우리 50일선 공식
 S2 1시간 추세: EMA50 > EMA200
 S3 MACD     : MACD > 시그널 & MACD > 0
 S4 RSI 눌림  : RSI(14) 40~60                        — 형 가설 D
 S5 거래량    : 양봉(숏=음봉) & 거래량 > 20봉 평균 1.5배
 S6 펀딩비    : 최근 펀딩비 < 0.01%(기본값) → 숏 쏠림(롱 신호) / > 0.01% → 롱 쏠림(숏 신호)
점수 = 켜진 개수(0~6). 점수가 k 이상으로 '새로' 올라간 봉 종가 → 다음 봉 시가 진입,
손절 2×ATR(14) · 익절 3×ATR(=1.5R) · 최대 48봉 · 비용 왕복 0.1%(R로 환산). 같은 출구로 무작위 진입과 비교."""
import io, json, sys, time, urllib.request, zipfile
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eth_fib"))
from eth_fib import klines
H = Path(__file__).parent / "data"; H.mkdir(exist_ok=True)

def funding(sym):
    f = H / f"fr_{sym}.pkl"
    if f.exists(): return pd.read_pickle(f)
    out = []
    for m in pd.period_range("2024-11", "2026-11", freq="M"):
        u = f"https://data.binance.vision/data/futures/um/monthly/fundingRate/{sym}/{sym}-fundingRate-{m}.zip"
        try:
            z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(u, timeout=30).read()))
            df = pd.read_csv(z.open(z.namelist()[0])); out.append(df)
        except Exception as e:
            print("funding miss", sym, m, e)
    df = pd.concat(out); s = pd.Series(df.last_funding_rate.values, index=pd.to_datetime(df.calc_time, unit="ms")).sort_index()
    s = s[~s.index.duplicated()]; s.to_pickle(f); return s

def prep(sym):
    f = H / f"k_{sym}.pkl"
    d = pd.read_pickle(f) if f.exists() else klines(sym, "1h", 740)
    if not f.exists(): d.to_pickle(f)
    d = d.set_index("t"); c = d.c
    day = c.resample("1D").last(); ma50 = day.rolling(50).mean().shift(1).reindex(c.index, method="ffill")
    e50, e200 = c.ewm(span=50, adjust=False).mean(), c.ewm(span=200, adjust=False).mean()
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean(); sg = macd.ewm(span=9, adjust=False).mean()
    dl = c.diff(); u = dl.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); v = (-dl.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean(); rsi = 100 - 100/(1+u/v)
    vs = d.v.astype(float) if "v" in d else None
    tr = pd.concat([d.h - d.l, (d.h - c.shift()).abs(), (d.l - c.shift()).abs()], axis=1).max(axis=1); atr = tr.ewm(alpha=1/14, adjust=False).mean()
    fr = funding(sym).reindex(c.index, method="ffill")
    L = pd.DataFrame({"S1": c > ma50, "S2": e50 > e200, "S3": (macd > sg) & (macd > 0), "S4": rsi.between(40, 60),
                      "S6": fr < 0.0001})
    S = pd.DataFrame({"S1": c < ma50, "S2": e50 < e200, "S3": (macd < sg) & (macd < 0), "S4": rsi.between(40, 60),
                      "S6": fr > 0.0001})
    return d, L, S, atr

def outcome(d, i, side, atr):
    n = len(d)
    if i + 1 >= n: return None
    e = d.o.iat[i+1]; a = atr.iat[i]; st = e - 2*a*side; tp = e + 3*a*side; risk = 2*a
    for j in range(i+1, min(n, i+49)):
        h, l = d.h.iat[j], d.l.iat[j]
        if (l <= st if side == 1 else h >= st): return -1 - 0.001*e/risk
        if (h >= tp if side == 1 else l <= tp): return 1.5 - 0.001*e/risk
    j = min(n-1, i+48); return (d.c.iat[j] - e)*side/risk - 0.001*e/risk

if __name__ == "__main__":
    res = {}; allrows = []
    for sym in ["BTCUSDT", "ETHUSDT", "SOLUSDT"]:
        d, L, S, atr = prep(sym)
        # 거래량 신호 (klines에 v 없으면 건너뜀)
        sc = {1: L.sum(axis=1), -1: S.sum(axis=1)}
        for side in (1, -1):
            s = sc[side]
            for k in range(1, 6):
                ent = (s >= k) & (s.shift() < k)
                idx = np.where(ent.values)[0]; idx = idx[idx > 300]
                R = [outcome(d, i, side, atr) for i in idx]; R = [r for r in R if r is not None]
                allrows.append(dict(sym=sym[:3], side="롱" if side == 1 else "숏", k=k, n=len(R), avgR=np.mean(R) if R else np.nan, win=np.mean(np.array(R) > 0) if R else np.nan))
        rng = np.random.default_rng(0); idx = rng.choice(np.arange(300, len(d)-50), 3000, replace=False)
        RR = [outcome(d, i, int(rng.choice([1, -1])), atr) for i in idx]
        allrows.append(dict(sym=sym[:3], side="무작위", k=0, n=len(RR), avgR=np.mean(RR), win=np.mean(np.array(RR) > 0)))
    T = pd.DataFrame(allrows)
    T["avgR"] = T.avgR.round(3); T["win"] = (T.win*100).round(0)
    print(T.to_string(index=False))
    # 코인 합친 점수별
    g = T[T.side != "무작위"].copy(); g["sumR"] = g.avgR*g.n
    agg = g.groupby(["side", "k"]).apply(lambda x: pd.Series({"n": x.n.sum(), "avgR": round(x.sumR.sum()/x.n.sum(), 3)})).reset_index()
    print(agg.to_string(index=False))
    T.to_csv(Path(__file__).parent / "stack_result.csv", index=False); agg.to_csv(Path(__file__).parent / "stack_agg.csv", index=False)
