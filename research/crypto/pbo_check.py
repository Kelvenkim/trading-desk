"""12/5: 오늘 고른 값(1배 추적 손절 10% + 30일 추세 5%, 10배 재진입 절반 + 30일 추세 5%)이 '여러 개 중 운 좋게 고른 것'인지
   백테스트 과적합 확률(PBO, Bailey·López de Prado CSCV)로 확인. 라이브러리: esvhd/pypbo (소스 그대로 불러씀)
   후보 묶음 = 우리가 실제로 고를 때 볼 수 있었던 값들 전부. 일별 수익률 행렬로 16조각 교차 검증."""
import sys, io, contextlib, importlib.util, itertools, numpy as np, pandas as pd
sys.path.insert(0, "/home/claude/scratch/ext/pypbo")
pb = importlib.import_module("pypbo.pbo")
spec = importlib.util.spec_from_file_location("rr", "research/crypto/reentry_rule.py")
with contextlib.redirect_stdout(io.StringIO()):
    rr = importlib.util.module_from_spec(spec); spec.loader.exec_module(rr)
sharpe = lambda x: np.nanmean(x, axis=0) / np.nanstd(x, axis=0) * np.sqrt(365)
class R: pass
def cscv(X, S):
    """pypbo.pbo와 같은 계산(CSCV), 조합마다 순위만 남겨 메모리 절약. logit = ln(w/(1-w)), w = 고른 것의 남은 절반 순위/(N+1)"""
    import scipy.special as sp, scipy.stats as st
    ch = np.array_split(np.arange(len(X)), S); N = X.shape[1]; lg = []; oos = []
    seg = [(X[c].sum(0), (X[c] ** 2).sum(0), len(c)) for c in ch]       # 조각별 합으로 샤프 빠르게
    def shp(ids):
        s1 = sum(seg[i][0] for i in ids); s2 = sum(seg[i][1] for i in ids); n = sum(seg[i][2] for i in ids)
        m = s1 / n; return m / np.sqrt(s2 / n - m * m) * np.sqrt(365)
    for comb in itertools.combinations(range(S), S // 2):
        rest = [i for i in range(S) if i not in comb]
        a, b = shp(comb), shp(rest); k = int(np.argmax(a))
        w = st.rankdata(b)[k] / (N + 1); lg.append(sp.logit(w)); oos.append(b[k])
    r = R(); r.pbo = float(np.mean(np.array(lg) <= 0)); r.prob_oos_loss = float(np.mean(np.array(oos) < 0)); return r
def fam(kind):
    cols = {}
    if kind == "1x":
        for T, w in itertools.product((None, 0.07, 0.10, 0.12, 0.15, 0.20, 0.25), (None, 0.03, 0.05, 0.08, 0.10)):
            if T is None and w is not None: continue
            curves = [rr.one(s, "2018-01-01", T or 9.9, False, False, "C" if w else "A", w or 0) for s in ("BTC-USD", "ETH-USD")]
            eq = (curves[0] + curves[1].reindex(curves[0].index).ffill()) / 2
            cols[f"추적{T or '없음'}·약함{w or '없음'}"] = eq.pct_change()
        pick = "추적0.1·약함0.05"
    else:
        for T, h, w in itertools.product((0.05, 0.07, 0.10), (False, True), (None, 0.03, 0.05, 0.08, 0.10)):
            eq = rr.one("BTC-USD", "2018-01-01", T, True, h, "C" if w else "A", w or 0)
            cols[f"추적{T}·절반{int(h)}·약함{w or '없음'}"] = eq.pct_change()
        pick = "추적0.07·절반1·약함0.05"
    M = pd.DataFrame(cols).dropna()
    return M, pick
OUT = []
P = lambda *a: OUT.append(" ".join(map(str, a)))
for kind in ("1x", "10x"):
    M, pick = fam(kind)
    r = cscv(M.values, 16)
    full = pd.Series(sharpe(M.values), index=M.columns).sort_values(ascending=False)
    half = len(M) // 2
    a = pd.Series(sharpe(M.values[:half]), index=M.columns).rank(ascending=False)
    b = pd.Series(sharpe(M.values[half:]), index=M.columns).rank(ascending=False)
    P(f"\n## {kind}: 후보 {M.shape[1]}개 · {len(M)}일")
    P(f"- 과적합 확률(PBO): **{r.pbo:.0%}** (50% 근처면 '고른 게 운', 낮을수록 고르는 방법이 믿을 만함)")
    P(f"- 고른 것이 다른 기간에서 손해일 확률: {r.prob_oos_loss:.0%}")
    P(f"- 우리가 고른 '{pick}': 전체 샤프 {full[pick]:.2f} (후보 중 {list(full.index).index(pick) + 1}등/{len(full)}) · 앞 절반 {int(a[pick])}등 · 뒤 절반 {int(b[pick])}등")
    P("- 전체 상위 5:", ", ".join(f"{k} {v:.2f}" for k, v in full.head(5).items()))
    P("- 지금 공식 이전(기준):", f"{full[[c for c in full.index if '없음' in c and ('추적없음' in c or '절반0·약함없음' in c)][0]]:.2f}" if kind == "1x" else f"{full['추적0.07·절반0·약함없음']:.2f}")
open("research/crypto/pbo_result.md", "w").write("\\n".join(OUT) + "\\n"); sys.stderr.write("\\n".join(OUT) + "\\n")
