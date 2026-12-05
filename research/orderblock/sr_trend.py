"""12/5 형 질문: 오더블록 + 지지선 + 추세선을 같이 쓰면?  (2년 1시간봉 BTC·ETH·SOL, 지금 공식 3,897번 — todo_tests.py 결과에 붙임)
 미래 정보 없음: 스윙 저·고점(좌우 5봉)은 오른쪽 5봉이 OB 형성 전에 끝난 것만 씀.
 ① 지지선(롱)/저항선(숏) 겹침: OB 구간(±0.25 ATR) 안에, 20~300봉 전 스윙 저점·고점 가격대가 2번 이상(0.5 ATR 안에 모임) 있음
    (예전 고점이 지지로 바뀌는 '역할 전환'도 포함)
 ② 추세선 겹침: 롱은 최근 스윙 저점 2개(뒤가 더 높음)를 이은 상승 추세선, 숏은 스윙 고점 2개(뒤가 더 낮음)를 이은 하락 추세선을
    OB 봉까지 늘렸을 때 OB 구간(±0.25 ATR) 안을 지남"""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "scripts"); import coach as C
X = pd.read_pickle("/home/claude/scratch/ob_todo.pkl")
D = {s[:3]: C.bars(s) for s in C.SYMS}
sr, tl = [], []
for sym, d in D.items():
    h, l = d.high.values, d.low.values; A = C.atr(d); N = len(h)
    plo = [q for q in range(5, N - 5) if l[q] == l[q - 5:q + 6].min()]
    phi = [q for q in range(5, N - 5) if h[q] == h[q - 5:q + 6].max()]
    for idx, r in X[X.sym == sym].iterrows():
        i, s, lo, hi = int(r.i), r.side, r.lo, r.hi; a = A[i]; pad = 0.25 * a
        lv = [l[q] for q in plo if i - 300 <= q <= i - 20 and q + 5 < i] + [h[q] for q in phi if i - 300 <= q <= i - 20 and q + 5 < i]
        inside = [x for x in lv if lo - pad <= x <= hi + pad]
        ok = any(sum(abs(y - x) <= 0.5 * a for y in lv) >= 2 for x in inside)
        sr.append((idx, ok))
        piv = [q for q in (plo if s > 0 else phi) if q + 5 < i and q >= i - 300]
        t_ok = False
        if len(piv) >= 2:
            q1, q2 = piv[-2], piv[-1]; y1, y2 = (l[q1], l[q2]) if s > 0 else (h[q1], h[q2])
            if (s > 0 and y2 > y1) or (s < 0 and y2 < y1):
                yi = y1 + (y2 - y1) * (i - q1) / (q2 - q1)
                t_ok = lo - pad <= yi <= hi + pad
        tl.append((idx, t_ok))
X["sr"] = pd.Series(dict(sr)); X["tl"] = pd.Series(dict(tl))
mid = X.t.min() + (X.t.max() - X.t.min()) / 2
def S(g, nm):
    if len(g) < 5: return f"| {nm} | {len(g)} | — | — | — | — |"
    return (f"| {nm} | {len(g)} | **{g.r.mean():+.2f}** · {(g.r > 0).mean():.0%} | {g[g.t < mid].r.mean():+.2f} / {g[g.t >= mid].r.mean():+.2f} | "
            + " ".join(f"{k}{v:+.2f}" for k, v in g.groupby('sym').r.mean().items()) + f" | {(g.r - 0.001 / g.risk).mean():+.2f} |")
H = "| 조건 | 거래 | 평균R · 승률 | 앞 / 뒤 1년 | 코인별 | 비용 2배 |\n|---|---|---|---|---|---|"
txt = "\n".join(["# 오더블록 + 지지선 + 추세선 (2년 1시간봉 BTC·ETH·SOL)", H, S(X, "기준: 지금 공식"),
                 S(X[X.sr], "① 지지·저항선 겹침"), S(X[~X.sr], "   안 겹침"),
                 S(X[X.tl], "② 추세선 겹침"), S(X[~X.tl], "   안 겹침"),
                 S(X[X.sr & X.tl], "①+② 둘 다"), S(X[X.sr & X.tl & X.htf], "①+② + 큰 추세 같은 방향")])
print(txt); open("research/orderblock/sr_trend_result.md", "w").write(txt + "\n")
