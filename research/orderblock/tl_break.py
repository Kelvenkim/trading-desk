"""12/5 형 가설 2 (차트 1.PNG, BTC 1분봉):
 하락 추세선 아래 + 위에 하락 OB(저항)가 있고 가격이 거기 닿았다 밀림 + 반등 때 생긴 단기 상승 추세선을 종가로 깨면 → 숏.
 손절 = OB 위끝, 익절 = 2R (형 차트: 손절 1.02% / 익절 2.04%). 반대(상승 추세선 위 + 상승 OB 지지 + 단기 하락선 돌파 → 롱)도 같이.
 미래 정보 없음: 스윙(좌우 5봉)은 확정된 것만, 진입은 깬 봉 종가. 비교: OB 조건 뺀 것 / 큰 추세선 조건 뺀 것.
 데이터: 1시간봉 2년(yfinance), 5분봉 180일·1분봉 60일(Binance) BTC·ETH·SOL."""
import sys, json, bisect, urllib.request, numpy as np, pandas as pd
sys.path.insert(0, "scripts"); import coach as C
FEE = C.FEE

def binance(sym, iv, days):
    out = []; end = int(pd.Timestamp.utcnow().timestamp() * 1000); start = end - days * 86400000
    while start < end:
        u = f"https://data-api.binance.vision/api/v3/klines?symbol={sym}&interval={iv}&startTime={start}&limit=1000"
        k = json.load(urllib.request.urlopen(u, timeout=30))
        if not k: break
        out += k; start = k[-1][0] + 1
    d = pd.DataFrame([[float(x) for x in r[1:5]] for r in out], columns=["open", "high", "low", "close"],
                     index=pd.to_datetime([r[0] for r in out], unit="ms"))
    return d[~d.index.duplicated()]

def run(d, sym, tf, W=5, maxlook=100, hold=120, RR=2.0):
    o, h, l, c = (d[k].values for k in ("open", "high", "low", "close")); N = len(c)
    A = C.atr(d).values if hasattr(C.atr(d), "values") else C.atr(d)
    bull = c > o; bear = c < o
    phi = [q for q in range(W, N - W) if h[q] == h[q - W:q + W + 1].max()]
    plo = [q for q in range(W, N - W) if l[q] == l[q - W:q + W + 1].min()]
    # OB (2·3캔들, 필터 없음): s=-1 하락 OB는 [e=첫 봉 저가, st=위끝]
    obs = {1: [], -1: []}
    for i in range(3, N):
        for s in (1, -1):
            up, dn = (bull, bear) if s > 0 else (bear, bull)
            if not (up[i] and dn[i - 1]): continue
            k = 3 if up[i - 2] else 2; idx = range(i - k + 1, i + 1)
            if s > 0: obs[1].append((i, h[i - 1], min(l[q] for q in idx)))
            else: obs[-1].append((i, l[i - 1], max(h[q] for q in idx)))
    oi = {s: [b[0] for b in obs[s]] for s in (1, -1)}
    rows = []; busy = -1
    for k in range(60, N - 1):
        if k <= busy: continue
        nh = bisect.bisect_right(phi, k - W); nl = bisect.bisect_right(plo, k - W)
        if nh < 2 or nl < 2: continue
        ph = phi[nh - 40:nh] if nh > 40 else phi[:nh]; pl = plo[nl - 40:nl] if nl > 40 else plo[:nl]
        for s in (-1, 1):
            # 단기 추세선 (숏이면 상승선 = 저점 2개 올라감, 롱이면 하락선)
            if s < 0:
                a, b = pl[-2], pl[-1]
                if not (l[b] > l[a] and b - a <= maxlook): continue
                f = lambda x: l[a] + (l[b] - l[a]) * (x - a) / (b - a)
                brk = c[k] < f(k) and c[k - 1] >= f(k - 1)
            else:
                a, b = ph[-2], ph[-1]
                if not (h[b] < h[a] and b - a <= maxlook): continue
                f = lambda x: h[a] + (h[b] - h[a]) * (x - a) / (b - a)
                brk = c[k] > f(k) and c[k - 1] <= f(k - 1)
            if not brk: continue
            # 큰 추세선 (숏이면 하락선 = 고점 2개 내려감, 가격이 선 아래)
            big = False
            hs = ph if s < 0 else pl
            for j in range(len(hs) - 1, 0, -1):
                q1, q2 = hs[j - 1], hs[j]
                ok = (h[q2] < h[q1]) if s < 0 else (l[q2] > l[q1])
                if ok and k - q1 <= 6 * maxlook:
                    y = (h[q1] + (h[q2] - h[q1]) * (k - q1) / (q2 - q1)) if s < 0 else (l[q1] + (l[q2] - l[q1]) * (k - q1) / (q2 - q1))
                    big = c[k] < y if s < 0 else c[k] > y
                    break
            # 위(아래)에 살아있는 같은 방향 OB: 최근 maxlook봉 안, 그 뒤 종가로 안 깨짐, 가격이 한 번 닿음, 지금 가격은 OB 밖
            ob = None
            L = obs[s]; hi_ = bisect.bisect_left(oi[s], k - 1)
            for t in range(hi_ - 1, -1, -1):
                i, e, st = L[t]
                if i < k - maxlook: break
                seg = slice(i + 1, k + 1)
                if s < 0:
                    if (c[seg] > st).any() or c[k] >= e: continue
                    if (h[i + 1:k + 1] >= e).any(): ob = (e, st); break
                else:
                    if (c[seg] < st).any() or c[k] <= e: continue
                    if (l[i + 1:k + 1] <= e).any(): ob = (e, st); break
            # 손절: OB 위끝(없으면 최근 스윙 고점/저점)
            stop = ob[1] if ob else (h[ph[-1]] if s < 0 else l[pl[-1]])
            fill = c[k]; risk = abs(stop - fill)
            if risk < 0.3 * A[k] or risk > 6 * A[k] or (s < 0 and stop <= fill) or (s > 0 and stop >= fill): continue
            tp = fill - s * RR * risk * -1 if False else fill + s * RR * risk
            px = None
            for m in range(k + 1, min(N, k + 1 + hold)):
                hitS = h[m] >= stop if s < 0 else l[m] <= stop
                hitT = l[m] <= tp if s < 0 else h[m] >= tp
                if hitS: px = (max(o[m], stop) if s < 0 else min(o[m], stop)); break
                if hitT: px = tp; break
            if px is None: m = min(N - 1, k + hold); px = c[m]
            r = (s * (px / fill - 1) - 2 * FEE) / (risk / fill)
            rows.append(dict(tf=tf, sym=sym[:3], t=d.index[k], s=s, big=big, ob=ob is not None, r=r, risk=risk / fill))
            busy = m; break
    return rows

rows = []
for sym in C.SYMS:
    rows += run(C.bars(sym), sym, "1시간 (2년)"); print(sym, len(rows), flush=True)
for sym in ("BTCUSDT", "ETHUSDT", "SOLUSDT"):
    rows += run(binance(sym, "5m", 180), sym, "5분 (180일)")
    rows += run(binance(sym, "1m", 60), sym, "1분 (60일)"); print(sym, len(rows), flush=True)
X = pd.DataFrame(rows); X.to_pickle("/home/claude/scratch/tl_break.pkl")

def S(g, nm):
    if len(g) < 10: return f"| {nm} | {len(g)} | — | — | — |"
    mid = g.t.min() + (g.t.max() - g.t.min()) / 2
    return (f"| {nm} | {len(g)} | **{g.r.mean():+.2f}** · {(g.r > 0).mean():.0%} | {g[g.t < mid].r.mean():+.2f} / {g[g.t >= mid].r.mean():+.2f} | "
            + " ".join(f"{k}{v:+.2f}" for k, v in g.groupby('sym').r.mean().items()) + " |")
H = "| 조건 | 거래 | 평균R · 승률 | 앞 / 뒤 절반 | 코인별 |\n|---|---|---|---|---|"
out = ["# 형 가설 2: 큰 추세선 + OB 저항 + 단기 추세선 이탈 → 2R (BTC·ETH·SOL)", "손익분기 승률 = 2R 기준 약 34% (비용 빼기 전)"]
for tf, g in X.groupby("tf", sort=False):
    out += [f"\n## {tf}", H,
            S(g[g.big & g.ob], "**형 가설 전체 (큰선 + OB + 이탈)**"),
            S(g[g.big & g.ob & (g.s < 0)], "  └ 숏 (차트 모양 그대로)"),
            S(g[g.big & g.ob & (g.s > 0)], "  └ 롱 (반대)"),
            S(g[~g.big & g.ob], "(비교) 큰선 없이 OB + 이탈"),
            S(g[g.big & ~g.ob], "(비교) OB 없이 큰선 + 이탈"),
            S(g[~g.big & ~g.ob], "(비교) 이탈만")]
txt = "\n".join(out); print(txt); open("research/orderblock/tl_break_result.md", "w").write(txt + "\n")
