"""12/5: 우리 오더블록 매매를 공개 라이브러리 smart-money-concepts(joshyattridge, ★2.3k)의 판별과 맞춰보기
 각 매매(ob_paper 실제 기록)에 대해, 같은 1시간봉에서 라이브러리가
  ① 같은 방향 OB를 우리 OB 근처(±5봉)·겹치는 가격대에서 찾았나
  ② OB 뒤 10봉 안에 같은 방향 BOS/CHoCH(구조 깸)가 있었나 — 책이 말하는 '디스플레이스먼트'
  ③ 진입 시점에 같은 방향 FVG가 아직 안 메워진 채 근처에 있었나
 를 보고, 맞은 매매와 아닌 매매의 R을 비교. 스윙 길이는 5·10·20봉으로 흔들어 봄."""
import io, contextlib, json, numpy as np, pandas as pd, yfinance as yf
with contextlib.redirect_stdout(io.StringIO()):
    from smartmoneyconcepts import smc
J = [t for t in json.load(open("data/us/ob_paper.json"))["journal"] if t.get("R") is not None]
DATA = {}
for sym in sorted({t["sym"] for t in J}):
    d = yf.Ticker(sym).history(period="60d", interval="1h").dropna()
    d.index = d.index.tz_convert("UTC"); d.columns = [c.lower() for c in d.columns]
    DATA[sym] = d[["open", "high", "low", "close", "volume"]]
rows = []
for L in (5, 10, 20):
    for sym, d in DATA.items():
        with contextlib.redirect_stdout(io.StringIO()):
            sw = smc.swing_highs_lows(d, swing_length=L); ob = smc.ob(d, sw); bc = smc.bos_choch(d, sw); fv = smc.fvg(d)
        idx = d.index
        for t in [x for x in J if x["sym"] == sym]:
            to = pd.Timestamp(t["ob"]["t"]); ti = pd.Timestamp(t["in_at"])
            if to < idx[0] + pd.Timedelta(hours=L * 2): continue
            k = idx.searchsorted(to); s = 1 if t["side"] == "롱" else -1
            lo, hi = sorted([t["fill"], t["stop"]])
            win = range(max(0, k - 5), min(len(d), k + 6))
            m1 = any(ob.OB.iloc[j] == s and ob.Bottom.iloc[j] <= hi and ob.Top.iloc[j] >= lo for j in win)
            brk = pd.concat([bc.BOS, bc.CHOCH], axis=1).max(axis=1) if s > 0 else pd.concat([bc.BOS, bc.CHOCH], axis=1).min(axis=1)
            m2 = any(brk.iloc[j] == s for j in range(k, min(len(d), k + 11)))
            ki = idx.searchsorted(ti)
            m3 = any(fv.FVG.iloc[j] == s and (np.isnan(fv.MitigatedIndex.iloc[j]) or fv.MitigatedIndex.iloc[j] >= ki) for j in range(max(0, ki - 24), ki))
            rows.append(dict(L=L, id=t["id"], sym=sym[:3], side=t["side"], R=t["R"], real=t["ob"]["ratio"] >= 1, risk=t["risk_pct"],
                             smc_ob=m1, smc_brk=m2, smc_fvg=m3))
df = pd.DataFrame(rows)
df = df[(df.risk >= 0.15) & (df.R > -5)]          # 체결 오류·아주 좁은 손절 제외
out = [f"# 우리 오더블록 vs smart-money-concepts (실제 매매, 오류 제외)\n"]
for L, g in df.groupby("L"):
    out.append(f"\n## 스윙 길이 {L}봉 — 매매 {len(g)}번 (전체 평균 {g.R.mean():+.2f}R)\n\n| 조건 | 맞음: 번 · 평균R · 승률 | 아님: 번 · 평균R · 승률 |\n|---|---|---|")
    for c, nm in (("smc_ob", "라이브러리도 OB로 봄"), ("smc_brk", "OB 뒤 구조 깸(BOS/CHoCH)"), ("smc_fvg", "진입 때 안 메워진 FVG 있음"), ("real", "(참고) 형 기준 진짜 OB")):
        a, b = g[g[c]], g[~g[c]]
        f = lambda x: f"{len(x)} · {x.R.mean():+.2f} · {(x.R > 0).mean():.0%}" if len(x) else "0"
        out.append(f"| {nm} | {f(a)} | {f(b)} |")
txt = "\n".join(out); print(txt); open("research/orderblock/smc_result.md", "w").write(txt + "\n")
