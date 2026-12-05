"""reentry.py에서 찾은 공통점 시험: 추적 손절 뒤 재진입할 때 '최근 30일 추세 방향 수익(ret30)'이 5% 미만이면(추세 힘 빠짐)
   A 지금(12/5): 재진입 절반(10배) / 그대로(1배)
   B 약하면 1/4 크기
   C 약하면 재진입 안 하고 매일 다시 봄 — ret30이 5% 이상 되거나 신호가 바뀌면 그때 진입
비용·체결은 rebound.py와 같음"""
import numpy as np, pandas as pd
D = pd.read_pickle("/home/claude/scratch/coins.pkl"); COST, FUND = 0.0015, 0.0003
def one(sym, start, trail, lev, half, weak, thr=0.05):
    d = D[sym]; o, h, l, c = (d[k].values for k in ("Open", "High", "Low", "Close")); idx = d.index
    m50 = pd.Series(c).rolling(50).mean().values; vol = pd.Series(c).pct_change().rolling(20).std().values * np.sqrt(365)
    i0 = np.searchsorted(idx, pd.Timestamp(start, tz=idx.tz))
    eq = peak = 1.0; pos = 0; E = 0; ext = None; curve = []; reduced = False; old_ext = None; after_stop = False; nre = nweak = 0
    tgt = lambda i: (min(5, 1.2 / vol[i]) * (0.5 if eq < peak * 0.85 else 1)) if lev else 1.0
    for i in range(i0, len(c)):
        if pos:
            stop = ext * (1 - pos * trail); hit = (pos > 0 and l[i] <= stop) or (pos < 0 and h[i] >= stop)
            px = (min(o[i], stop) if pos > 0 else max(o[i], stop)) if hit else c[i]
            eq *= 1 + pos * E * (px / c[i - 1] - 1) - (E * FUND if lev or pos < 0 else 0)
            if hit:
                eq *= 1 - E * COST; old_ext = ext; pos = 0; after_stop = True
            else:
                ext = max(ext, h[i]) if pos > 0 else min(ext, l[i])
                if reduced and ((pos < 0 and l[i] < old_ext) or (pos > 0 and h[i] > old_ext)):
                    nE = tgt(i); eq *= 1 - abs(nE - E) * COST; E = nE; reduced = False
        want = 1 if c[i] > m50[i] else -1
        if pos and want != pos:
            eq *= 1 - E * COST; pos = 0; after_stop = False
        if not pos:
            if after_stop and want != (1 if old_ext and False else want): pass
            same = after_stop
            r30 = want * (c[i] / c[i - 30] - 1)
            k = 1.0
            if same:
                nre += 1
                if half: k = 0.5
                if r30 < thr:
                    nweak += 1
                    if weak == "B": k = 0.25
                    if weak == "C":
                        peak = max(peak, eq); curve.append(eq); continue
            E = tgt(i) * k; reduced = same and k < 1; pos = want; ext = c[i]; eq *= 1 - E * COST; after_stop = False
        elif lev and abs(tgt(i) * (0.5 if reduced else 1) - E) > 0.25 * E:
            nE = tgt(i) * (0.5 if reduced else 1); eq *= 1 - abs(nE - E) * COST; E = nE
        peak = max(peak, eq); curve.append(eq)
    return pd.Series(curve, index=idx[i0:i0 + len(curve)])
def st(s):
    y = (s.index[-1] - s.index[0]).days / 365.25; return f"{s.iloc[-1] ** (1 / y) - 1:+.0%} / {(s / s.cummax() - 1).min():.0%}"
print("| 시작 | 계좌 | A 지금 | B 약하면 1/4 | C 약하면 기다림 |\n|---|---|---|---|---|")
for start in ("2018-01-01", "2022-01-01", "2024-01-01", "2025-06-01"):
    r = [st(one("BTC-USD", start, 0.07, True, True, w)) for w in ("A", "B", "C")]
    print(f"| {start[:7]} | 10배 BTC | " + " | ".join(r) + " |")
    r = []
    for w in ("A", "B", "C"):
        sb = one("BTC-USD", start, 0.10, False, False, w); se = one("ETH-USD", start, 0.10, False, False, w)
        r.append(st((sb + se.reindex(sb.index).ffill()) / 2))
    print(f"| {start[:7]} | 1배 BTC·ETH | " + " | ".join(r) + " |")
