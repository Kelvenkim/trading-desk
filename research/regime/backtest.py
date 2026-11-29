"""Regime-Based Hybrid Trading Strategy 백테스트 (11/29 형 요청 문서 그대로)
종목: 한국 시가총액 상위 30 보통주(2026-11 기준) · 일봉 2005-01 ~ 2026-11 · 네이버 수정주가
※ 지금 시총 기준 선정 → 생존 편향 있음(과거 상폐·탈락 종목 없음). 결과가 실제보다 좋게 나올 수 있음.

━━ 실행 전에 고정한 정량 규칙 (전 기간 동일, 결과 보고 바꾸지 않음) ━━
공통 지표 (모두 그날 종가까지의 자료만 사용)
  ATR20 = Wilder 평활(α=1/20) True Range · SMA5 · SMA20 · SMA50
  스윙 고점/저점 = 앞뒤 5일 중 최고가/최저가, 오른쪽 5일이 지나야 확정
  변동폭 비율 v = 최근 5일 평균(H−L) ÷ 그 앞 15일 평균(H−L)
  캔들: 도지 = 몸통 ≤ 전체 길이 10% · 해머 = 아래꼬리 ≥ 몸통×2 이고 윗꼬리 ≤ 전체 길이 25%
        장대음봉 = 음봉이고 몸통 ≥ 최근 20일 평균 몸통×2 · 반등 캔들 = 양봉, 종가 > 전일 종가, 몸통 ≥ 전체 길이 50%
시장 상황
  A 상승 추세 : 최근 확정 스윙 고점 2개가 오르고 + 스윙 저점 2개도 오름 + 종가 > SMA50 + SMA50이 20일 전보다 높음
  B 하락 추세 : 고점 2개 내림 + 저점 2개 내림 + 종가 < SMA50 + SMA50이 20일 전보다 낮음
  C 박스권   : A·B 아님 + SMA50의 20일 변화 절댓값 < 3% + 최근 60일(오늘 제외) 상단 R=최고가 · 하단 S=최저가에서
               상단 10% 구간 터치 2번 이상 · 하단 10% 구간 터치 2번 이상(터치끼리 5일 이상 떨어짐) + 폭 (R−S) ≥ ATR×3
  그 외 = 불명확 → 신규 진입 안 함
전략
  상승(A) 20일 채널 돌파 : 종가 > 직전 20일 최고가(오늘 제외) → 다음날 시가 매수 · 종가 < 직전 20일 최저가 → 다음날 시가 전량 매도
  하락(B) 변동폭 유형 : v < 0.8 → Type1 · 0.8~1.25 → Type2 · > 1.25 → Type3
    Type1 매수 : 해머 또는 도지 + SMA20 최근 5일 하락폭 < 그 앞 5일 하락폭(기울기 완만해짐)
          매도 : 종가 < 반전 캔들 저가 / 5일선 저항(고가 ≥ SMA5, 종가 < SMA5, 음봉)
    Type2 매수 : 전일 종가 ≤ 전일 SMA5 이고 오늘 종가 > SMA5 (양봉 돌파 = '우선', 갭상승 후 음봉 = '신뢰 낮음'으로 기록만)
          매도 : 종가 < SMA5
    Type3 매수 : 최근 5일 안에 장대음봉 + 최근 3일 안에 (종가/SMA5 − 1) ≤ −5% + 오늘 반등 캔들
          매도 : 종가 < 반등 캔들 저가 / 5일선 저항(Type1과 같음)
  박스(C) : 매수 = 저가 ≤ S + 10%폭 + 종가 ≥ S + (아래꼬리 ≥ 몸통×2 또는 양봉이고 종가가 그날 범위 위쪽 절반) + 종가 ≤ S + 33%폭(중간 매수 금지)
           매도 = 고가가 상단 10% 구간 닿은 뒤 종가 < R(돌파 실패) → 익절 / 종가 < S → 청산
           종가 > R 이고 그날 상황이 A → 채널 돌파 방식으로 관리 전환(20일 최저가 이탈 매도, 손절가 유지)
위험 관리 (모든 전략)
  손절가 = 실제 진입가 − ATR20×2 (절대 낮추지 않음) · 장중 저가가 닿으면 손절(시가가 이미 아래면 시가에 체결)
  수량 = floor(진입 시점 총자산×2% ÷ (ATR×2)), 현금 부족하면 살 수 있는 만큼
  종가 신호 → 다음날 시가 체결 · 종목당 1포지션 · 같은 날 신호 여러 개면 종목코드 순서로 처리
비용 : 매수 수수료 0.015% · 매도 수수료 0.015% + 증권거래세 0.20% · 슬리피지 한쪽 0.10%
검증 : In-Sample 2005-01 ~ 2016-12 · Out-of-Sample 2017-01 ~ 2026-11 (규칙은 위에 고정, 기간별 따로 200만원 시작)
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd

H = Path(__file__).parent / "data"
EQ0, RISK, AM, ATRN = 2_000_000, 0.02, 2.0, 20
BUY_FEE, SELL_FEE, TAX, SLIP = 0.00015, 0.00015, 0.0020, 0.0010
U = json.loads((H / "top30.json").read_text())
NAME = {s["code"]: s["name"] for s in U}


def load(code):
    d = pd.DataFrame(json.loads((H / f"{code}.json").read_text()), columns=["d", "o", "h", "l", "c", "v"])
    d = d[(d.o > 0) & (d.h > 0) & (d.l > 0) & (d.v > 0)]
    d.index = pd.to_datetime(d.d); return d.drop(columns="d").astype(float)


def features(d):
    o, h, l, c = d.o.values, d.h.values, d.l.values, d.c.values; n = len(c)
    pc = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    atr = pd.Series(tr).ewm(alpha=1 / ATRN, adjust=False).mean().values
    s5, s20, s50 = (pd.Series(c).rolling(k).mean().values for k in (5, 20, 50))
    rng = h - l; body = abs(c - o)
    v = pd.Series(rng).rolling(5).mean().values / pd.Series(rng).shift(5).rolling(15).mean().values
    hi20 = pd.Series(h).shift(1).rolling(20).max().values; lo20 = pd.Series(l).shift(1).rolling(20).min().values
    abody20 = pd.Series(body).shift(1).rolling(20).mean().values
    upper = h - np.maximum(o, c); lower = np.minimum(o, c) - l
    doji = body <= 0.1 * rng
    hammer = (lower >= 2 * body) & (upper <= 0.25 * rng) & (rng > 0)
    longblack = (c < o) & (body >= 2 * abody20)
    rebound = (c > o) & (c > pc) & (body >= 0.5 * rng)
    disp5 = c / s5 - 1
    # 스윙 (오른쪽 5일 지나야 확정)
    K = 5; SH, SL = [], []
    for p in range(K, n - K):
        if h[p] == h[p - K:p + K + 1].max(): SH.append((p + K, h[p]))
        if l[p] == l[p - K:p + K + 1].min(): SL.append((p + K, l[p]))
    up = np.zeros(n, bool); dn = np.zeros(n, bool)
    hs, ls = [], []; a = b = 0
    for t in range(n):
        while a < len(SH) and SH[a][0] <= t: hs.append(SH[a][1]); a += 1
        while b < len(SL) and SL[b][0] <= t: ls.append(SL[b][1]); b += 1
        if len(hs) >= 2 and len(ls) >= 2:
            up[t] = hs[-1] > hs[-2] and ls[-1] > ls[-2]
            dn[t] = hs[-1] < hs[-2] and ls[-1] < ls[-2]
    slope50 = s50 / pd.Series(s50).shift(20).values - 1
    reg = np.full(n, "", object)
    boxS = np.full(n, np.nan); boxR = np.full(n, np.nan)
    for t in range(60, n):
        if np.isnan(slope50[t]): continue
        if up[t] and c[t] > s50[t] and slope50[t] > 0: reg[t] = "A"; continue
        if dn[t] and c[t] < s50[t] and slope50[t] < 0: reg[t] = "B"; continue
        if abs(slope50[t]) < 0.03:
            R, S = h[t - 60:t].max(), l[t - 60:t].min(); W = R - S
            if W < 3 * atr[t]: continue
            def touches(mask):
                idx = np.where(mask)[0]; k, last = 0, -99
                for x in idx:
                    if x - last >= 5: k += 1; last = x
                return k
            if touches(h[t - 60:t] >= R - 0.1 * W) >= 2 and touches(l[t - 60:t] <= S + 0.1 * W) >= 2:
                reg[t] = "C"; boxS[t], boxR[t] = S, R
    s20d5 = s20 - pd.Series(s20).shift(5).values; s20d5p = pd.Series(s20d5).shift(5).values
    return dict(o=o, h=h, l=l, c=c, atr=atr, s5=s5, v=v, hi20=hi20, lo20=lo20, doji=doji, hammer=hammer, longblack=longblack,
                rebound=rebound, disp5=disp5, reg=reg, boxS=boxS, boxR=boxR, s20d5=s20d5, s20d5p=s20d5p, pc=pc, t=d.index)


def entry_signal(F, t, mode):
    """종가 기준 매수 신호 → (전략, 근거, 추가정보) 또는 None"""
    c, o, h, l = F["c"][t], F["o"][t], F["h"][t], F["l"][t]
    if mode == "channel":
        if not np.isnan(F["hi20"][t]) and c > F["hi20"][t]:
            return "채널", f"종가 {c:,.0f} > 직전 20일 최고가 {F['hi20'][t]:,.0f}", {}
        return None
    r = F["reg"][t]
    if r == "A" and c > F["hi20"][t]:
        return "채널", f"[상승] 종가 {c:,.0f} > 직전 20일 최고가 {F['hi20'][t]:,.0f}", {}
    if r == "B":
        v = F["v"][t]
        if np.isnan(v): return None
        if v < 0.8:
            if (F["hammer"][t] or F["doji"][t]) and F["s20d5"][t] < 0 and F["s20d5p"][t] < 0 and abs(F["s20d5"][t]) < abs(F["s20d5p"][t]):
                return "Type1", f"[하락·변동성 감소 v={v:.2f}] {'해머' if F['hammer'][t] else '도지'} + 20일선 기울기 완만", {"low": l}
        elif v <= 1.25:
            s5, ps5 = F["s5"][t], F["s5"][t - 1]
            if F["pc"][t] <= ps5 and c > s5:
                q = "양봉 돌파(우선)" if c > o and o < s5 else ("갭상승 후 음봉(신뢰 낮음)" if o > F["h"][t - 1] and c < o else "기타 돌파")
                return "Type2", f"[하락·변동성 일정 v={v:.2f}] 종가 5일선 상향 돌파 · {q}", {"qual": q}
        else:
            if F["longblack"][t - 4:t + 1].any() and (F["disp5"][t - 2:t + 1] <= -0.05).any() and F["rebound"][t]:
                return "Type3", f"[하락·변동성 확대 v={v:.2f}] 장대음봉 + 5일선 하방 이격 + 반등 캔들", {"low": l}
    if r == "C":
        S, R = F["boxS"][t], F["boxR"][t]; W = R - S
        body = abs(c - o); lower = min(o, c) - l
        react = lower >= 2 * body or (c > o and c >= (h + l) / 2)
        if l <= S + 0.1 * W and c >= S and react and c <= S + 0.33 * W:
            return "박스", f"[박스 {S:,.0f}~{R:,.0f}] 하단 접근 후 지지 반응", {"S": S, "R": R}
    return None


def exit_signal(F, t, p):
    """종가 기준 청산 신호 (손절가는 장중 따로)"""
    c, o, h = F["c"][t], F["o"][t], F["h"][t]
    st = p["strat"]
    if st == "채널":
        if c < F["lo20"][t]: return "종가 < 직전 20일 최저가"
    elif st in ("Type1", "Type3"):
        if c < p["low"]: return "반전/반등 캔들 저가 이탈"
        if h >= F["s5"][t] and c < F["s5"][t] and c < o and t > p["ti"]: return "5일선 저항 확인"
    elif st == "Type2":
        if c < F["s5"][t] and t > p["ti"]: return "종가 5일선 하향 이탈"
    elif st == "박스":
        S, R = p["S"], p["R"]
        if c < S: return "박스 하단 이탈"
        if c > R and F["reg"][t] == "A":
            p["strat"] = "채널"; p["conv"] = True; return None           # 상승 추세 전환 → 채널 관리
        if h >= R - 0.1 * (R - S): p["touch"] = True
        if p.get("touch") and c < R: return "상단 접근 후 돌파 실패 → 익절"
    return None


def run(mode, start, end):
    D = {code: load(code) for code in NAME}
    F = {code: features(d) for code, d in D.items()}
    days = sorted(set().union(*[set(d.index) for d in D.values()]))
    days = [x for x in days if start <= x <= end]
    pos = {code: {t: i for i, t in enumerate(f["t"])} for code, f in F.items()}
    cash, P, pend_in, pend_out, T, curve, cost_tot = float(EQ0), {}, [], set(), [], [], 0.0
    # 바이앤홀드: 종목별 200만/30, 처음 거래되는 날 시가에 매수(소수 주 허용), 끝까지 보유
    if mode == "bh":
        alloc = EQ0 / len(NAME); held = {}; lc = {}
        for day in days:
            for code in NAME:
                i = pos[code].get(day)
                if i is None: continue
                if code not in held:
                    px = F[code]["o"][i] * (1 + SLIP); q = alloc / (px * (1 + BUY_FEE)); held[code] = q; cash -= alloc; cost_tot += alloc - q * F[code]["o"][i]
                lc[code] = F[code]["c"][i]
            curve.append((day, cash + sum(q * lc[c] for c, q in held.items())))
        return pd.DataFrame(T), pd.Series(dict(curve)), cost_tot
    last_close = {}
    for day in days:
        # 1) 시가: 청산 → 진입
        for code in sorted(pend_out):
            if code in P and day in pos[code]:
                i = pos[code][day]; p = P.pop(code); px = F[code]["o"][i] * (1 - SLIP)
                cash, c_ = close(p, px, day, p["why_out"], cash, T); cost_tot += c_
        pend_out = set()
        eq_open = cash + sum(p["q"] * F[c]["o"][pos[c][day]] if day in pos[c] else p["q"] * last_close.get(c, p["fill"]) for c, p in P.items())
        for code, strat, why, ext, atr, reg in pend_in:
            if code in P or day not in pos[code]: continue
            i = pos[code][day]; fill = F[code]["o"][i] * (1 + SLIP)
            dist = AM * atr; q = int(np.floor(eq_open * RISK / dist))
            q = min(q, int(cash // (fill * (1 + BUY_FEE))))
            if q <= 0: continue
            fee = q * fill * BUY_FEE; cash -= q * fill + fee
            P[code] = dict(code=code, strat=strat, strat0=strat, reg=reg, why_in=why, fill=fill, q=q, atr=atr, stop=fill - dist, ti=i, t_in=day,
                           cost=fee + q * F[code]["o"][i] * SLIP, fee_in=fee, risk=q * dist, **ext)
        pend_in = []
        # 2) 장중 손절
        for code in list(P):
            if day not in pos[code]: continue
            i = pos[code][day]; p = P[code]
            if F[code]["l"][i] <= p["stop"]:
                px = min(F[code]["o"][i], p["stop"]) * (1 - SLIP)
                P.pop(code); cash, c_ = close(p, px, day, "ATR 손절가 도달" + (" (갭 하락, 시가 체결)" if F[code]["o"][i] < p["stop"] else ""), cash, T); cost_tot += c_
        # 3) 종가: 청산 신호 · 진입 신호
        for code in sorted(NAME):
            if day not in pos[code]: continue
            i = pos[code][day]; last_close[code] = F[code]["c"][i]
            if code in P:
                w = exit_signal(F[code], i, P[code])
                if w: P[code]["why_out"] = w; pend_out.add(code)
            elif i >= 60:
                s = entry_signal(F[code], i, mode)
                if s: pend_in.append((code, s[0], s[1], s[2], F[code]["atr"][i], F[code]["reg"][i] or "-"))
        eq = cash + sum(p["q"] * last_close.get(c, p["fill"]) for c, p in P.items())
        curve.append((day, eq))
    for code, p in list(P.items()):           # 마지막 날 평가 (청산 가정 없이 미실현으로 기록)
        T.append(rec(p, last_close[code], days[-1], "기간 끝 (미청산 평가)", 0.0))
    return pd.DataFrame(T), pd.Series(dict(curve)), cost_tot


def rec(p, px, day, why, cost, fee=0.0):
    gross = p["q"] * (px - p["fill"])           # 슬리피지는 이미 체결가(fill·px)에 들어 있음
    net = gross - fee - p["fee_in"]
    return dict(진입일=p["t_in"].date(), 청산일=day.date(), 종목=NAME[p["code"]], 코드=p["code"], 시장상황=p["reg"], 전략=p["strat0"] + ("→채널" if p.get("conv") else ""),
                진입근거=p["why_in"], 진입가=round(p["fill"], 1), ATR=round(p["atr"], 1), 수량=p["q"], 손절가=round(p["stop"], 1), 청산가=round(px, 1), 청산근거=why,
                실현손익=round(net), 거래비용=round(cost + p["cost"]), R=round(net / p["risk"], 2), Type2품질=p.get("qual", ""))


def close(p, px, day, why, cash, T):
    fee = p["q"] * px * (SELL_FEE + TAX); slip = p["q"] * px * SLIP / (1 - SLIP)
    cash += p["q"] * px - fee
    T.append(rec(p, px, day, why, fee + slip, fee)); return cash, fee + slip + p["cost"]


def metrics(T, C, cost):
    r = C.pct_change().dropna(); yrs = (C.index[-1] - C.index[0]).days / 365.25
    cagr = (C.iloc[-1] / C.iloc[0]) ** (1 / yrs) - 1; dd = C / C.cummax() - 1; mdd = dd.min()
    sh = r.mean() / r.std() * np.sqrt(252) if r.std() > 0 else np.nan
    so = r.mean() / r[r < 0].std() * np.sqrt(252) if (r < 0).any() else np.nan
    out = dict(최종자산=round(C.iloc[-1]), 누적수익률=f"{C.iloc[-1] / C.iloc[0] - 1:+.1%}", CAGR=f"{cagr:+.2%}", MDD=f"{mdd:.1%}",
               Sharpe=round(sh, 2), Sortino=round(so, 2), Calmar=round(cagr / abs(mdd), 2) if mdd < 0 else np.nan, 거래비용=round(cost))
    if len(T):
        pl = T.실현손익; w, l = pl[pl > 0], pl[pl <= 0]
        streak = mx = 0
        for x in pl.values: streak = 0 if x > 0 else streak + 1; mx = max(mx, streak)
        out.update(거래수=len(T), 승률=f"{len(w) / len(T):.1%}", 평균수익=round(w.mean()) if len(w) else 0, 평균손실=round(l.mean()) if len(l) else 0,
                   손익비=round(w.mean() / -l.mean(), 2) if len(w) and len(l) and l.mean() < 0 else np.nan,
                   ProfitFactor=round(w.sum() / -l.sum(), 2) if l.sum() < 0 else np.nan, 기대값_원=round(pl.mean()), 기대값_R=round(T.R.mean(), 3), 최대연속손실=mx)
    return out


if __name__ == "__main__":
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
    OUT = Path(__file__).parent
    periods = {"전체": ("2005-01-01", "2026-12-31"), "IS": ("2005-01-01", "2016-12-31"), "OOS": ("2017-01-01", "2026-12-31")}
    rows, curves = [], {}
    for pn, (a, b) in periods.items():
        for mode, label in (("bh", "A. Buy&Hold"), ("channel", "B. 20일 채널"), ("hybrid", "C. 하이브리드")):
            T, C, cost = run(mode, pd.Timestamp(a), pd.Timestamp(b))
            rows.append(dict(기간=pn, 전략=label, **metrics(T, C, cost))); curves[(pn, label)] = C
            if pn == "전체" and mode != "bh":
                T.to_csv(OUT / f"trades_{mode}.csv", index=False, encoding="utf-8-sig")
                if mode == "hybrid":
                    g = T.groupby("전략").agg(거래=("실현손익", "size"), 손익=("실현손익", "sum"), 승률=("실현손익", lambda x: (x > 0).mean()), 평균R=("R", "mean"))
                    print("\n[하이브리드 전략별]\n", g.round(3).to_string())
                    g = T.groupby("시장상황").agg(거래=("실현손익", "size"), 손익=("실현손익", "sum"), 평균R=("R", "mean"))
                    print("\n[진입 당시 시장 상황별]\n", g.round(3).to_string())
            print(pn, label, "done", flush=True)
    R = pd.DataFrame(rows); print(R.to_string(index=False)); R.to_csv(OUT / "summary.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame({f"{k[0]}|{k[1]}": v for k, v in curves.items()}).to_csv(OUT / "curves.csv", encoding="utf-8-sig")
