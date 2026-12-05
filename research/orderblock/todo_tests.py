"""12/5 오더블록 '지금 해야 할 것' ①~④ — 2년 1시간봉 BTC·ETH·SOL, 지금 공식(유동성 흡수 필수)을 기준으로
 ① 큰 추세 같은 방향(1시간 EMA1200≈50일선, coach.common의 htf)만
 ② 형 가설 1 FVG 메우기: OB 아래(롱)·위(숏)에 아직 안 메워진 같은 방향 FVG가 있으면 그 OB는 '유동성 목표'일 뿐 →
    (a) 그런 OB를 피하면? (b) 그 FVG(두 번째 존) 위끝에서 진입, 손절 FVG 아래끝이면?
 ③ 형 가설 2 유동성 위 OB: OB 손절 바로 아래(1 ATR 안)에 아직 안 쓸린 스윙 저점(롱)·고점(숏)이 있으면 피하면?
 ④ 공개 라이브러리 smart-money-concepts도 같은 방향 OB로 본 자리(±5봉, 가격 겹침)만
 평가: 거래 수·하루 거래·평균 R·승률·앞/뒤 1년·코인별·비용 2배·계좌 기준(R합 ÷ 최대 낙폭R)"""
import sys, io, contextlib, numpy as np, pandas as pd
sys.path.insert(0, "scripts")
import coach as C
with contextlib.redirect_stdout(io.StringIO()):
    from smartmoneyconcepts import smc
FEE = C.FEE
D = {s: C.bars(s) for s in C.SYMS}

def sim_one(d, s, e, st, i, j0, hold=72, W=48, opp=None):
    """coach.ob와 같은 진입 대기·청산(파동 고점 절반 + 본전, 반대 OB 정리). j0부터 W봉 안에 e에 닿으면 진입"""
    o, h, l, c = (d[k].values for k in ("open", "high", "low", "close")); N = len(c)
    j = None; wave = h[i] if s > 0 else l[i]
    for k in range(j0, min(N, j0 + W)):
        if (s > 0 and l[k] <= e) or (s < 0 and h[k] >= e): j = k; break
        wave = max(wave, h[k]) if s > 0 else min(wave, l[k])
        if (s > 0 and c[k] < st) or (s < 0 and c[k] > st): return None
    if j is None: return None
    risk = abs(e - st); fill = min(o[j], e) if s > 0 else max(o[j], e); legs = []; rem = 1.0; be = False; stop = st
    for k in range(j, min(N, j + hold)):
        hit = (l[k] <= stop) if s > 0 else (h[k] >= stop)
        if hit:
            legs.append((rem, (min(o[k], stop) if s > 0 else max(o[k], stop)) if k > j else stop)); rem = 0; break
        if not be and ((s > 0 and h[k] >= wave) or (s < 0 and l[k] <= wave)):
            legs.append((0.5, wave)); rem = 0.5; be = True; stop = fill; continue
        if k > j and be and opp is not None and (-s) in opp.get(k, ()):
            legs.append((rem, c[k])); rem = 0; break
    if rem > 0: k = min(N - 1, j + hold - 1); legs.append((rem, c[k]))
    net = sum(w * s * (px / fill - 1) for w, px in legs) - 2 * FEE
    return dict(t=d.index[j], r=net / (risk / e), risk=risk / e, end=k)

rows = []
for sym, d in D.items():
    F = C.common(d); A = F["A"]
    o, h, l, c, v = (d[k].values for k in ("open", "high", "low", "close", "volume")); N = len(c)
    T = C.ob(d, F)                                         # 지금 공식 그대로 (기준)
    # coach.ob는 OB 형성 봉 i를 안 돌려주므로 같은 규칙으로 OB 목록을 다시 만듦
    obs = []; L = 20; body = np.abs(c - o); rng = h - l; bull = c > o; bear = c < o
    for i in range(L + 3, N - 2):
        for side in (1, -1):
            up, dn = (bull, bear) if side > 0 else (bear, bull)
            if not (up[i] and dn[i - 1]): continue
            k = 3 if up[i - 2] else 2; idx = range(i - k + 1, i + 1); first = i - 1
            disp = c[i] > h[first] if side > 0 else c[i] < l[first]
            if side > 0: st = min(l[q] for q in idx); e = h[first]; sweep = st < l[i - k + 1 - L:i - k + 1].min()
            else: st = max(h[q] for q in idx); e = l[first]; sweep = st > h[i - k + 1 - L:i - k + 1].max()
            if abs(e - st) < 0.05 * A[i]: continue
            obs.append(dict(i=i, side=side, e=e, st=st, sweep=sweep, disp=disp))
    opp = {}
    for b in obs:
        if b["disp"]: opp.setdefault(b["i"], set()).add(b["side"])
    # 라이브러리 OB
    dd = d.copy()
    with contextlib.redirect_stdout(io.StringIO()):
        sw = smc.swing_highs_lows(dd, swing_length=10); lib = smc.ob(dd, sw)
    lobs = lib.OB.values; lbt = lib.Top.values; lbb = lib.Bottom.values
    # 스윙 저·고점(5-5)
    piv_lo = np.array([i >= 5 and i + 5 < N and l[i] == l[i - 5:i + 6].min() for i in range(N)])
    piv_hi = np.array([i >= 5 and i + 5 < N and h[i] == h[i - 5:i + 6].max() for i in range(N)])
    busy = -1
    for b in obs:
        i, s, e, st = b["i"], b["side"], b["e"], b["st"]
        if i <= busy or not b["sweep"]: continue
        R0 = sim_one(d, s, e, st, i, i + 1, opp=opp)
        if R0 is None: continue
        busy = R0["end"]
        lo, hi = sorted([e, st])
        # ② 아래쪽 안 메워진 같은 방향 FVG (48봉 안에서 생김, OB보다 깊은 곳)
        fz = None
        for q in range(max(2, i - 48), i - 1):
            if s > 0 and l[q + 1] > h[q - 1]:
                top, bot = l[q + 1], h[q - 1]
                if top < st and l[q + 2:i + 1].min() > bot: fz = (top, bot)
            if s < 0 and h[q + 1] < l[q - 1]:
                bot, top = h[q + 1], l[q - 1]
                if bot > st and h[q + 2:i + 1].max() < top: fz = (bot, top)
        alt = None
        if fz is not None:
            e2, st2 = fz[0], fz[1] - s * 0.1 * A[i]        # 두 번째 존: FVG 위끝(숏은 아래끝) 진입, 반대 끝 + 0.1 ATR 손절
            alt = sim_one(d, s, e2, st2, i, i + 1, W=96, opp=opp)
        # ③ 손절 바로 아래(1 ATR 안) 안 쓸린 스윙 저점(롱)
        liq = False
        for q in range(max(5, i - 100), i - 20):
            if s > 0 and piv_lo[q] and st - A[i] <= l[q] < st and l[q + 1:i + 1].min() > l[q]: liq = True; break
            if s < 0 and piv_hi[q] and st < h[q] <= st + A[i] and h[q + 1:i + 1].max() < h[q]: liq = True; break
        # ④ 라이브러리 OB 일치
        libm = any(lobs[q] == s and lbb[q] <= hi and lbt[q] >= lo for q in range(max(0, i - 5), min(N, i + 6)))
        rows.append(dict(sym=sym[:3], t=R0["t"], r=R0["r"], risk=R0["risk"], htf=F["htf"][i] == s, fvg2=fz is not None, side=s, i=i, lo=lo, hi=hi,
                         alt_r=alt["r"] if alt else np.nan, liq=liq, lib=libm))
X = pd.DataFrame(rows); X.to_pickle("/home/claude/scratch/ob_todo.pkl")
days = (X.t.max() - X.t.min()).days; mid = X.t.min() + (X.t.max() - X.t.min()) / 2
def S(g, nm):
    if len(g) < 5: return f"| {nm} | {len(g)} | — | — | — | — | — | — |"
    a, b = g[g.t < mid].r.mean(), g[g.t >= mid].r.mean()
    eq = g.sort_values("t").r.cumsum(); dd = (eq - eq.cummax()).min()
    coins = " ".join(f"{k}{v:+.2f}" for k, v in g.groupby("sym").r.mean().items())
    return f"| {nm} | {len(g)} ({len(g) / days:.1f}/일) | **{g.r.mean():+.2f}** · {(g.r > 0).mean():.0%} | {a:+.2f} / {b:+.2f} | {coins} | {(g.r - 0.001 / g.risk).mean():+.2f} | {g.r.sum() / max(1e-9, -dd):.2f} |"
H = "| 조건 | 거래 | 평균R · 승률 | 앞 / 뒤 1년 | 코인별 | 비용 2배 | R합÷낙폭 |\n|---|---|---|---|---|---|---|"
out = ["# 오더블록 '지금 해야 할 것' 시험 (2년 1시간봉 BTC·ETH·SOL)", "", H, S(X, "기준: 지금 공식")]
out += ["", "## ① 큰 추세 같은 방향", H, S(X[X.htf], "큰 추세 같은 방향만"), S(X[~X.htf], "(반대)")]
out += ["", "## ② 형 가설 1 — 아래(위)에 안 메워진 FVG가 있는 OB", H, S(X[X.fvg2], "FVG 남은 OB (첫 존)"), S(X[~X.fvg2], "FVG 없는 OB"),
        S(X[X.fvg2].dropna(subset=["alt_r"]).assign(r=lambda z: z.alt_r), "두 번째 존(FVG)에서 진입"),
        S(X[~X.fvg2 | X.alt_r.notna()].assign(r=lambda z: np.where(z.fvg2, z.alt_r, z.r)), "FVG 있으면 두 번째 존으로 바꾼 전체")]
out += ["", "## ③ 형 가설 2 — 손절 바로 아래 안 쓸린 유동성", H, S(X[X.liq], "유동성 위 OB"), S(X[~X.liq], "유동성 위 아님 (가설대로면 이게 나아야)")]
out += ["", "## ④ 공개 라이브러리도 OB로 봄", H, S(X[X.lib], "라이브러리 일치"), S(X[~X.lib], "불일치")]
out += ["", "## 조합", H, S(X[X.htf & ~X.liq], "① + ③"), S(X[X.htf & X.lib], "① + ④")]
txt = "\n".join(out); print(txt); open("research/orderblock/todo_result.md", "w").write(txt + "\n")
