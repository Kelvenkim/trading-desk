"""하루 1번 거래하려면 몇 개 겹쳐야? — 1시간봉·15분봉, 점수 k 이상 '새로' 된 횟수(하루당) + 한 번에 1포지션일 때 실제 거래 수"""
import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eth_fib"))
import numpy as np, pandas as pd
import stack as S
from eth_fib import klines
H = S.H
def signals(sym, iv):
    f = H / f"k_{sym}_{iv}.pkl"
    d = pd.read_pickle(f) if f.exists() else klines(sym, iv, 730)
    if not f.exists(): d.to_pickle(f)
    d = d.set_index("t"); c = d.c
    day = c.resample("1D").last(); ma50 = day.rolling(50).mean().shift(1).reindex(c.index, method="ffill")
    e50, e200 = c.ewm(span=50, adjust=False).mean(), c.ewm(span=200, adjust=False).mean()
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean(); sg = macd.ewm(span=9, adjust=False).mean()
    dl = c.diff(); u = dl.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); v = (-dl.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean(); rsi = 100-100/(1+u/v)
    tr = pd.concat([d.h-d.l, (d.h-c.shift()).abs(), (d.l-c.shift()).abs()], axis=1).max(axis=1); atr = tr.ewm(alpha=1/14, adjust=False).mean()
    fr = S.funding(sym).reindex(c.index, method="ffill")
    L = ((c > ma50).astype(int) + (e50 > e200) + ((macd > sg) & (macd > 0)) + rsi.between(40, 60) + (fr < 0.0001))
    Sh = ((c < ma50).astype(int) + (e50 < e200) + ((macd < sg) & (macd < 0)) + rsi.between(40, 60) + (fr > 0.0001))
    return d, L, Sh, atr
hold = {"1h": 48, "15m": 96}
rows = []
for iv in ["1h", "15m"]:
    for sym in ["BTCUSDT", "ETHUSDT", "SOLUSDT"]:
        d, L, Sh, atr = signals(sym, iv); days = (d.index[-1] - d.index[300]).days
        for k in (3, 4, 5):
            eL = (L >= k) & (L.shift() < k); eS = (Sh >= k) & (Sh.shift() < k)
            ev = np.where((eL | eS).values)[0]; ev = ev[ev > 300]
            # 한 번에 1포지션: 진입 후 청산까지 새 신호 무시
            n, i_free, Rs = 0, 0, []
            for i in ev:
                if i < i_free: continue
                side = 1 if eL.iat[i] else -1
                e = d.o.iat[i+1] if i+1 < len(d) else None
                if e is None: break
                a = atr.iat[i]; st = e-2*a*side; tp = e+3*a*side; j_end = min(len(d)-1, i+hold[iv]); r = None
                for j in range(i+1, j_end+1):
                    if (d.l.iat[j] <= st if side == 1 else d.h.iat[j] >= st): r = -1; break
                    if (d.h.iat[j] >= tp if side == 1 else d.l.iat[j] <= tp): r = 1.5; break
                if r is None: r = (d.c.iat[j_end]-e)*side/(2*a)
                Rs.append(r - 0.001*e/(2*a)); i_free = j + 1; n += 1
            rows.append(dict(봉=iv, 코인=sym[:3], k=k, 신호_하루=round(len(ev)/days, 2), 실제거래_하루=round(n/days, 2), 거래당R=round(np.mean(Rs), 3) if Rs else None))
T = pd.DataFrame(rows); print(T.to_string(index=False))
print(T.groupby(["봉", "k"])[["신호_하루", "실제거래_하루", "거래당R"]].mean().round(3).to_string())
T.to_csv(Path(__file__).parent / "freq_result.csv", index=False)
