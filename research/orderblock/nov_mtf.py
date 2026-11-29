"""11월 백테스트 — 1시간봉 OB/FVG 구역 안에서 1·5·15분봉 OB로 매매 (11/29 형 조건)

1시간봉 구역 (그 봉이 닫힌 뒤부터 사용)
  OB : ① 반대색 캔들 → ② 같은 방향 캔들, ② 몸통 ≥ ① 몸통 × 2  → 구역 = ① 캔들 고가~저가
  FVG: 1번 캔들과 3번 캔들 사이 빈 곳 (상승: 1번 고가 < 3번 저가)
  구역이 끝나는 때: 1시간봉 종가가 구역 반대편 밖에서 마감 / 72시간 지남
작은 봉(1·5·15분) 진입
  상승 구역 안에서: ① 음봉 → ② 양봉, ② 몸통 ≥ ① 몸통 × 2, ① 캔들이 구역과 겹침 → 롱 (숏은 반대)
  진입 = ② 다음 봉 시가 (시장가)
  손절 = 롱이면 ① 저가 / 숏이면 ① 고가 (오더블록 끝)
  익절 = 롱이면 진입가 위 가장 가까운 1시간봉 스윙 고점(앞뒤 3봉, 확정된 것, 최근 7일) / 숏이면 아래 스윙 저점
         → 그 위에 손절 물량(유동성)이 쌓인 자리. 없으면 진입 안 함
돈
  시작 1,000만원 · 1회 최대 손실 20만원(수수료 포함해서 맞춤) · 레버리지 10배(포지션 합계 ≤ 잔고 × 10)
  수수료 한쪽 0.05% · 같은 봉에서 손절·익절 둘 다 닿으면 손절로 침(보수적) · 코인당 한 번에 1포지션
python research/orderblock/nov_mtf.py
"""
from pathlib import Path
import numpy as np, pandas as pd

D = Path(__file__).parent / "data/bn"
SYMS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
START = pd.Timestamp("2026-11-01", tz="Asia/Seoul").tz_convert("UTC")
import os
EQ0, RISK, K = 10_000_000, 200_000, 3
LEV = float(os.environ.get("LEV", "10"))
FEE = float(os.environ.get("FEE", "0.0005"))


def rs(d, rule):
    return d.resample(rule, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()


def zones_1h(h):
    o, hi, lo, c = (h[x].values for x in ("open", "high", "low", "close"))
    t = h.index + pd.Timedelta(hours=1)           # 봉이 닫힌 시각
    Z = []
    for i in range(2, len(h)):
        b0, b1 = abs(c[i - 1] - o[i - 1]), abs(c[i] - o[i])
        for s in (1, -1):
            if (c[i] - o[i]) * s > 0 and (c[i - 1] - o[i - 1]) * s < 0 and b0 > 0 and b1 >= 2 * b0:
                Z.append(dict(kind="OB", s=s, lo=lo[i - 1], hi=hi[i - 1], t0=t[i], i=i))
        if hi[i - 2] < lo[i]:
            Z.append(dict(kind="FVG", s=1, lo=hi[i - 2], hi=lo[i], t0=t[i], i=i))
        if lo[i - 2] > hi[i]:
            Z.append(dict(kind="FVG", s=-1, lo=hi[i], hi=lo[i - 2], t0=t[i], i=i))
    for z in Z:                                    # 끝나는 시각
        end = z["t0"] + pd.Timedelta(hours=72)
        for j in range(z["i"] + 1, len(h)):
            if t[j] > end: break
            if (z["s"] > 0 and c[j] < z["lo"]) or (z["s"] < 0 and c[j] > z["hi"]):
                end = t[j]; break
        z["t1"] = end
    return Z


def pivots_1h(h):
    hi, lo = h.high.values, h.low.values
    P = []
    for p in range(K, len(h) - K):
        conf = h.index[p + K] + pd.Timedelta(hours=1)          # 오른쪽 K봉이 닫혀야 확정
        if hi[p] == hi[p - K:p + K + 1].max(): P.append((conf, 1, hi[p], h.index[p]))
        if lo[p] == lo[p - K:p + K + 1].min(): P.append((conf, -1, lo[p], h.index[p]))
    return pd.DataFrame(P, columns=["conf", "s", "px", "at"])


def target(P, now, s, e):
    q = P[(P.conf <= now) & (P["at"] >= now - pd.Timedelta(days=7)) & (P.s == s)]
    q = q[q.px > e] if s > 0 else q[q.px < e]
    if q.empty: return None
    return q.px.min() if s > 0 else q.px.max()


def run(tf):
    M = {s: pd.read_parquet(D / f"{s}_1m.parquet") for s in SYMS}
    H = {s: rs(m, "1h") for s, m in M.items()}
    Z = {s: zones_1h(h) for s, h in H.items()}
    P = {s: pivots_1h(h) for s, h in H.items()}
    L = {s: (m if tf == "1m" else rs(m, tf.replace("m", "min"))) for s, m in M.items()}
    step = pd.Timedelta(tf.replace("m", "min"))
    # 신호 만들기
    sig = []
    for sym, d in L.items():
        o, hi, lo, c = (d[x].values for x in ("open", "high", "low", "close")); t = d.index
        zs = Z[sym]
        for j in range(1, len(d) - 1):
            tc = t[j] + step                                   # ② 가 닫힌 시각
            if tc < START: continue
            b0, b1 = abs(c[j - 1] - o[j - 1]), abs(c[j] - o[j])
            if b0 <= 0 or b1 < 2 * b0: continue
            s = 1 if c[j] > o[j] else -1
            if (c[j - 1] - o[j - 1]) * s >= 0: continue
            hit = [z for z in zs if z["s"] == s and z["t0"] <= tc < z["t1"] and lo[j - 1] <= z["hi"] and hi[j - 1] >= z["lo"]]
            if not hit: continue
            sig.append(dict(sym=sym, j=j, t=t[j + 1], s=s, stop=lo[j - 1] if s > 0 else hi[j - 1],
                            zone="+".join(sorted({z["kind"] for z in hit}))))
    sig.sort(key=lambda x: x["t"])
    # 매매 (시간 순서로, 잔고·레버리지 한도 공유)
    eq, open_pos, T = EQ0, {}, []
    busy = {s: pd.Timestamp(0, tz="UTC") for s in SYMS}
    for g in sig:
        sym, d = g["sym"], L[g["sym"]]
        if g["t"] < busy[sym]: continue
        # 지금 시각 전에 끝난 포지션 정산
        for k in [k for k, v in open_pos.items() if v["out"] <= g["t"]]:
            eq += open_pos.pop(k)["pnl"]
        k = g["j"] + 1; o, hi, lo, c = (d[x].values for x in ("open", "high", "low", "close"))
        e, s, st = o[k], g["s"], g["stop"]
        if (e - st) * s <= 0: continue                          # 시가가 이미 손절가 밖
        tp = target(P[sym], g["t"], s, e)
        if tp is None: continue
        dist = abs(e - st) / e
        notional = RISK / (dist + 2 * FEE)                      # 손절 시 수수료 포함 20만원
        room = eq * LEV - sum(v["notional"] for v in open_pos.values())
        capped = notional > room
        notional = min(notional, room)
        if notional <= 0: continue
        x, j = None, k
        for j in range(k, len(c)):
            if (s > 0 and lo[j] <= st) or (s < 0 and hi[j] >= st): x, why = st, "손절"; break
            if (s > 0 and hi[j] >= tp) or (s < 0 and lo[j] <= tp): x, why = tp, "익절"; break
        if x is None: x, why = c[-1], "진행 중"
        ret = (x - e) / e * s
        pnl = notional * ret - notional * FEE * 2
        out = d.index[j] + pd.Timedelta(tf.replace("m", "min"))
        T.append(dict(tf=tf, sym=sym[:3], side="롱" if s > 0 else "숏", zone=g["zone"], t_in=g["t"], t_out=out, entry=e, stop=st, tp=tp,
                      rr=abs(tp - e) / abs(e - st), stop_pct=dist * 100, notional=notional, margin=notional / LEV, capped=capped,
                      why=why, R=pnl / RISK, pnl=pnl))
        open_pos[(sym, g["t"])] = dict(out=out, pnl=pnl, notional=notional); busy[sym] = out
    T = pd.DataFrame(T)
    return T


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    allT = []
    for tf in ("1m", "5m", "15m"):
        T = run(tf); allT.append(T)
        T = T.sort_values("t_out"); eq = EQ0 + T.pnl.cumsum(); dd = (eq - eq.cummax()).min()
        print(f"\n=== {tf}  거래 {len(T)} · 승률 {(T.pnl > 0).mean():.0%} · 합계 {T.pnl.sum():+,.0f}원 · 최종 {EQ0 + T.pnl.sum():,.0f}원 · "
              f"최대 낙폭 {dd:+,.0f}원 · 평균 손익비 {T.rr.median():.2f} · 한도 걸림 {T.capped.sum()}")
        print(T.groupby("sym").pnl.agg(["count", "sum"]).round(0).to_string())
        print(T.groupby("side").pnl.agg(["count", "sum"]).round(0).to_string())
        print(T.groupby("zone").pnl.agg(["count", "sum"]).round(0).to_string())
    pd.concat(allT).to_csv(Path(__file__).parent / f"nov_mtf_trades_fee{FEE}_lev{LEV:g}.csv", index=False)
