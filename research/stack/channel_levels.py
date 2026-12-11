"""형 질문 (12/11): 채널 안을 피보나치 비율로 나눈 선 vs 같은 간격(1:1)으로 나눈 선 — 과거에 어느 쪽 선에서 가격이 더 잘 반응했나?
채널 자동 그리기(좌우 5봉 스윙, 확정된 점만 사용):
  하락 채널 = 최근 확정 고점 2개(뒤가 더 낮음) → 0선, 그 사이 최저점 → 1선 / 상승 채널 = 저점 2개(뒤가 더 높음) + 사이 최고점
  채널이 확정된 뒤(두 번째 점 + 5봉) 다음 72봉 동안만 봄. 겹치면 새 채널로 교체.
선 종류 (안쪽 7개씩 같은 개수로 비교):
  피보   : 0 · 0.236 · 0.382 · 0.5 · 0.618 · 0.786 · 1
  같은간격: 0 · 1/6 · 2/6 · 3/6 · 4/6 · 5/6 · 1
  무작위 : 0·1 + 0~1 사이 무작위 5개 (200번 평균) = 기준선
  바깥선 : 피보 연장 −0.618·1.618·2.618 vs 같은 폭 복사 −1·2·3 (형 첫 번째 그림 방식)
'반응' = 선에 닿은 봉(직전 종가는 한쪽에 있고 이번 봉이 선 ±0.03폭 안까지 옴) 뒤 24봉 안에
  왔던 쪽으로 0.15폭 되돌아감(받침/막힘) vs 반대쪽으로 0.15폭 넘어가 종가 마감(돌파) 중 먼저 일어난 것."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
H = Path(__file__).parent / "data"
K, WIN, TOL, MOVE, LOOK = 5, 72, 0.03, 0.15, 24

def channels(d):
    h, l = d.h.values, d.l.values; n = len(d); out = []
    ph = [i for i in range(K, n-K) if h[i] == h[i-K:i+K+1].max()]
    pl = [i for i in range(K, n-K) if l[i] == l[i-K:i+K+1].min()]
    for a, b in zip(ph, ph[1:]):
        if h[b] < h[a]:
            m = a + int(np.argmin(l[a:b+1])); out.append((b + K, a, b, m, h[a], h[b], l[m]))
    for a, b in zip(pl, pl[1:]):
        if l[b] > l[a]:
            m = a + int(np.argmax(h[a:b+1])); out.append((b + K, a, b, m, l[a], l[b], h[m]))
    out.sort(); return out

def react(d, chs, levels):
    h, l, c = d.h.values, d.l.values, d.c.values; n = len(d)
    hit = brk = 0
    for idx, (t0, a, b, m, ya, yb, ym) in enumerate(chs):
        t1 = min(n - 1, t0 + WIN, chs[idx+1][0] if idx + 1 < len(chs) else n)
        slope = (yb - ya) / (b - a); base = lambda i: ya + slope * (i - a); W = ym - base(m)
        if abs(W) < 1e-9: continue
        for i in range(t0 + 1, t1):
            for L in levels:
                y = base(i) + L * W; yp = base(i-1) + L * W
                side = np.sign(c[i-1] - yp)                         # +1 = 선 위쪽(가격 기준)에서 옴
                if side == 0: continue
                band = TOL * abs(W)
                touched = (l[i] <= y + band) if side > 0 else (h[i] >= y - band)
                crossed_prev = (side > 0 and l[i-1] <= yp + band) or (side < 0 and h[i-1] >= yp - band)
                if not touched or crossed_prev: continue
                res = 0
                for j in range(i, min(n, i + LOOK)):
                    yj = base(j) + L * W; mv = MOVE * abs(W)
                    if side > 0:
                        if c[j] < yj - mv: res = -1; break
                        if h[j] > yj + mv and j > i: res = 1; break
                    else:
                        if c[j] > yj + mv: res = -1; break
                        if l[j] < yj - mv and j > i: res = 1; break
                if res == 1: hit += 1
                elif res == -1: brk += 1
    return hit, brk

if __name__ == "__main__":
    sets = {"피보(안쪽)": [0.236, 0.382, 0.5, 0.618, 0.786], "같은간격(안쪽)": [1/6, 2/6, 3/6, 4/6, 5/6],
            "경계 0·1": [0, 1], "피보 연장(바깥)": [-0.618, 1.618, 2.618], "같은폭 복사(바깥)": [-1, 2, 3]}
    rng = np.random.default_rng(1); rows = []
    for sym in ["BTCUSDT", "ETHUSDT", "SOLUSDT"]:
        d = pd.read_pickle(H / f"k_{sym}_1h.pkl").reset_index(drop=True)
        chs = channels(d)
        for name, lv in sets.items():
            hh, bb = react(d, chs, lv); rows.append(dict(코인=sym[:3], 선=name, 닿음=hh + bb, 반응률=hh / max(1, hh + bb)))
        rs = []
        for _ in range(40):
            hh, bb = react(d, chs, list(rng.uniform(0.05, 0.95, 5))); rs.append(hh / max(1, hh + bb))
        rows.append(dict(코인=sym[:3], 선="무작위(안쪽)", 닿음=None, 반응률=float(np.mean(rs)), sd=float(np.std(rs))))
        rs = []
        for _ in range(40):
            hh, bb = react(d, chs, list(rng.choice([-1, 1]) * 0 + rng.uniform(-1.5, 3.0, 3))); rs.append(hh / max(1, hh + bb))
        rows.append(dict(코인=sym[:3], 선="무작위(바깥 포함)", 닿음=None, 반응률=float(np.mean(rs)), sd=float(np.std(rs))))
        print(sym, "채널", len(chs), flush=True)
    T = pd.DataFrame(rows); T["반응률"] = (T.반응률 * 100).round(1); T["sd"] = (T.get("sd") * 100).round(1)
    print(T.to_string(index=False))
    T.to_csv(Path(__file__).parent / "channel_levels.csv", index=False)
