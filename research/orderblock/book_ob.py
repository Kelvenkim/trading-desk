"""'차트를 읽는 눈' 책 기준 오더블록 매매 — 여러 변형을 앞 1년(IS)으로 고르고 뒤 1년(OOS)으로 검증 (11/29 형: '책 기준으로 최선의 방법')
자료: 13코인 1시간봉 2024-11 ~ 2026-11 · 4시간봉은 1시간봉을 묶어 만듦(닫힌 봉만)

책 기준 (모든 변형 공통, 결과 보기 전에 고정)
  구조   : 스윙 = 앞뒤 3봉 최고/최저(3봉 지나야 확정) · 종가가 스윙을 넘으면 BOS(추세 방향)/CHoCH(반대 방향)   [5~7장]
  디스플레이스먼트: 구조를 깬 캔들 몸통 ≥ 직전 20봉 평균 몸통×1.5 이고 몸통 ≥ 캔들 길이 60%             [9장]
  OB     : 디스플레이스먼트로 구조를 깬 다리의 '마지막 반대색 캔들' (깬 캔들에서 거꾸로 10봉 안)          [9장]
           구간 = 그 캔들 저가 ~ 몸통 위(롱) / 고가 ~ 몸통 아래(숏)
  진입   : 구조를 깬 다음 봉부터 24봉 안에 가격이 OB로 되돌아오면 지정가 체결                              [11장]
           · 그 전에 종가가 OB 밖(손절가 너머)으로 마감하면 취소 · 시가가 이미 손절가 밖이면 진입 안 함
  손절   : OB 끝 (롱 = OB 저가, 숏 = OB 고가)
  최소 손절폭 0.3% (수수료 왕복 0.1%의 3배 — 11월 백테스트에서 좁은 손절이 수수료에 먹힌 교훈)
  수수료 : 한쪽 0.05% (R에서 뺌) · 같은 봉에 손절·익절 둘 다 닿으면 손절로 침 · 코인당 1포지션

변형 (이것만 바꿔 봄)
  ev   : BOS만 / CHoCH만 / 둘 다
  flt  : 없음 / FVG(깬 다리가 빈 구간을 남김, 8장) / 4h(4시간봉 구조 추세 같은 방향, 11장 상위 시간봉) / FVG+4h
  ent  : OB 위끝(edge) / OB 가운데 50%(mid)
  ex   : 2R 고정 / 3R 고정 / 유동성(진입가 위 가장 가까운 확정 스윙 고점, 2R 미만이면 진입 안 함) /
         추적(1R 가면 본전, 반대 CHoCH 종가 청산 — BOS 실험 A4)
  leg  : 목표 = 구조를 깬 임펄스가 만든 끝(되돌림 전 최고/최저 = 위쪽 유동성), 2R처럼 '먼저 닿으면 취소' 없음, 손익비 1.5 미만이면 안 들어감
  최대 보유 120봉
python research/orderblock/book_ob.py
"""
import sys
from itertools import product
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / "research/structure"))
import bos_test as B

DATA = ROOT / "research/orderblock/data"
SYMS = ["BTC", "ETH", "SOL", "XRP", "BNB", "ADA", "DOGE", "LINK", "LTC", "TRX", "AVAX", "DOT", "BCH"]
FEE, W, MAXH, MINRISK, LOOK = 0.0005, 24, 120, 0.003, 10
CUT = pd.Timestamp("2025-11-23", tz="UTC")


def prep(sym):
    d = pd.read_parquet(DATA / f"{sym}-USD_1h.parquet")[["open", "high", "low", "close"]].dropna()
    S = B.structure(d)
    # 4시간봉 구조 추세 (닫힌 4h 봉 기준) → 1시간봉에 맞춤
    d4 = d.resample("4h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    S4 = B.structure(d4)
    tr4 = pd.Series(np.sign(S4["ev"]).astype(float), index=d4.index + pd.Timedelta(hours=4)).replace(0, np.nan).ffill()
    S["tr4"] = tr4.reindex(d.index + pd.Timedelta(hours=1), method="ffill").fillna(0).values   # 1h 봉이 닫힌 시각까지 닫힌 4h 봉
    # 확정 스윙 고점/저점 목록 (유동성 목표)
    h, l, K = S["h"], S["l"], B.K; n = len(h)
    S["sh"] = [(p + K, h[p]) for p in range(K, n - K) if h[p] == h[p - K:p + K + 1].max()]
    S["sl"] = [(p + K, l[p]) for p in range(K, n - K) if l[p] == l[p - K:p + K + 1].min()]
    return S


def setups(S):
    """구조 깸(디스플레이스먼트) → OB 찾기. (i, s, kind, ob_lo, ob_hi, fvg)"""
    o, h, l, c, ev, disp = S["o"], S["h"], S["l"], S["c"], S["ev"], S["disp"]
    out = []
    for i in np.nonzero(ev)[0]:
        if not disp[i]: continue
        s = 1 if ev[i] > 0 else -1; kind = "BOS" if abs(ev[i]) == 1 else "CHoCH"
        j = next((k for k in range(i - 1, max(0, i - LOOK) - 1, -1) if (c[k] - o[k]) * s < 0), None)
        if j is None: continue
        if s > 0: lo_, hi_ = l[j], max(o[j], c[j])
        else: lo_, hi_ = min(o[j], c[j]), h[j]
        fvg = any((h[k - 1] < l[k + 1]) if s > 0 else (l[k - 1] > h[k + 1]) for k in range(j + 1, i))
        out.append((i, s, kind, lo_, hi_, fvg))
    return out


def liq_target(S, i, s, e, risk):
    lst = S["sh"] if s > 0 else S["sl"]
    cands = [px for (cf, px) in lst if cf <= i and ((px - e) * s >= 2 * risk)]
    if not cands: return None
    return min(cands) if s > 0 else max(cands)


def trade(S, st, ent, ex):
    i, s, kind, lo_, hi_, fvg = st
    o, h, l, c, ev = S["o"], S["h"], S["l"], S["c"], S["ev"]; n = len(c)
    edge = hi_ if s > 0 else lo_
    e = edge if ent == "edge" else (lo_ + hi_) / 2
    stop = lo_ if s > 0 else hi_
    risk = abs(e - stop)
    if risk / e < MINRISK: return None
    tp = None
    if ex in ("2R", "3R"): tp = e + s * float(ex[0]) * risk
    elif ex == "liq":
        tp = liq_target(S, i, s, e, risk)
        if tp is None: return None
    k = None; ext = h[i] if s > 0 else l[i]                    # leg: 임펄스가 만든 끝(고점/저점) = 되돌림 뒤 목표 유동성
    for m in range(i + 1, min(n, i + 1 + W)):
        if (s > 0 and l[m] <= e) or (s < 0 and h[m] >= e): k = m; break
        ext = max(ext, h[m]) if s > 0 else min(ext, l[m])
        if tp is not None and ((s > 0 and h[m] >= tp) or (s < 0 and l[m] <= tp)): return None      # 목표 먼저 → 놓침
        if (s > 0 and c[m] < stop) or (s < 0 and c[m] > stop): return None
    if k is None: return None
    fill = min(o[k], e) if s > 0 else max(o[k], e)
    if (fill - stop) * s <= 0: return None
    if ex == "leg":
        tp = ext
        if (tp - fill) * s < 1.5 * abs(fill - stop): return None          # 손익비 1.5 미만이면 안 들어감
    if tp is not None and ((s > 0 and h[k] >= tp) or (s < 0 and l[k] <= tp)): return None   # 체결 봉에 목표도 닿음 = 순서 모름 → 빼고 셈
    risk = abs(fill - stop); st_ = stop; be = False; x = None; j = k
    for j in range(k, min(n, k + MAXH)):
        if (s > 0 and l[j] <= st_) or (s < 0 and h[j] >= st_):
            x = (min(o[j], st_) if s > 0 else max(o[j], st_)) if j > k else st_; break
        if tp is not None and j > k and ((s > 0 and h[j] >= tp) or (s < 0 and l[j] <= tp)): x = tp; break   # 체결 봉에선 익절 안 침(순서 모름 → 보수적)
        if ex == "trail":
            if not be and (h[j] - fill if s > 0 else fill - l[j]) >= risk: be = True; st_ = fill
            if j > k and ev[j] == -2 * s: x = c[j]; break
    if x is None: x = c[j]
    R = (x - fill) * s / risk - 2 * FEE * fill / risk
    return dict(t=S["t"][k], s=s, kind=kind, R=R, bars=j - k + 1, risk=risk / fill)


def run():
    SS = {s: prep(s) for s in SYMS}
    ST = {s: setups(S) for s, S in SS.items()}
    rows, allT = [], {}
    for ev_, flt, ent, ex in product(("BOS", "CHoCH", "both"), ("none", "fvg", "htf", "fvg+htf"), ("edge", "mid"), ("2R", "3R", "liq", "trail", "leg")):
        T = []
        for sym, S in SS.items():
            busy = -1
            for st in ST[sym]:
                i, s, kind, lo_, hi_, fvg = st
                if i < busy: continue
                if ev_ != "both" and kind != ev_: continue
                if "fvg" in flt and not fvg: continue
                if "htf" in flt and S["tr4"][i] != s: continue
                r = trade(S, st, ent, ex)
                if r: r["sym"] = sym; T.append(r); busy = S["t"].get_loc(r["t"]) + r["bars"]
        T = pd.DataFrame(T)
        if len(T) == 0: continue
        A, Bq = T[T.t < CUT], T[T.t >= CUT]
        key = f"{ev_}|{flt}|{ent}|{ex}"; allT[key] = T
        rows.append(dict(key=key, ev=ev_, flt=flt, ent=ent, ex=ex, n=len(T), win=(T.R > 0).mean(), avgR=T.R.mean(),
                         IS_n=len(A), IS_R=A.R.mean() if len(A) else np.nan, OOS_n=len(Bq), OOS_R=Bq.R.mean() if len(Bq) else np.nan,
                         coins_pos=sum(g.R.mean() > 0 for _, g in T.groupby("sym")), risk_med=T.risk.median() * 100))
    return pd.DataFrame(rows), allT


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    R, allT = run()
    R.to_csv(Path(__file__).parent / "book_ob_grid.csv", index=False)
    print("변형", len(R))
    print("\n=== IS(앞 1년)로 고른 상위 10 (IS 거래 ≥ 60) ===")
    top = R[R.IS_n >= 60].sort_values("IS_R", ascending=False).head(10)
    print(top.round(3).to_string(index=False))
    print("\n=== 차원별 평균 (전 변형, 거래당 R) ===")
    for col in ("ev", "flt", "ent", "ex"):
        print(R.groupby(col)[["IS_R", "OOS_R"]].mean().round(3).to_string(), "\n")
    pd.to_pickle(allT, Path("/tmp/book_ob_trades.pkl"))
