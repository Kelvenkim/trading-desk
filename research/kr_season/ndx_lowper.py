"""형 가설 (12/10) 나스닥 버전: 12월~4월만 보유 · 5~11월 현금 · 11월 말 PER 낮은 20종목 동일 비중 → 4월 말 매도 (2007~)
① 계절: 나스닥 종합(^IXIC, 가격)·QQQ(배당 포함)
② 저PER 20: 종목 = '지금' 나스닥100 101개(data/us/universe.json) — 생존 편향 있음(지금까지 살아남은 회사만).
   그래서 같은 101개 동일 비중을 같은 기간 보유한 것과 비교해 'PER로 고른 효과'만 따로 봄.
   PER = 11월 마지막 거래일 종가(분할 반영) ÷ 그날 이전에 제출된 가장 최근 10-K 희석 EPS(분할 반영). EPS ≤ 0 제외.
   EPS 출처: SEC EDGAR XBRL (공개 API). 수익률은 배당 포함 수정주가. 비용 왕복 0.1%."""
import json, time, sys
from pathlib import Path
import numpy as np, pandas as pd, requests, yfinance as yf

ROOT = Path(__file__).resolve().parents[2]; H = Path(__file__).parent / "data"; H.mkdir(exist_ok=True)
UA = {"User-Agent": "trading-desk research (paper trading study) contact@example.com"}
U = [s["t"] for s in json.loads((ROOT / "data/us/universe.json").read_text())["stocks"] if "NDX" in s["idx"]]

def ciks():
    f = H / "cik.json"
    if f.exists(): return json.loads(f.read_text())
    j = requests.get("https://www.sec.gov/files/company_tickers.json", headers=UA, timeout=30).json()
    m = {v["ticker"].replace(".", "-"): str(v["cik_str"]).zfill(10) for v in j.values()}
    f.write_text(json.dumps(m)); return m

def eps_hist(t, cik):
    f = H / f"eps_{t}.json"
    if f.exists(): return json.loads(f.read_text())
    out = []
    for tag in ["EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted", "EarningsPerShareBasic"]:
        r = requests.get(f"https://data.sec.gov/api/xbrl/companyconcept/CIK{cik}/us-gaap/{tag}.json", headers=UA, timeout=30); time.sleep(0.15)
        if r.status_code != 200: continue
        for unit, rows in r.json().get("units", {}).items():
            for x in rows:
                if x.get("form") in ("10-K", "10-K/A", "20-F") and x.get("start") and x.get("end"):
                    days = (pd.Timestamp(x["end"]) - pd.Timestamp(x["start"])).days
                    if 330 <= days <= 400: out.append([x["end"], x["filed"], x["val"]])
        if out: break
    f.write_text(json.dumps(out)); return out

if __name__ == "__main__":
    C = ciks()
    px = H / "px.pkl"
    if px.exists(): P = pd.read_pickle(px)
    else:
        P = yf.download(U + ["QQQ", "^IXIC"], start="2006-10-01", auto_adjust=False, group_by="ticker", progress=False, threads=True, actions=True); P.to_pickle(px)
    close = pd.DataFrame({t: P[t]["Close"] for t in U + ["QQQ", "^IXIC"] if t in P.columns.get_level_values(0)})          # 분할만 반영
    adj = pd.DataFrame({t: P[t]["Adj Close"] for t in U + ["QQQ", "^IXIC"] if t in P.columns.get_level_values(0)})        # 분할+배당
    split = pd.DataFrame({t: P[t]["Stock Splits"] for t in U if t in P.columns.get_level_values(0)}).fillna(0)
    E = {}
    for t in U:
        if t in C: E[t] = eps_hist(t, C[t])
    me = close.index.to_series().groupby(close.index.to_period("M")).max()
    rows, picks = [], {}
    for y in range(2007, 2026):
        b = me[pd.Period(f"{y}-11")]; s = me[pd.Period(f"{y+1}-04")] if pd.Period(f"{y+1}-04") in me.index else None
        if s is None: continue
        per = {}
        for t, e in E.items():
            if t not in close or pd.isna(close.at[b, t]) or pd.isna(adj.at[s, t]): continue
            ok = [x for x in e if pd.Timestamp(x[1]) <= b]
            if not ok: continue
            end, filed, val = max(ok, key=lambda x: (x[0], x[1]))
            if pd.Timestamp(end) < b - pd.Timedelta(days=550): continue          # 너무 오래된 실적 제외
            sp = split[t][split.index > pd.Timestamp(filed)]; f = float(np.prod(sp[sp > 0])) if (sp > 0).any() else 1.0
            eps = val / f
            if eps > 0: per[t] = close.at[b, t] / eps
        if len(per) < 30: continue
        ranked = sorted(per, key=per.get); low = ranked[:20]
        r = lambda ts: float(np.mean([adj.at[s, t] / adj.at[b, t] - 1 for t in ts])) - 0.001
        allw = [t for t in per]
        rows.append(dict(해=f"{y}/12~{y+1}/4", 종목수=len(per), 저PER20=r(low), 전체동일=r(allw), 고PER20=r(ranked[-20:]),
                         QQQ=adj.at[s, "QQQ"] / adj.at[b, "QQQ"] - 1 - 0.001, 중앙PER=round(float(np.median([per[t] for t in low])), 1)))
        picks[str(y)] = [[t, round(per[t], 1)] for t in low]
    d = pd.DataFrame(rows)
    pd.set_option("display.width", 200)
    show = d.copy()
    for c in ["저PER20", "전체동일", "고PER20", "QQQ"]: show[c] = (show[c] * 100).round(1)
    print(show.to_string(index=False))
    for c in ["저PER20", "전체동일", "고PER20", "QQQ"]:
        v = d[c]; print(f"{c:6} 평균 {v.mean()*100:+.2f}% · 중앙 {v.median()*100:+.2f}% · 오른 해 {(v>0).sum()}/{len(v)} · 누적 {(np.prod(1+v)-1)*100:+.0f}%")
    print(f"저PER20 > 전체동일: {(d.저PER20 > d.전체동일).sum()}/{len(d)} · 평균 차이 {(d.저PER20-d.전체동일).mean()*100:+.2f}%p")
    # 계절: QQQ·나스닥 지수 겨울 vs 여름
    def season(col):
        w, sm = [], []
        for y in range(2007, 2027):
            p = lambda per_: adj.at[me[pd.Period(per_)], col] if pd.Period(per_) in me.index else np.nan
            if y <= 2025: w.append(p(f"{y+1}-04") / p(f"{y}-11") - 1 - 0.001)
            sm.append(p(f"{y}-11") / p(f"{y}-04") - 1)
        w, sm = np.array(w), np.array([x for x in sm if not np.isnan(x)])
        return w, sm
    for col in ["QQQ", "^IXIC"]:
        w, sm = season(col)
        print(f"{col}: 겨울(12~4) {len(w)}번 평균 {w.mean()*100:+.2f}% 중앙 {np.median(w)*100:+.2f}% 오른 해 {(w>0).sum()}/{len(w)} 누적 {(np.prod(1+w)-1)*100:+.0f}% | 여름(5~11) {len(sm)}번 평균 {sm.mean()*100:+.2f}% 중앙 {np.median(sm)*100:+.2f}% 오른 해 {(sm>0).sum()}/{len(sm)} 누적 {(np.prod(1+sm)-1)*100:+.0f}%")
    q = adj["QQQ"].dropna(); q = q[q.index >= me[pd.Period("2007-11")]]
    print(f"QQQ 계속 보유 2007/11 말 → 지금 {(q.iat[-1]/q.iat[0]-1)*100:+.0f}%")
    d.to_csv(Path(__file__).parent / "ndx_lowper.csv", index=False)
    (Path(__file__).parent / "ndx_lowper_picks.json").write_text(json.dumps(picks, ensure_ascii=False))
