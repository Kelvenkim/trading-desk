# -*- coding: utf-8 -*-
"""『현명한 퀀트 주식 투자』 핵심 전략을 최근 3년(2023.12~2026.12)에 재현.

전략
  S0  소형주(시총 하위 20%) 전체 동일비중, 매월 리밸런싱
  S1  소형주 중 저PER 20종목, 매월 리밸런싱
  S1y 소형주 중 저PER 20종목, 1년 보유 (12월 리밸런싱)
  S2  S1 + 코스닥 20일선 (종가가 20일선 아래면 다음 날 현금)
  S3  S1 + 11~4월만 보유 (5~10월 현금)
  RND 소형주 중 무작위 20종목 (1,000번) → S1이 운으로 설명되는지
비교: 코스닥·코스피 지수(배당 제외)

규칙
  - 매월 마지막 거래일 종가로 순위를 매기고 그 종가에 매수 (책의 '전일 종가 매수'와 같은 뜻)
  - 재무는 그날 이전에 공시된 사업보고서만 사용 (미래 정보 차단). 연결 우선, 없으면 별도
  - 시총 = 분할 반영 종가 × 그 보고서의 보통주 수 × 이후 분할 비율
  - 제외: 금융업(업종코드 64~66), 스팩, 리츠, 당기순이익 ≤ 0(PER 전략), 당일 거래량 0
  - 비용: 바뀐 비중만큼 편도 비용. 왕복 0.5% / 1% / 2% 세 가지
"""
import os, sys, json
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data"); DART = os.path.join(HERE, "dart")
C = pd.read_parquet(os.path.join(DATA, "close.parquet"))
V = pd.read_parquet(os.path.join(DATA, "volume.parquet"))
SP = pd.read_parquet(os.path.join(DATA, "splits.parquet"))
IDX = pd.read_parquet(os.path.join(DATA, "index.parquet"))
comp = pd.read_csv(os.path.join(DART, "companies.csv"), dtype=str)
fin = pd.read_csv(os.path.join(DART, "fin.csv"), dtype={"corp_code": str, "stock_code": str})
sh = pd.read_csv(os.path.join(DART, "shares.csv"), dtype={"corp_code": str})

comp = comp[comp.corp_cls.isin(["Y", "K"])].copy()
comp["tk"] = comp.stock_code + np.where(comp.corp_cls == "Y", ".KS", ".KQ")
bad = comp.induty_code.fillna("").str[:2].isin(["64", "65", "66"]) | comp.corp_name.str.contains("스팩|기업인수목적|리츠", regex=True)
comp = comp[~bad]
tk_of = dict(zip(comp.corp_code, comp.tk))

C = C.sort_index(); C.index = pd.to_datetime(C.index).tz_localize(None)
V = V.reindex(C.index); IDX.index = pd.to_datetime(IDX.index).tz_localize(None); IDX = IDX.reindex(C.index).ffill()
SP = SP.reindex(index=C.index, columns=C.columns).fillna(0.0)
SP = SP.replace(0.0, 1.0)
# F(t) = t 이후에 일어난 분할 비율의 곱 (야후 종가는 분할 반영이라 과거 가격이 나눠져 있음)
F = SP[::-1].cumprod()[::-1].shift(-1).fillna(1.0)

# 연간 재무: 회사·연도별 연결 우선
fin["rcept_date"] = pd.to_datetime(fin.rcept_date.astype(str), format="%Y%m%d", errors="coerce")
fin = fin.sort_values("fs_div")  # CFS가 OFS보다 앞
fin = fin.drop_duplicates(["corp_code", "year"], keep="first")
sh = sh.dropna(subset=["common"])
fin = fin.merge(sh[["corp_code", "year", "common"]], on=["corp_code", "year"], how="left")
fin = fin[fin.corp_code.isin(tk_of)]
fin["tk"] = fin.corp_code.map(tk_of)

month_ends = C.index.to_series().groupby(C.index.to_period("M")).max()
BT_START = pd.Timestamp(os.environ.get("BT_START", "2023-11-30"))
rebal = [d for d in month_ends if BT_START <= d <= pd.Timestamp("2026-11-30")]
END = C.index.max()


def snapshot(t):
    f = fin[fin.rcept_date < t].sort_values("rcept_date").drop_duplicates("corp_code", keep="last")
    f = f[f.tk.isin(C.columns)]
    px = C.loc[t, f.tk].values; vol = V.loc[t, f.tk].values; fx = F.loc[t, f.tk].values
    f = f.assign(px=px, vol=vol, cap=px * f.common.values * fx)
    f = f[(f.px > 0) & (f.vol > 0) & (f.cap > 0)]
    f["per"] = f.cap / f.net_income
    return f


picks = {"S0": {}, "S1": {}, "RNDpool": {}}
info = []
for t in rebal:
    s = snapshot(t)
    small = s[s.cap <= s.cap.quantile(0.2)]
    low = small[small.net_income > 0].nsmallest(20, "per")
    picks["S0"][t] = list(small.tk); picks["S1"][t] = list(low.tk); picks["RNDpool"][t] = list(small.tk)
    info.append({"date": str(t.date()), "universe": len(s), "small": len(small), "cap_cut_억": round(small.cap.max() / 1e8), "median_per_pick": round(float(low.per.median()), 2)})


def run(sched, cost_rt, cash_mask=None):
    """sched: {리밸런싱일: [종목]}  → 일간 수익률 시리즈 (비용 차감)"""
    dates = sorted(sched); rets = pd.Series(0.0, index=C.index); w_prev = {}
    for i, t in enumerate(dates):
        t2 = dates[i + 1] if i + 1 < len(dates) else END
        names = [n for n in sched[t] if n in C.columns]
        if not names:
            continue
        seg = C.loc[t:t2, names].ffill()  # 중간에 거래 끊긴 종목은 마지막 가격 유지 (낙관적)
        rel = seg / seg.iloc[0]
        val = rel.mean(axis=1)
        r = val.pct_change().fillna(0.0)
        w_new = {n: 1 / len(names) for n in names}
        turn = sum(abs(w_new.get(k, 0) - w_prev.get(k, 0)) for k in set(w_new) | set(w_prev))
        r.iloc[0] = 0.0
        rets.loc[r.index[1:]] = r.iloc[1:].values
        # 리밸런싱 비용은 첫날에 반영 (편도 비용 = 왕복/2 × 회전율)
        nxt = r.index[1] if len(r) > 1 else r.index[0]
        rets.loc[nxt] -= turn * cost_rt / 2
        last = rel.iloc[-1] / rel.iloc[-1].sum()
        w_prev = last.to_dict()
    rets = rets.loc[dates[0]:]
    if cash_mask is not None:
        m = cash_mask.reindex(rets.index).fillna(False)
        switches = (m != m.shift(1)).astype(int).iloc[1:]
        rets = rets.where(~m, 0.0)
        rets.loc[switches[switches == 1].index] -= cost_rt / 2  # 들어가거나 나올 때 전량 매매
    return rets.iloc[1:]


def stats(r):
    eq = (1 + r).cumprod(); yrs = len(r) / 245
    return {"누적%": round((eq.iloc[-1] - 1) * 100, 1), "연환산%": round((eq.iloc[-1] ** (1 / yrs) - 1) * 100, 1),
            "MDD%": round(((eq / eq.cummax()) - 1).min() * 100, 1), "샤프": round(r.mean() / r.std() * np.sqrt(245), 2) if r.std() > 0 else 0}


kq = IDX["^KQ11"]; ma20 = kq.rolling(20).mean()
below = (kq < ma20).shift(1).fillna(False)  # 어제 종가가 20일선 아래면 오늘 현금
summer = pd.Series(C.index.month.isin([5, 6, 7, 8, 9, 10]), index=C.index)
s1y = {t: picks["S1"][t] for t in rebal if t.month == 12 or t == rebal[0]}

out = {"기간": f"{rebal[0].date()} ~ {END.date()}", "월별": info, "결과": {}, "구간별(비용 1%)": {}}
PERIODS = [("2016~2020 (책과 겹침)", "2016-01-01", "2020-12-31"), ("2021~2026", "2021-01-01", "2026-12-31")]
for c in [0.005, 0.01, 0.02]:
    res = {
        "S0 소형주 전체": stats(run(picks["S0"], c)),
        "S1 저PER 20 · 매월": stats(run(picks["S1"], c)),
        "S1y 저PER 20 · 1년 보유": stats(run(s1y, c)),
        "S2 S1 + 코스닥 20일선": stats(run(picks["S1"], c, below)),
        "S3 S1 + 11~4월만": stats(run(picks["S1"], c, summer)),
    }
    out["결과"][f"왕복비용 {c*100:.1f}%"] = res
    if c == 0.01:
        series = {"S0 소형주 전체": run(picks["S0"], c), "S1 저PER 20 · 매월": run(picks["S1"], c), "S1y 저PER 20 · 1년 보유": run(s1y, c),
                  "S2 S1 + 코스닥 20일선": run(picks["S1"], c, below), "S3 S1 + 11~4월만": run(picks["S1"], c, summer),
                  "코스닥": IDX["^KQ11"].pct_change(), "코스피": IDX["^KS11"].pct_change()}
        for pn, a, b in PERIODS:
            out["구간별(비용 1%)"][pn] = {k: stats(v.loc[max(pd.Timestamp(a), rebal[0]):b].dropna().iloc[1:]) for k, v in series.items()}
bench = {}
for nm, col in [("코스닥", "^KQ11"), ("코스피", "^KS11")]:
    r = IDX[col].loc[rebal[0]:].pct_change().dropna(); bench[nm] = stats(r)
out["지수"] = bench
# 무작위 20종목 1,000번 (비용 1%)
rng = np.random.default_rng(7); sims = []
for k in range(int(os.environ.get("NSIM", "1000"))):
    sched = {t: list(rng.choice(p, size=min(20, len(p)), replace=False)) for t, p in picks["RNDpool"].items()}
    sims.append(stats(run(sched, 0.01))["누적%"])
s1 = out["결과"]["왕복비용 1.0%"]["S1 저PER 20 · 매월"]["누적%"]
out["무작위 20종목 (비용 1%)"] = {"중앙값 누적%": float(np.median(sims)), "상위 5% 경계": float(np.percentile(sims, 95)),
                             "S1보다 좋은 비율%": round(float(np.mean(np.array(sims) >= s1)) * 100, 1)}
out["데이터"] = {"가격 있는 종목": int(C.notna().any().sum()), "주의": "상장폐지 종목은 목록·가격에서 빠짐 → 결과가 실제보다 좋게 나올 수 있음"}
json.dump(out, open(os.path.join(HERE, "result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in out.items() if k != "월별"}, ensure_ascii=False, indent=1))
