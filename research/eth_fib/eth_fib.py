"""형 가설 D (12/8): ETH 피보나치 되돌림 + RSI 40~60 + MACD 추세 → 익절 +15% / 손절 −9%.

규칙(형 설명을 숫자로 옮긴 것):
- 봉: 4시간봉 (형이 안 정함 → 15%/9% 목표에 맞춰 Claude가 고름; 1시간·일봉도 같이 비교)
- 추세(MACD 12/26/9): MACD > 시그널 & MACD > 0 → 상승 = 롱만 / MACD < 시그널 & MACD < 0 → 하락 = 숏만
- 피보나치: 최근 N봉 고점·저점(파동) 기준, 상승이면 저점→고점 되돌림 0.382~0.618 구간에 종가가 있을 때(롱),
  하락이면 고점→저점 반등 0.382~0.618 구간(숏)
- RSI(14) 40~60
- 다음 봉 시가 진입, 익절 +15% / 손절 −9% (같은 봉에 둘 다 닿으면 손절로 침), 한 번에 1개
- 수수료+슬리피지 왕복 0.1%
비교: 같은 익절·손절로 무작위 진입(같은 방향 비율), 대박 5% 빼기, BTC·SOL에도.
"""
import json, sys, time, urllib.request, random
import pandas as pd, numpy as np

COST = 0.001
TP, SL = 0.15, 0.09


def klines(sym, interval, days):
    end = int(time.time() * 1000); start = end - days * 86400_000; out = []
    while start < end:
        u = f"https://data-api.binance.vision/api/v3/klines?symbol={sym}&interval={interval}&startTime={start}&limit=1000"
        k = json.load(urllib.request.urlopen(u))
        if not k: break
        out += k; start = k[-1][0] + 1
    df = pd.DataFrame(out, columns=list("tohlcv") + ["x"] * 6)[list("tohlc")]
    df[list("ohlc")] = df[list("ohlc")].astype(float)
    df["t"] = pd.to_datetime(df.t, unit="ms")
    return df.drop_duplicates("t").reset_index(drop=True)


def signals(df, N=50):
    c = df.c
    e12, e26 = c.ewm(span=12, adjust=False).mean(), c.ewm(span=26, adjust=False).mean()
    macd = e12 - e26; sig = macd.ewm(span=9, adjust=False).mean()
    d = c.diff(); up = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = 100 - 100 / (1 + up / dn)
    hi, lo = df.h.rolling(N).max(), df.l.rolling(N).min()
    rng = hi - lo
    upt = (macd > sig) & (macd > 0); dnt = (macd < sig) & (macd < 0)
    rsi_ok = (rsi >= 40) & (rsi <= 60)
    long_fib = (c <= hi - 0.382 * rng) & (c >= hi - 0.618 * rng)
    short_fib = (c >= lo + 0.382 * rng) & (c <= lo + 0.618 * rng)
    s = pd.Series(0, index=df.index)
    s[upt & rsi_ok & long_fib] = 1
    s[dnt & rsi_ok & short_fib] = -1
    return s


def run(df, s, rnd=None):
    tr = []; i = 60; n = len(df)
    while i < n - 1:
        side = s.iat[i] if rnd is None else rnd(i)
        if side == 0: i += 1; continue
        e = df.o.iat[i + 1]; j = i + 1; res = None
        tp = e * (1 + TP * side); sl = e * (1 - SL * side)
        while j < n:
            h, l = df.h.iat[j], df.l.iat[j]
            hit_sl = l <= sl if side == 1 else h >= sl
            hit_tp = h >= tp if side == 1 else l <= tp
            if hit_sl: res = -SL; break
            if hit_tp: res = TP; break
            j += 1
        if res is None: res = (df.c.iat[-1] / e - 1) * side
        tr.append(dict(t=str(df.t.iat[i + 1]), side=int(side), ret=res - COST, bars=j - i, open=j >= n))
        i = j + 1
    return tr


def summ(tr):
    if not tr: return dict(n=0)
    r = np.array([x["ret"] for x in tr])
    eq = np.cumprod(1 + r); mdd = (eq / np.maximum.accumulate(eq) - 1).min()
    k = max(1, int(len(r) * 0.05)); trim = np.sort(r)[:-k] if len(r) > 5 else r
    return dict(n=len(r), win=round((r > 0).mean() * 100), avg=round(r.mean() * 100, 2),
                total=round((eq[-1] - 1) * 100, 1), mdd=round(mdd * 100, 1), avg_no_top5=round(trim.mean() * 100, 2),
                long=int(sum(x["side"] == 1 for x in tr)), short=int(sum(x["side"] == -1 for x in tr)))


if __name__ == "__main__":
    out = {}
    for sym in ["ETHUSDT", "BTCUSDT", "SOLUSDT"]:
        for iv, days in [("4h", 1100), ("1h", 730), ("1d", 2200)]:
            df = klines(sym, iv, days); s = signals(df)
            tr = run(df, s); S = summ(tr)
            # 무작위 비교: 신호 빈도·방향 비율 같게, 200번
            p = (s != 0).mean(); pl = (s == 1).sum() / max(1, (s != 0).sum())
            rs = []
            for seed in range(200):
                R = random.Random(seed)
                rt = run(df, s, rnd=lambda i: (1 if R.random() < pl else -1) if R.random() < p else 0)
                if rt: rs.append(np.mean([x["ret"] for x in rt]) * 100)
            S["random_avg"] = round(float(np.mean(rs)), 2); S["beat_random_pct"] = round(float((np.array(rs) < S.get("avg", -99)).mean() * 100))
            last2m = [x for x in tr if x["t"] >= str(df.t.iat[-1] - pd.Timedelta(days=61))]
            S["last_2m"] = summ(last2m)
            S["from"] = str(df.t.iat[0].date())
            out[f"{sym} {iv}"] = S
            if sym == "ETHUSDT" and iv == "4h": out["ETH_4h_trades"] = tr[-12:]
            print(sym, iv, S, flush=True)
    json.dump(out, open(sys.argv[1] if len(sys.argv) > 1 else "research/eth_fib/result.json", "w"), ensure_ascii=False, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
