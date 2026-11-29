"""형 방식 11월 백테스트 (11/29 20:30 형의 BTC 롱 주문 근거를 규칙으로)
형 근거: 1시간봉 급락이 남긴 '안 메워진 FVG'가 위에 있고, 아래에 진짜 OB(② 몸통 ≥ ① 몸통)가 생기면
         OB 위끝 지정가 롱 · 손절 OB 아래끝 · 익절 FVG 꼭대기(= 다 메움, 위 하락 OB 바로 밑)   (숏은 거꾸로)

규칙 (결과 보기 전에 고정)
  FVG    : 1시간봉. 하락 FVG = 1번 저가 > 3번 고가 → 구간 [3번 고가, 1번 저가], 3번 봉이 닫힌 뒤부터 씀
           '다 메움' = 그 뒤 고가가 구간 꼭대기 이상 → 그때부터 목표로 못 씀 · 72시간 지난 것도 안 씀
  OB     : (A) 1시간봉 · (B) 15분봉. ① 반대색 → ② 같은 방향, ② 몸통 ≥ ① 몸통
           롱 OB 구간 = ① 고가~저가 → 진입 ① 고가 지정가, 손절 ① 저가
  목표   : OB가 생긴 순간 진입가 위에 있는 '안 메워진 하락 FVG' 중 가장 가까운 것의 꼭대기 (없으면 매매 없음)
  체결   : OB 뒤 24시간 안에 진입가 닿으면 체결 · 그 전에 목표 먼저 닿거나 1분봉 종가가 손절가 밖이면 취소
  청산   : 1분봉으로 확인 · 같은 1분봉에 손절·익절 둘 다면 손절 · 최대 72시간
  돈     : 1,000만원 · 1회 최대 손실 20만원(수수료 포함) · 레버리지 LEV배 한도 · 코인당 1포지션
  수수료 : 지정가 진입·익절 0.02% · 손절(시장가) 0.05%
python research/orderblock/nov_hyung.py
"""
from pathlib import Path
import numpy as np, pandas as pd

D = Path(__file__).parent / "data/bn"
SYMS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
START = pd.Timestamp("2026-11-01", tz="Asia/Seoul").tz_convert("UTC")
EQ0, RISK, MAKER, TAKER, W_H, MAXH_H = 10_000_000, 200_000, 0.0002, 0.0005, 24, 72


def rs(d, rule):
    return d.resample(rule, label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()


def fvgs_1h(h):
    o, hi, lo = h.open.values, h.high.values, h.low.values; t = h.index
    F = []
    for k in range(2, len(h)):
        avail = t[k] + pd.Timedelta(hours=1)
        if lo[k - 2] > hi[k]: F.append(dict(s=-1, bot=hi[k], top=lo[k - 2], t0=avail, k=k))      # 하락 FVG (롱 목표)
        if hi[k - 2] < lo[k]: F.append(dict(s=1, bot=hi[k - 2], top=lo[k], t0=avail, k=k))       # 상승 FVG (숏 목표)
    for f in F:                                                                                  # 다 메워진 시각
        f["t1"] = f["t0"] + pd.Timedelta(hours=72)
        for j in range(f["k"] + 1, len(h)):
            if t[j] >= f["t1"]: break
            if (f["s"] < 0 and hi[j] >= f["top"]) or (f["s"] > 0 and lo[j] <= f["bot"]):
                f["t1"] = t[j]; break                                                           # 그 봉 시작부터 못 씀(보수적)
    return F


def run(tf, LEV):
    rows = []
    M = {s: pd.read_parquet(D / f"{s}_1m.parquet") for s in SYMS}
    eq, busy, out = EQ0, {s: pd.Timestamp(0, tz="UTC") for s in SYMS}, []
    sig = []
    for sym, m in M.items():
        H = rs(m, "1h"); F = fvgs_1h(H)
        B = H if tf == "1h" else rs(m, "15min"); step = pd.Timedelta("1h" if tf == "1h" else "15min")
        o, hi, lo, c = (B[x].values for x in ("open", "high", "low", "close"))
        for i in range(1, len(B)):
            tc = B.index[i] + step
            if tc < START: continue
            b0, b1 = abs(c[i - 1] - o[i - 1]), abs(c[i] - o[i])
            if b0 <= 0 or b1 < b0: continue
            s = 1 if c[i] > o[i] else -1
            if (c[i - 1] - o[i - 1]) * s >= 0: continue
            e = hi[i - 1] if s > 0 else lo[i - 1]; st = lo[i - 1] if s > 0 else hi[i - 1]
            # 목표: 반대 방향(롱이면 하락) FVG 중 진입가 너머·아직 안 메워진 것 → 가장 가까운 것의 끝
            cand = [f for f in F if f["s"] == -s and f["t0"] <= tc < f["t1"] and ((f["bot"] > e) if s > 0 else (f["top"] < e))]
            if not cand: continue
            f = min(cand, key=lambda f: f["bot"]) if s > 0 else max(cand, key=lambda f: f["top"])
            tp = f["top"] if s > 0 else f["bot"]
            sig.append(dict(sym=sym, t=tc, s=s, e=e, st=st, tp=tp, rr=abs(tp - e) / abs(e - st)))
    sig.sort(key=lambda x: x["t"])
    for g in sig:
        sym = g["sym"]
        if g["t"] < busy[sym]: continue
        m = M[sym]; a = m.index.searchsorted(g["t"]); seg = m.iloc[a:a + (W_H + MAXH_H) * 60]
        o, hi, lo, c = (seg[x].values for x in ("open", "high", "low", "close")); s, e, st, tp = g["s"], g["e"], g["st"], g["tp"]
        k = None
        for j in range(min(len(seg), W_H * 60)):
            if (s > 0 and lo[j] <= e) or (s < 0 and hi[j] >= e): k = j; break
            if (s > 0 and hi[j] >= tp) or (s < 0 and lo[j] <= tp): break
            if (s > 0 and c[j] < st) or (s < 0 and c[j] > st): break
        if k is None: continue
        fill = min(o[k], e) if s > 0 else max(o[k], e)
        if (fill - st) * s <= 0: continue
        dist = abs(fill - st) / fill
        notional = min(RISK / (dist + MAKER + TAKER), eq * LEV)
        x, why, j = None, "시간 정리", k
        for j in range(k, min(len(seg), k + MAXH_H * 60)):
            if (s > 0 and lo[j] <= st) or (s < 0 and hi[j] >= st): x, why = st, "손절"; break
            if j > k and ((s > 0 and hi[j] >= tp) or (s < 0 and lo[j] <= tp)): x, why = tp, "익절"; break
        if x is None: x = c[j]
        fee = notional * MAKER + notional * (TAKER if why != "익절" else MAKER)
        pnl = notional * (x - fill) / fill * s - fee
        eq += pnl; busy[sym] = seg.index[j] + pd.Timedelta(minutes=1)
        out.append(dict(tf=tf, sym=sym[:3], side="롱" if s > 0 else "숏", t_in=seg.index[k].tz_convert("Asia/Seoul"), fill=fill, stop=st, tp=tp,
                        rr=g["rr"], stop_pct=dist * 100, why=why, pnl=pnl, R=pnl / RISK, bal=eq, mins=j - k + 1))
    return pd.DataFrame(out)


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    allT = []
    for tf in ("1h", "15m"):
        for LEV in (1, 10):
            T = run(tf, LEV); allT.append(T.assign(lev=LEV))
            if not len(T): print(tf, LEV, "거래 없음"); continue
            dd = (T.bal - T.bal.cummax()).min()
            print(f"=== OB {tf} · 레버리지 {LEV}배 · 거래 {len(T)} · 승률 {(T.pnl > 0).mean():.0%} · 최종 {T.bal.iloc[-1]:,.0f}원 ({T.bal.iloc[-1]/EQ0-1:+.1%}) · "
                  f"최대 낙폭 {dd:+,.0f}원 · 거래당 {T.R.mean():+.2f}R · 손익비 중앙 {T.rr.median():.1f} · 손절폭 중앙 {T.stop_pct.median():.2f}%")
            print("   ", T.groupby("why").pnl.agg(["count", "sum"]).round(0).to_dict("index"), "| 롱", (T.side == "롱").sum(), f"{T[T.side=='롱'].pnl.sum():+,.0f}", "숏", (T.side == "숏").sum(), f"{T[T.side=='숏'].pnl.sum():+,.0f}")
    pd.concat(allT).to_csv(Path(__file__).parent / "nov_hyung_trades.csv", index=False)
