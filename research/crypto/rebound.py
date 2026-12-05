"""12/5 형 요청: 50일선 공식의 '반등 구간 반납' 줄이기 시험
 1) 1배 계좌(BTC·ETH 반반, 50일선 위 롱·아래 숏)에 추적 손절 T% 추가 — 손절 뒤 다음 일봉 종가에 신호가 같으면 바로 재진입(쉬지 않음)
 2) 10배 계좌(BTC, 노출 min(5, 1.2/20일 변동성), 추적 손절 7%, 계좌 고점 −15%면 노출 절반)에서
    추적 손절 뒤 재진입은 크기 절반 → 직전 최저점(숏)/최고점(롱)을 새로 깨면 원래 크기로
 일봉 고저가로 손절 확인(시가가 손절가 밖이면 시가 체결). 비용: 매매 한쪽 0.15%×노출, 펀딩 하루 0.03%×노출(실계좌 코드와 같음)
"""
import numpy as np, pandas as pd, yfinance as yf, sys
PK = "/home/claude/scratch/coins.pkl"
try: D = pd.read_pickle(PK)
except Exception:
    D = {s: yf.Ticker(s).history(start="2017-06-01").dropna()[["Open", "High", "Low", "Close"]] for s in ("BTC-USD", "ETH-USD")}
    pd.to_pickle(D, PK)
COST, FUND = 0.0015, 0.0003

def one(sym, start, trail=None, lev=False, half=False):
    d = D[sym]; o, h, l, c = (d[k].values for k in ("Open", "High", "Low", "Close")); idx = d.index
    m50 = pd.Series(c).rolling(50).mean().values
    vol = pd.Series(c).pct_change().rolling(20).std().values * np.sqrt(365)
    i0 = np.searchsorted(idx, pd.Timestamp(start, tz=idx.tz))
    eq, peak = 1.0, 1.0; pos = 0; E = 0; ext = None; curve = []; stops = 0; reduced = False; old_ext = None
    def target(i):
        e = min(5, 1.2 / vol[i]) if lev else 1.0
        if lev and eq < peak * 0.85: e *= 0.5
        return e
    for i in range(i0, len(c)):
        if pos:
            r = 0.0; hit = False
            if trail:
                stop = ext * (1 - pos * trail)
                if pos > 0 and l[i] <= stop: hit, px = True, min(o[i], stop)
                elif pos < 0 and h[i] >= stop: hit, px = True, max(o[i], stop)
            if not hit: px = c[i]
            eq *= 1 + pos * E * (px / c[i - 1] - 1) - E * FUND
            if hit:
                eq *= 1 - E * COST; stops += 1; old_ext = ext; pos = 0
                peak = max(peak, eq); curve.append(eq); continue
            ext = max(ext, h[i]) if pos > 0 else min(ext, l[i])
            if half and reduced and ((pos < 0 and l[i] < old_ext) or (pos > 0 and h[i] > old_ext)):   # 새 저점/고점 → 원래 크기
                newE = target(i); eq *= 1 - abs(newE - E) * COST; E = newE; reduced = False
        want = 1 if c[i] > m50[i] else -1
        if pos and want != pos:
            eq *= 1 - E * COST; pos = 0; old_ext = None
        if not pos:
            E = target(i)
            reduced = False
            if half and old_ext is not None and stops and curve and want == (1 if old_ext and False else want):
                pass
            if half and old_ext is not None:     # 직전이 추적 손절로 끝났고 같은 방향 재진입
                E *= 0.5; reduced = True
            pos = want; ext = c[i]; eq *= 1 - E * COST
            if not half: old_ext = None
        elif lev and abs(target(i) * (0.5 if reduced else 1) - E) > 0.25 * E:   # 노출 25% 넘게 벌어지면 조정
            newE = target(i) * (0.5 if reduced else 1); eq *= 1 - abs(newE - E) * COST; E = newE
        peak = max(peak, eq); curve.append(eq)
    return pd.Series(curve, index=idx[i0:i0 + len(curve)]), stops

def stats(s):
    yrs = (s.index[-1] - s.index[0]).days / 365.25
    yr = s.resample("YE").last(); yr = yr.pct_change().fillna(yr.iloc[0] - 1)
    return s.iloc[-1], s.iloc[-1] ** (1 / yrs) - 1, (s / s.cummax() - 1).min(), int((yr < 0).sum()), len(yr)

def giveback(s):
    """큰 하락 뒤 반등 구간 반납: 계좌가 고점에서 얼마나 빠졌나 중 가장 큰 3번 평균"""
    dd = s / s.cummax() - 1
    return dd.nsmallest(1).iloc[0]

out = ["# 50일선 공식 반등 구간 시험 (12/5)\n"]
for start in ("2018-01-01", "2022-01-01", "2024-01-01", "2025-06-01"):
    out.append(f"\n## {start}부터\n\n**1배 (BTC·ETH 반반)**\n| 추적 손절 | 1달러 → | 연 | 최대 낙폭 | 손절 횟수 | 마이너스 해 |\n|---|---|---|---|---|---|")
    for T in (None, 0.07, 0.10, 0.15, 0.20, 0.25):
        sb, nb = one("BTC-USD", start, T); se, ne = one("ETH-USD", start, T)
        s = (sb + se.reindex(sb.index).ffill()) / 2
        f, cg, mdd, neg, ny = stats(s)
        out.append(f"| {'없음 (지금)' if T is None else f'{T:.0%}'} | {f:.2f} | {cg:+.0%} | {mdd:.0%} | {nb+ne} | {neg}/{ny} |")
    out.append(f"\n**10배 (BTC)**\n| 재진입 | 1달러 → | 연 | 최대 낙폭 | 추적 손절 횟수 | 마이너스 해 |\n|---|---|---|---|---|---|")
    for half, nm in ((False, "원래 크기 (지금)"), (True, "절반 → 새 저점이면 원래")):
        s, n = one("BTC-USD", start, 0.07, lev=True, half=half)
        f, cg, mdd, neg, ny = stats(s)
        out.append(f"| {nm} | {f:.2f} | {cg:+.0%} | {mdd:.0%} | {n} | {neg}/{ny} |")
txt = "\n".join(out); print(txt); open("research/crypto/rebound_result.md", "w").write(txt + "\n")
