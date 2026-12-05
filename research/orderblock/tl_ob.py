"""12/5 형 가설 (차트 x.PNG): 추세선 + OB + FVG
 A. 추세선이 하락이면(최근 스윙 고점 2개, 뒤가 더 낮음, 가격이 선 아래) 하락 OB는 추세와 같은 방향 → 더 근거 있는 OB (상승 추세선 + 상승 OB도 같이)
 B. 하락 추세선 중에 상승 OB가 생기고 그 OB가 추세선에 걸쳐 있으면(OB 구간 ±0.25 ATR 안을 선이 지나거나, OB 마지막 봉이 선 위로 마감) → 추세 전환 근거
 + FVG: OB 바로 뒤 같은 방향 FVG가 생긴 경우만 따로
 미래 정보 없음: 스윙(좌우 5봉)은 OB 형성 전에 확정된 것만. 2년 1시간봉 BTC·ETH·SOL. 진입·청산은 지금 공식과 같음(OB 위끝 지정가, 꼬리 끝 손절, 파동 고점 절반+본전)
 OB 묶음 두 개: ① 지금 공식(유동성 흡수 필수) ② 필터 없는 모든 2·3캔들 OB"""
import sys, io, contextlib, numpy as np, pandas as pd
sys.path.insert(0, "scripts"); import coach as C
FEE = C.FEE
def sim(d, s, e, st, i, opp, W=48, hold=72):
    o, h, l, c = (d[k].values for k in ("open", "high", "low", "close")); N = len(c)
    j = None; wave = h[i] if s > 0 else l[i]
    for k in range(i + 1, min(N, i + 1 + W)):
        if (s > 0 and l[k] <= e) or (s < 0 and h[k] >= e): j = k; break
        wave = max(wave, h[k]) if s > 0 else min(wave, l[k])
        if (s > 0 and c[k] < st) or (s < 0 and c[k] > st): return None
    if j is None: return None
    risk = abs(e - st); fill = min(o[j], e) if s > 0 else max(o[j], e); legs = []; rem = 1.0; be = False; stop = st
    for k in range(j, min(N, j + hold)):
        if (l[k] <= stop) if s > 0 else (h[k] >= stop):
            legs.append((rem, (min(o[k], stop) if s > 0 else max(o[k], stop)) if k > j else stop)); rem = 0; break
        if not be and ((s > 0 and h[k] >= wave) or (s < 0 and l[k] <= wave)):
            legs.append((0.5, wave)); rem = 0.5; be = True; stop = fill; continue
        if k > j and be and (-s) in opp.get(k, ()): legs.append((rem, c[k])); rem = 0; break
    if rem > 0: k = min(N - 1, j + hold - 1); legs.append((rem, c[k]))
    net = sum(w * s * (px / fill - 1) for w, px in legs) - 2 * FEE
    return dict(t=d.index[j], r=net / (risk / e), risk=risk / e, end=k)
rows = []
for sym in C.SYMS:
    d = C.bars(sym); A = C.atr(d); o, h, l, c = (d[k].values for k in ("open", "high", "low", "close")); N = len(c)
    body = np.abs(c - o); bull = c > o; bear = c < o; L = 20
    plo = [q for q in range(5, N - 5) if l[q] == l[q - 5:q + 6].min()]; phi = [q for q in range(5, N - 5) if h[q] == h[q - 5:q + 6].max()]
    obs = []
    for i in range(L + 3, N - 2):
        for s in (1, -1):
            up, dn = (bull, bear) if s > 0 else (bear, bull)
            if not (up[i] and dn[i - 1]): continue
            k = 3 if up[i - 2] else 2; idx = range(i - k + 1, i + 1); first = i - 1
            disp = c[i] > h[first] if s > 0 else c[i] < l[first]
            if s > 0: st = min(l[q] for q in idx); e = h[first]; sweep = st < l[i - k + 1 - L:i - k + 1].min(); fvg = l[i + 1] > h[i - 1]
            else: st = max(h[q] for q in idx); e = l[first]; sweep = st > h[i - k + 1 - L:i - k + 1].max(); fvg = h[i + 1] < l[i - 1]
            if abs(e - st) < 0.05 * A[i]: continue
            obs.append(dict(i=i, s=s, e=e, st=st, sweep=sweep, fvg=fvg, disp=disp))
    opp = {}
    for b in obs:
        if b["disp"]: opp.setdefault(b["i"], set()).add(b["s"])
    import bisect
    for need_sweep in (True, False):
        busy = -1
        for b in obs:
            i, s, e, st = b["i"], b["s"], b["e"], b["st"]
            if i <= busy or (need_sweep and not b["sweep"]): continue
            # 추세선: OB 형성 전 확정된 스윙만 (q+5 < i-1 : fvg 확인 봉 i+1 전에도 미래 없음)
            ph = phi[:bisect.bisect_left(phi, i - 6)]; pl = plo[:bisect.bisect_left(plo, i - 6)]
            down = up_ = False; ydn = yup = np.nan
            if len(ph) >= 2:
                q1, q2 = ph[-2], ph[-1]
                if h[q2] < h[q1] and i - q1 <= 300:
                    ydn = h[q1] + (h[q2] - h[q1]) * (i - q1) / (q2 - q1); down = c[i - 2] < ydn   # OB 만들기 전 가격이 선 아래
            if len(pl) >= 2:
                q1, q2 = pl[-2], pl[-1]
                if l[q2] > l[q1] and i - q1 <= 300:
                    yup = l[q1] + (l[q2] - l[q1]) * (i - q1) / (q2 - q1); up_ = c[i - 2] > yup
            if down and up_: trend = 0
            else: trend = -1 if down else (1 if up_ else 0)
            lo, hi = sorted([e, st]); pad = 0.25 * A[i]
            on_line = False
            if s > 0 and down: on_line = (lo - pad <= ydn <= hi + pad) or c[i] > ydn
            if s < 0 and up_: on_line = (lo - pad <= yup <= hi + pad) or c[i] < yup
            if b["fvg"] is None: continue
            R = sim(d, s, e, st, i, opp)
            if R is None: continue
            busy = R["end"]
            rows.append(dict(set="지금 공식" if need_sweep else "모든 OB", sym=sym[:3], t=R["t"], r=R["r"], risk=R["risk"], s=s, trend=trend, on_line=on_line, fvg=b["fvg"]))
X = pd.DataFrame(rows); X.to_pickle("/home/claude/scratch/tl_ob.pkl")
mid = X.t.min() + (X.t.max() - X.t.min()) / 2
def S(g, nm):
    if len(g) < 8: return f"| {nm} | {len(g)} | — | — | — | — |"
    return (f"| {nm} | {len(g)} | **{g.r.mean():+.2f}** · {(g.r > 0).mean():.0%} | {g[g.t < mid].r.mean():+.2f} / {g[g.t >= mid].r.mean():+.2f} | "
            + " ".join(f"{k}{v:+.2f}" for k, v in g.groupby('sym').r.mean().items()) + f" | {(g.r - 0.001 / g.risk).mean():+.2f} |")
H = "| 조건 | 거래 | 평균R · 승률 | 앞 / 뒤 1년 | 코인별 | 비용 2배 |\n|---|---|---|---|---|---|"
out = ["# 추세선 + OB + FVG (형 가설, 2년 1시간봉 BTC·ETH·SOL)"]
for nm, g in X.groupby("set", sort=False):
    al = g[g.s == g.trend]; ag = g[(g.trend != 0) & (g.s != g.trend)]; nt = g[g.trend == 0]
    out += [f"\n## {nm}", H, S(g, "전체"),
            "| **A. 추세선과 같은 방향 OB** | | | | | |",
            S(g[(g.s < 0) & (g.trend < 0)], "하락 추세선 + 하락 OB"), S(g[(g.s > 0) & (g.trend > 0)], "상승 추세선 + 상승 OB"),
            S(al, "같은 방향 합계"), S(ag, "(비교) 추세선 반대 OB"), S(nt, "(비교) 추세선 없음"),
            S(al[al.fvg], "같은 방향 + FVG"),
            "| **B. 추세선 반대 OB가 선에 걸침 (전환)** | | | | | |",
            S(g[(g.s > 0) & (g.trend < 0) & g.on_line], "하락 추세선 + 상승 OB 선에 걸침"), S(g[(g.s > 0) & (g.trend < 0) & ~g.on_line], "(비교) 안 걸침"),
            S(g[(g.s < 0) & (g.trend > 0) & g.on_line], "상승 추세선 + 하락 OB 선에 걸침"),
            S(ag[ag.on_line], "전환 합계 (선에 걸침)"), S(ag[ag.on_line & ag.fvg], "전환 + FVG")]
txt = "\n".join(out); print(txt); open("research/orderblock/tl_ob_result.md", "w").write(txt + "\n")
