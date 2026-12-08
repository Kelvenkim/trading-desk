"""
형 가설 D 모의 계좌 — ETH 1시간봉 '피보나치 되돌림 + RSI 40~60 + MACD 추세' (12/8 형 요청, 2달 시험: 2026-12-08 ~ 2027-02-08)
가상 $10,000, 레버리지 없음(1배, 계좌 전액 1포지션). 매시간 .github/workflows/ob.yml에서 밀린 봉까지 순서대로 처리.
규칙 (형 설명을 숫자로 옮긴 것 — research/eth_fib/eth_fib.py와 같음):
  추세(MACD 12/26/9): MACD > 시그널 & MACD > 0 → 롱만 / MACD < 시그널 & MACD < 0 → 숏만
  피보나치: 최근 50봉 고점·저점 기준, 롱은 종가가 고점에서 0.382~0.618 되돌린 구간, 숏은 저점에서 0.382~0.618 반등한 구간
  RSI(14) 40~60 → 다음 봉 시가 진입 · 익절 +15% · 손절 −9% (같은 봉에 둘 다 닿으면 손절) · 한 번에 1개 · 비용 왕복 0.1%
2년 시험(ETH 1시간봉, 12/8): 48번 거래당 −0.35%, 승률 38%, 무작위 진입과 차이 없음 — 형 요청으로 그대로 시험
"""
import json, sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/us/ethfib_paper.json"
END = pd.Timestamp("2027-02-08T00:00:00Z")
TP, SL, COST, N = 0.15, 0.09, 0.001, 50


def now():
    return datetime.now(timezone.utc)


def say(S, text):
    S["chat"].append({"at": now().isoformat(timespec="seconds"), "who": "claude", "text": text}); S["chat"] = S["chat"][-300:]


def bars():
    d = yf.Ticker("ETH-USD").history(period="60d", interval="1h").dropna()
    d.index = d.index.tz_convert("UTC"); d.columns = [c.lower() for c in d.columns]
    d = d[d.index + pd.Timedelta(hours=1) <= pd.Timestamp(now())]
    return d[["open", "high", "low", "close"]]


def sig(d):
    c = d.close
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean(); ms = macd.ewm(span=9, adjust=False).mean()
    dl = c.diff(); u = dl.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean(); v = (-dl.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rsi = 100 - 100 / (1 + u / v)
    hi, lo = d.high.rolling(N).max(), d.low.rolling(N).min(); r = hi - lo
    s = pd.Series(0, index=d.index)
    ok = (rsi >= 40) & (rsi <= 60)
    s[(macd > ms) & (macd > 0) & ok & (c <= hi - 0.382 * r) & (c >= hi - 0.618 * r)] = 1
    s[(macd < ms) & (macd < 0) & ok & (c >= lo + 0.382 * r) & (c <= lo + 0.618 * r)] = -1
    return s, rsi, macd, ms


def run():
    S = json.loads(OUT.read_text()) if OUT.exists() else None
    d = bars(); s, rsi, macd, ms = sig(d); t = d.index
    if not S:
        S = {"start": "2026-12-08", "end": "2027-02-08", "cash": 10000.0, "pos": None, "trades": [], "chat": [], "eq": [],
             "last": str(t[-2]), "rule": "ETH 1시간봉 · MACD 추세 쪽 · 피보 0.382~0.618 구간 · RSI 40~60 · 익절 +15% / 손절 −9% · 1배 전액"}
        say(S, "── 형 가설 D 계좌 개설 · ETH 1시간봉 피보+RSI+MACD · 가상 $10,000 · 2달(~2/8) ──")
    last = pd.Timestamp(S["last"])
    for i in range(len(d)):
        if t[i] <= last:
            continue
        o, h, l, c = d.open.iat[i], d.high.iat[i], d.low.iat[i], d.close.iat[i]
        p = S["pos"]
        if p and p.get("pending"):                     # 직전 봉 신호 → 이 봉 시가 진입
            p.update(pending=False, entry=float(o), at=str(t[i]), tp=float(o * (1 + TP * p["side"])), sl=float(o * (1 - SL * p["side"])))
            p["qty"] = S["cash"] / o
            say(S, f"{'롱' if p['side'] == 1 else '숏'} 진입 ${o:,.0f} · 익절 ${p['tp']:,.0f} · 손절 ${p['sl']:,.0f}")
        if p and not p.get("pending"):
            side = p["side"]
            hit_sl = l <= p["sl"] if side == 1 else h >= p["sl"]
            hit_tp = h >= p["tp"] if side == 1 else l <= p["tp"]
            if hit_sl or hit_tp:
                ret = (-SL if hit_sl else TP) - COST
                usd = S["cash"] * ret; S["cash"] += usd
                S["trades"].append(dict(side=side, in_at=p["at"], out_at=str(t[i]), entry=p["entry"], exit=p["sl"] if hit_sl else p["tp"],
                                        ret=round(ret, 4), usd=round(usd, 2), why="손절 −9%" if hit_sl else "익절 +15%"))
                say(S, f"{'손절' if hit_sl else '익절'} · {ret * 100:+.1f}% (${usd:+,.0f}) · 계좌 ${S['cash']:,.0f}")
                S["pos"] = None; p = None
        if not S["pos"] and t[i] < END and s.iat[i] != 0:
            S["pos"] = {"side": int(s.iat[i]), "pending": True, "sig_at": str(t[i]), "rsi": round(float(rsi.iat[i]), 1), "macd": round(float(macd.iat[i] - ms.iat[i]), 2)}
        S["last"] = str(t[i])
    pc = float(d.close.iat[-1]); p = S["pos"]
    eq = S["cash"] + (S["cash"] * (pc / p["entry"] - 1) * p["side"] if p and not p.get("pending") else 0)
    S["eq_now"] = round(eq, 2); S["px"] = pc; S["updated"] = now().isoformat(timespec="seconds")
    S["now"] = {"rsi": round(float(rsi.iat[-1]), 1), "macd_minus_signal": round(float(macd.iat[-1] - ms.iat[-1]), 2), "macd": round(float(macd.iat[-1]), 2)}
    S["eq"] = (S["eq"] + [[S["updated"][:13], round(eq, 2)]])[-2000:]
    OUT.write_text(json.dumps(S, ensure_ascii=False, separators=(",", ":")))
    print("ethfib", S["eq_now"], S["pos"], len(S["trades"]))


if __name__ == "__main__":
    run()
