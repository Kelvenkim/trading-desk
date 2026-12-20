# -*- coding: utf-8 -*-
"""형 매매 공식 백테스트 (ETH 15분봉, 최근 2년).

진입 유형 (형이 고른 3개)
  A 채널 0선 롱   : 올라가는 피벗 저점 2개로 0선, 사이 고점으로 폭. 0선 근처 터치 후 0선 위 마감 → 다음 봉이 그 봉 고점 돌파 시 롱
  B 추세선 이탈   : 피벗 저점 2개 상승 추세선을 종가로 이탈 → 다음 봉이 그 봉 저점 깨면 숏 (하락 추세선 상향 이탈은 롱, 대칭)
  C 깨진 지지·저항 재확인 : 직전 피벗 고점을 종가로 돌파 → 32봉 안에 그 가격까지 되돌림 후 위에서 마감 → 다음 봉이 고점 돌파 시 롱 (지지 이탈은 숏, 대칭)
공통
  손절: 구조 기준 (A: 터치봉 저점/0선 아래, B: 최근 4봉 고점/저점 너머, C: 재확인봉 저점/고점 너머) + 0.2 ATR
  익절: 2R, 최대 보유 96봉(24시간) 뒤 종가 청산. 같은 봉에서 손절·익절 둘 다 닿으면 손절로 침 (보수적)
  비용: 왕복 0.1% (수수료) → R 단위로 환산해 차감
  손절 폭 0.15% 미만, 3% 초과 신호는 제외
필터 (형: "백테스트해서 더 좋았던 걸로")
  none / VWAP (롱은 VWAP 위, 숏은 아래, 매일 UTC 0시 초기화) / RSI (롱 RSI>70 제외, 숏 RSI<30 제외) / 둘 다
  → 1년차로 고르고, 2년차에서 확인 (같은 데이터로 고르고 채점하지 않기)
비교: 같은 개수·같은 방향·같은 손절 폭 분포로 무작위 진입 300번
"""
import os, json, time, urllib.request
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data"); os.makedirs(DATA, exist_ok=True)
K = 8            # 피벗 좌우 봉 수 (15분봉 8개 = 2시간)
RR = 2.0
COST = 0.001
HOLD = 96


def klines(sym="ETHUSDT", interval="15m", days=730):
    f = os.path.join(DATA, f"{sym}_{interval}.pkl")
    if os.path.exists(f) and time.time() - os.path.getmtime(f) < 6 * 3600:
        return pd.read_pickle(f)
    end = int(time.time() * 1000); start = end - days * 86400_000; out = []
    while start < end:
        u = f"https://data-api.binance.vision/api/v3/klines?symbol={sym}&interval={interval}&startTime={start}&limit=1000"
        k = json.load(urllib.request.urlopen(u, timeout=30))
        if not k: break
        out += k; start = k[-1][0] + 1
    df = pd.DataFrame(out, columns=list("tohlcv") + ["x"] * 6)[list("tohlcv")]
    df[list("ohlcv")] = df[list("ohlcv")].astype(float)
    df["t"] = pd.to_datetime(df.t, unit="ms")
    df = df.drop_duplicates("t").reset_index(drop=True)
    df.to_pickle(f)
    return df


def indicators(df):
    h, l, c, v = df.h.values, df.l.values, df.c.values, df.v.values
    tr = np.maximum(h - l, np.maximum(abs(h - np.roll(c, 1)), abs(l - np.roll(c, 1)))); tr[0] = h[0] - l[0]
    atr = pd.Series(tr).ewm(alpha=1 / 14, adjust=False).mean().values
    d = np.diff(c, prepend=c[0])
    up = pd.Series(np.clip(d, 0, None)).ewm(alpha=1 / 14, adjust=False).mean()
    dn = pd.Series(np.clip(-d, 0, None)).ewm(alpha=1 / 14, adjust=False).mean()
    rsi = (100 - 100 / (1 + up / dn.replace(0, np.nan))).fillna(50).values
    tp = (h + l + c) / 3
    day = df.t.dt.floor("D")
    pv = pd.Series(tp * v).groupby(day).cumsum(); vv = pd.Series(v).groupby(day).cumsum()
    vwap = (pv / vv.replace(0, np.nan)).ffill().values
    # 피벗 (확인 시점 = p + K)
    n = len(df); ph = np.zeros(n, bool); pl = np.zeros(n, bool)
    for p in range(K, n - K):
        w = slice(p - K, p + K + 1)
        if h[p] == h[w].max(): ph[p] = True
        if l[p] == l[w].min(): pl[p] = True
    return atr, rsi, vwap, ph, pl


def signals(df, atr, rsi, vwap, ph, pl):
    """각 봉 i에서 '다음 봉 돌파 시 진입' 대기 신호를 만든다. 반환: list of dict"""
    o, h, l, c = df.o.values, df.h.values, df.l.values, df.c.values
    n = len(df); sigs = []
    lows, highs = [], []           # 확인된 피벗 (index)
    below_run = {}                 # 채널별 0선 아래 연속 마감 수
    brk_up = None; brk_dn = None   # C: (레벨, 만료 index)
    for i in range(2 * K + 2, n - 1):
        p = i - K
        if pl[p]: lows.append(p)
        if ph[p]: highs.append(p)
        a = atr[i]
        # ---------- A / B (상승 추세선 = 0선) ----------
        if len(lows) >= 2:
            p1, p2 = lows[-2], lows[-1]
            if l[p2] > l[p1]:
                s = (l[p2] - l[p1]) / (p2 - p1)
                line = lambda j: l[p2] + s * (j - p2)
                mid = [q for q in highs if p1 < q < p2]
                if mid:
                    q = max(mid, key=lambda j: h[j]); W = h[q] - line(q)
                    key = (p1, p2)
                    run = below_run.get(key, 0)
                    run = run + 1 if c[i] < line(i) else 0
                    below_run[key] = run
                    alive = run < 8 and not below_run.get((key, "dead"), False)
                    if run >= 8: below_run[(key, "dead")] = True
                    if alive and W > 0:
                        Li = line(i)
                        if l[i] <= Li + 0.15 * W and Li < c[i] < Li + 0.5 * W:
                            sigs.append(dict(i=i, typ="A", side=1, trig=h[i], sl=min(l[i], Li) - 0.2 * a))
                # B: 첫 종가 이탈
                if c[i] < line(i) and c[i - 1] >= line(i - 1):
                    sigs.append(dict(i=i, typ="B", side=-1, trig=l[i], sl=h[i - 3:i + 1].max() + 0.2 * a))
        if len(highs) >= 2:
            q1, q2 = highs[-2], highs[-1]
            if h[q2] < h[q1]:
                s = (h[q2] - h[q1]) / (q2 - q1)
                line = lambda j: h[q2] + s * (j - q2)
                if c[i] > line(i) and c[i - 1] <= line(i - 1):
                    sigs.append(dict(i=i, typ="B", side=1, trig=h[i], sl=l[i - 3:i + 1].min() - 0.2 * a))
        # ---------- C ----------
        if highs:
            R = h[highs[-1]]
            if c[i] > R and c[i - 1] <= R: brk_up = (R, i + 32)
        if lows:
            S = l[lows[-1]]
            if c[i] < S and c[i - 1] >= S: brk_dn = (S, i + 32)
        if brk_up:
            R, exp = brk_up
            if i > exp or c[i] < R - 0.5 * a: brk_up = None
            elif l[i] <= R + 0.1 * a and c[i] > R and not (c[i - 1] <= R):
                sigs.append(dict(i=i, typ="C", side=1, trig=h[i], sl=l[i] - 0.2 * a)); brk_up = None
        if brk_dn:
            S, exp = brk_dn
            if i > exp or c[i] > S + 0.5 * a: brk_dn = None
            elif h[i] >= S - 0.1 * a and c[i] < S and not (c[i - 1] >= S):
                sigs.append(dict(i=i, typ="C", side=-1, trig=l[i], sl=h[i] + 0.2 * a)); brk_dn = None
    return sigs


def simulate(df, sigs, rsi, vwap, filt):
    o, h, l, c = df.o.values, df.h.values, df.l.values, df.c.values
    n = len(df); trades = []; busy = {"A": -1, "B": -1, "C": -1}
    for s in sigs:
        i, side, typ = s["i"], s["side"], s["typ"]
        if i <= busy[typ]: continue
        if "vwap" in filt and (c[i] - vwap[i]) * side <= 0: continue
        if "rsi" in filt and ((side == 1 and rsi[i] > 70) or (side == -1 and rsi[i] < 30)): continue
        j = i + 1
        if j >= n: continue
        hit = h[j] > s["trig"] if side == 1 else l[j] < s["trig"]
        if not hit: continue
        e = max(s["trig"], o[j]) if side == 1 else min(s["trig"], o[j])
        risk = (e - s["sl"]) * side
        if risk <= 0 or not (0.0015 <= risk / e <= 0.03): continue
        tp = e + side * RR * risk; sl = s["sl"]; r = None; k = j
        # 진입 봉 자체는 진입 뒤 경로를 모르므로 다음 봉부터 판정 (진입 봉에서 손절가 닿았으면 손절)
        if (side == 1 and l[j] <= sl) or (side == -1 and h[j] >= sl): r, k = -1.0, j
        else:
            for k in range(j + 1, min(j + HOLD, n)):
                hs = h[k] >= sl if side == -1 else l[k] <= sl
                ht = h[k] >= tp if side == 1 else l[k] <= tp
                if hs: r = -1.0; break
                if ht: r = RR; break
            if r is None: r = (c[k] - e) * side / risk
        r -= COST * e / risk
        trades.append(dict(t=df.t[i], typ=typ, side=side, e=e, risk_pct=risk / e, r=r))
        busy[typ] = k
    return pd.DataFrame(trades)


def random_bench(df, tr, rng, reps=300):
    """같은 개수·방향 비율·손절 폭 분포로 무작위 진입"""
    if len(tr) == 0: return np.nan, np.nan
    o, h, l, c = df.o.values, df.h.values, df.l.values, df.c.values
    n = len(df); evs = []
    lo_i = df.index[df.t >= tr.t.min()][0]; hi_i = df.index[df.t <= tr.t.max()][-1]
    for _ in range(reps):
        rs = []
        for _, t in tr.iterrows():
            j = rng.integers(lo_i, min(hi_i, n - HOLD - 1)); side = t.side; e = o[j]; risk = t.risk_pct * e
            sl = e - side * risk; tp = e + side * RR * risk; r = None
            for k in range(j, j + HOLD):
                if (side == 1 and l[k] <= sl) or (side == -1 and h[k] >= sl): r = -1.0; break
                if (side == 1 and h[k] >= tp) or (side == -1 and l[k] <= tp): r = RR; break
            if r is None: r = (c[k] - e) * side / risk
            rs.append(r - COST / t.risk_pct)
        evs.append(np.mean(rs))
    return float(np.mean(evs)), float(np.percentile(evs, 95))


def summ(tr):
    if len(tr) == 0: return dict(n=0)
    w = (tr.r > 0).mean(); ev = tr.r.mean(); eq = tr.r.cumsum(); mdd = (eq - eq.cummax()).min()
    return dict(n=len(tr), 승률=round(w * 100, 1), 평균R=round(ev, 3), 합계R=round(tr.r.sum(), 1), R_MDD=round(mdd, 1),
                하루거래=round(len(tr) / ((tr.t.max() - tr.t.min()).days + 1), 2), 손절폭중앙=round(tr.risk_pct.median() * 100, 2))


if __name__ == "__main__":
    IV = os.environ.get("IV", "15m"); df = klines(interval=IV)
    atr, rsi, vwap, ph, pl = indicators(df)
    sigs = signals(df, atr, rsi, vwap, ph, pl)
    mid = df.t.min() + (df.t.max() - df.t.min()) / 2
    out = {"기간": f"{df.t.min():%Y-%m-%d} ~ {df.t.max():%Y-%m-%d}", "봉수": len(df), "결과": {}}
    rng = np.random.default_rng(3)
    best = {}
    for typ in ["A", "B", "C"]:
        out["결과"][typ] = {}
        for filt in ["none", "vwap", "rsi", "vwap+rsi"]:
            tr = simulate(df, [s for s in sigs if s["typ"] == typ], rsi, vwap, filt)
            y1, y2 = (tr[tr.t < mid], tr[tr.t >= mid]) if len(tr) else (tr, tr)
            out["결과"][typ][filt] = {"전체": summ(tr), "1년차": summ(y1), "2년차": summ(y2)}
        # 1년차 평균R로 필터 고르기
        f_best = max(out["결과"][typ], key=lambda f: out["결과"][typ][f]["1년차"].get("평균R", -9) if out["결과"][typ][f]["1년차"].get("n", 0) >= 20 else -9)
        best[typ] = f_best
        tr = simulate(df, [s for s in sigs if s["typ"] == typ], rsi, vwap, f_best)
        y2 = tr[tr.t >= mid]
        m, p95 = random_bench(df, y2, rng)
        out["결과"][typ]["선택"] = {"필터": f_best, "2년차": summ(y2), "무작위 평균R": round(m, 3), "무작위 상위5%": round(p95, 3)}
        tr.to_csv(os.path.join(HERE, f"trades_{typ}_{IV}.csv"), index=False)
    json.dump(out, open(os.path.join(HERE, f"result_{IV}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    for typ in "ABC":
        print("=== ", typ)
        for f, v in out["결과"][typ].items():
            print(f, v)
