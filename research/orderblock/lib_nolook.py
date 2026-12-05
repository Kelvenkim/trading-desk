"""④ 다시 (미래 정보 없이): 각 매매마다 '진입 직전 봉까지' 최근 400봉만 라이브러리에 넣어 같은 방향 OB가 우리 OB와
   겹치게(±5봉, 가격대) 이미 잡혔는지 확인. 라이브러리 스윙은 앞뒤 10봉을 보고 정하므로, 전체 자료로 돌리면
   진입 뒤에야 알 수 있는 OB가 섞임 → 그게 +0.67R의 일부였는지 확인"""
import sys, io, contextlib, numpy as np, pandas as pd
sys.path.insert(0, "scripts"); import coach as C
with contextlib.redirect_stdout(io.StringIO()):
    from smartmoneyconcepts import smc
X = pd.read_pickle("/home/claude/scratch/ob_todo.pkl")
D = {s[:3]: C.bars(s) for s in C.SYMS}
out = []
for _, r in X.iterrows():
    d = D[r.sym]; j = d.index.searchsorted(r.t)             # 진입 봉
    a = max(0, j - 400); x = d.iloc[a:j]                       # 진입 직전까지
    with contextlib.redirect_stdout(io.StringIO()):
        sw = smc.swing_highs_lows(x, swing_length=10); ob = smc.ob(x, sw)
    i = r.i - a; v = ob.OB.values; tp = ob.Top.values; bt = ob.Bottom.values
    m = any(v[q] == r.side and bt[q] <= r.hi and tp[q] >= r.lo for q in range(max(0, i - 5), min(len(x), i + 6)))
    out.append(m)
X["lib_live"] = out
mid = X.t.min() + (X.t.max() - X.t.min()) / 2
def S(g, nm):
    if len(g) < 5: return f"| {nm} | {len(g)} | — | — | — |"
    return f"| {nm} | {len(g)} | **{g.r.mean():+.2f}** · {(g.r > 0).mean():.0%} | {g[g.t < mid].r.mean():+.2f} / {g[g.t >= mid].r.mean():+.2f} | " + " ".join(f"{k}{v:+.2f}" for k, v in g.groupby('sym').r.mean().items()) + " |"
txt = "\n".join(["## ④ 다시 — 미래 정보 없이 (진입 직전까지 자료만)", "| 조건 | 거래 | 평균R · 승률 | 앞 / 뒤 1년 | 코인별 |", "|---|---|---|---|---|",
                 S(X[X.lib], "전체 자료로 본 일치 (아까 결과)"), S(X[X.lib_live], "진입 직전까지 자료로 본 일치"), S(X[~X.lib_live], "불일치"),
                 S(X[X.lib & ~X.lib_live], "아까 일치였지만 진입 땐 몰랐던 것")])
print(txt); open("research/orderblock/todo_result.md", "a").write("\n" + txt + "\n")
