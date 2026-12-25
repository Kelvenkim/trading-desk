# -*- coding: utf-8 -*-
"""형 공식 손절·익절 변형 시험 (논문 근거 후보를 미리 정해두고 시험).

진입 신호는 bt.py 그대로 (A 채널 0선 롱 / B 추세선 이탈 / C 깨진 지지·저항 재확인),
필터는 bt.py가 1년차로 고른 것 그대로. 바꾸는 건 손절·익절만.

손절 (3)
  S1 구조 + 0.2 ATR            (지금 방식)
  S2 구조 + 0.6 ATR            (Osler 2003: 손절은 뻔한 레벨 '바로 너머'에 몰림 → 더 멀리)
  S3 진입가 ± 1.5 ATR          (López de Prado: 변동성 기준 배리어)
익절 (3)
  T1 고정 2R                   (지금 방식)
  T2 다음 레벨 바로 앞          (Osler 2003: 익절 주문은 라운드 넘버·레벨에 몰림 → 그 앞에서 청산)
                               = 진입가에서 1R 너머 첫 레벨(직전 피벗 고점/저점, 50달러 단위) − 0.1 ATR, 최대 4R, 없으면 2R
  T3 2R + 시간 손절            (트리플 배리어 세로선: 4시간 안에 +0.5R 못 가면 종가 청산)
판정: 1년차 평균R로 9개 중 하나 고름 → 2년차에서 지금 방식(S1·T1)과 비교. 무작위 진입 200번과도 비교.
비용 왕복 0.1%, 같은 봉에서 손절·익절 둘 다 닿으면 손절 (보수적).
"""
import os, json, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bt

HERE = os.path.dirname(os.path.abspath(__file__))
COST = 0.001


def levels_after(df, ph, pl, K):
    """각 봉 i에서 '확인된' 피벗 고점·저점 목록 (가격). 확인 시점 = p+K"""
    return [p for p in range(len(df)) if ph[p]], [p for p in range(len(df)) if pl[p]]


def run(df, sigs, rsi, vwap, atr, ph, pl, filt, S, T, iv):
    o, h, l, c = df.o.values, df.h.values, df.l.values, df.c.values
    n = len(df); K = bt.K
    bars_h = 4 if iv == "1h" else 16          # 4시간
    hold = 24 if iv == "1h" else 96            # 최대 24시간
    hi_p = np.array([p for p in range(n) if ph[p]]); lo_p = np.array([p for p in range(n) if pl[p]])
    trades = []; busy = {"A": -1, "B": -1, "C": -1}
    for s in sigs:
        i, side, typ = s["i"], s["side"], s["typ"]
        if i <= busy[typ]: continue
        if "vwap" in filt and (c[i] - vwap[i]) * side <= 0: continue
        if "rsi" in filt and ((side == 1 and rsi[i] > 70) or (side == -1 and rsi[i] < 30)): continue
        j = i + 1
        if j >= n: continue
        if not (h[j] > s["trig"] if side == 1 else l[j] < s["trig"]): continue
        e = max(s["trig"], o[j]) if side == 1 else min(s["trig"], o[j])
        a = atr[i]
        base = s["sl"] + side * 0.2 * a          # bt.py 손절에서 0.2ATR 뺀 구조 자리
        sl = {"S1": base - side * 0.2 * a, "S2": base - side * 0.6 * a, "S3": e - side * 1.5 * a}[S]
        risk = (e - sl) * side
        if risk <= 0 or not (0.0015 <= risk / e <= 0.03): continue
        # 익절
        tp = e + side * 2 * risk
        if T == "T2":
            cand = []
            if side == 1:
                ok = hi_p[(hi_p + K <= i)]
                cand = [h[p] for p in ok[-30:] if h[p] > e + risk]
                rn = np.ceil((e + risk) / 50) * 50; cand.append(rn)
                lv = min(cand); tgt = lv - 0.1 * a
            else:
                ok = lo_p[(lo_p + K <= i)]
                cand = [l[p] for p in ok[-30:] if l[p] < e - risk]
                rn = np.floor((e - risk) / 50) * 50; cand.append(rn)
                lv = max(cand); tgt = lv + 0.1 * a
            rr = (tgt - e) * side / risk
            if rr < 1.0: rr = 2.0          # 레벨이 너무 가까우면(이론상 없음) 2R
            tp = e + side * min(rr, 4.0) * risk
        R_tp = (tp - e) * side / risk
        r = None; k = j
        if (side == 1 and l[j] <= sl) or (side == -1 and h[j] >= sl): r, k = -1.0, j
        else:
            for k in range(j + 1, min(j + hold, n)):
                if (side == -1 and h[k] >= sl) or (side == 1 and l[k] <= sl): r = -1.0; break
                if (side == 1 and h[k] >= tp) or (side == -1 and l[k] <= tp): r = R_tp; break
                if T == "T3" and k - j == bars_h:
                    mfe = ((h[j:k + 1].max() - e) if side == 1 else (e - l[j:k + 1].min())) / risk
                    if mfe < 0.5: r = (c[k] - e) * side / risk; break
            if r is None: r = (c[k] - e) * side / risk
        r -= COST * e / risk
        trades.append(dict(t=df.t[i], typ=typ, side=side, e=e, risk_pct=risk / e, r=r, R_tp=R_tp))
        busy[typ] = k
    return pd.DataFrame(trades)


def rand_bench(df, tr, atr, rng, reps=200, hold=96):
    if len(tr) == 0: return np.nan, np.nan
    o, h, l, c = df.o.values, df.h.values, df.l.values, df.c.values
    n = len(df); lo_i = df.index[df.t >= tr.t.min()][0]; hi_i = min(df.index[df.t <= tr.t.max()][-1], n - hold - 1)
    sides = tr.side.values; rp = tr.risk_pct.values; rt = tr.R_tp.values; ev = []
    for _ in range(reps):
        rs = []
        for m in range(len(tr)):
            j = rng.integers(lo_i, hi_i); sd = sides[m]; e = o[j]; risk = rp[m] * e
            sl = e - sd * risk; tp = e + sd * rt[m] * risk; r = None
            for k in range(j, j + hold):
                if (sd == 1 and l[k] <= sl) or (sd == -1 and h[k] >= sl): r = -1.0; break
                if (sd == 1 and h[k] >= tp) or (sd == -1 and l[k] <= tp): r = rt[m]; break
            if r is None: r = (c[k] - e) * sd / risk
            rs.append(r - COST / rp[m])
        ev.append(np.mean(rs))
    return float(np.mean(ev)), float(np.percentile(ev, 95))


def summ(tr):
    if len(tr) == 0: return dict(n=0)
    eq = tr.r.cumsum()
    return dict(n=len(tr), 승률=round((tr.r > 0).mean() * 100, 1), 평균R=round(tr.r.mean(), 3),
                합계R=round(tr.r.sum(), 1), R_MDD=round((eq - eq.cummax()).min(), 1),
                손절폭중앙=round(tr.risk_pct.median() * 100, 2), 익절R중앙=round(tr.R_tp.median(), 2))


if __name__ == "__main__":
    out = {}; rng = np.random.default_rng(7)
    combos = [(S, T) for S in ["S1", "S2", "S3"] for T in ["T1", "T2", "T3"]]
    for iv in ["15m", "1h"]:
        df = pd.read_pickle(os.path.join(HERE, "data", f"ETHUSDT_{iv}.pkl")).reset_index(drop=True)
        if iv == "1h": bt.K = 8
        atr, rsi, vwap, ph, pl = bt.indicators(df)
        sigs = bt.signals(df, atr, rsi, vwap, ph, pl)
        mid = df.t.min() + (df.t.max() - df.t.min()) / 2
        prev = json.load(open(os.path.join(HERE, f"result_{iv}.json")))
        out[iv] = {"기간": f"{df.t.min():%Y-%m-%d} ~ {df.t.max():%Y-%m-%d}"}
        for typ in "ABC":
            filt = prev["결과"][typ]["선택"]["필터"]
            ss = [s for s in sigs if s["typ"] == typ]
            res = {}
            for S, T in combos:
                tr = run(df, ss, rsi, vwap, atr, ph, pl, filt, S, T, iv)
                y1, y2 = tr[tr.t < mid], tr[tr.t >= mid]
                res[f"{S}{T}"] = {"1년차": summ(y1), "2년차": summ(y2), "_tr": tr}
            ok = {k: v for k, v in res.items() if v["1년차"].get("n", 0) >= 20}
            pick = max(ok, key=lambda k: ok[k]["1년차"]["평균R"]) if ok else "S1T1"
            y2p = res[pick]["_tr"]; y2p = y2p[y2p.t >= mid]
            m, p95 = rand_bench(df, y2p, atr, rng, hold=24 if iv == "1h" else 96)
            out[iv][typ] = {"필터": filt,
                            "표": {k: {"1년차": v["1년차"], "2년차": v["2년차"]} for k, v in res.items()},
                            "1년차로 고른 것": pick,
                            "2년차: 고른 것": res[pick]["2년차"], "2년차: 지금 방식 S1T1": res["S1T1"]["2년차"],
                            "고른 것 무작위 평균R": round(m, 3), "무작위 상위5%": round(p95, 3)}
            print(iv, typ, filt, "pick", pick, res[pick]["1년차"].get("평균R"), "->", res[pick]["2년차"], "| base", res["S1T1"]["2년차"], "| rand", round(m, 3), round(p95, 3))
    json.dump(out, open(os.path.join(HERE, "result_sltp.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    # 2년 전체 9개 평균 표 (유형 합산)
