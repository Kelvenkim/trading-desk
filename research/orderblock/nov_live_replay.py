"""기존 오더블록 계좌(scripts/ob_paper.py) 규칙 그대로 11월 다시 돌리기 (11/29 형: '우리가 기존에 했던 방식은?')
라이브 코드를 그대로 불러 쓰고, 시세만 바이낸스 1시간봉으로 바꿈. 11/29 버그 수정(시가가 손절가 밖이면 진입 안 함) 반영된 상태.
돈 조건은 형이 정한 것: 1,000만원 · 1회 손실 20만원(2%) · 레버리지 LEV배(기본 1)
python research/orderblock/nov_live_replay.py [LEV]"""
import sys, json, tempfile
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / "scripts"))
import ob_paper as M
import formula_rules as FR

LEV = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
START = pd.Timestamp("2026-11-01", tz="Asia/Seoul").tz_convert("UTC")
BN = {s: pd.read_parquet(ROOT / f"research/orderblock/data/bn/{s[:3]}USDT_1h.parquet") for s in M.SYMS}
M.bars = lambda sym, iv, period: BN[sym][["open", "high", "low", "close", "volume"]]
_p = FR.params
FR.params = lambda name: {**_p(name), "risk": 0.02, "maxE": LEV}
out = Path(tempfile.mkdtemp()) / "ob.json"; M.OUT = out
last = (START - pd.Timedelta(hours=1)).isoformat()
out.write_text(json.dumps({"start": "2026-11-01", "cash": 10_000_000.0, "pos": {}, "pend": {}, "journal": [], "chat": [], "eq": [],
                           "last": {s: last for s in M.SYMS}}))
M.run()
S = json.loads(out.read_text())
J = pd.DataFrame(S["journal"])
C = J[J.R.notna()] if "R" in J else J.iloc[:0]
print(f"\n=== 기존 OB 방식 · 11월 · 레버리지 {LEV:g}배")
print(f"거래 {len(C)}번(보유 중 {len(J) - len(C)}) · 승률 {(C.pnl > 0).mean():.0%} · 합계 {C.pnl.sum():+,.0f}원 · 잔고 {S['eq_now']:,.0f}원 · 거래당 {C.R.mean():+.2f}R")
print("1회 손절 평균 %+.0f원 · 이긴 거래 평균 %+.0f원" % (C[C.pnl < 0].pnl.mean(), C[C.pnl > 0].pnl.mean()))
print("포지션 크기 중앙 %.0f만원 · 손절폭 중앙 %.2f%%" % (J["size"].median() / 1e4, J.risk_pct.median()))
J["ratio"] = J.ob.map(lambda o: o["ratio"])
for k, g in C.assign(real=C.index.map(lambda i: J.loc[i, "ratio"] >= 1)).groupby("real"):
    print(("진짜 OB(②≥①)" if k else "가짜 OB(②<①)"), len(g), "번", f"{g.pnl.sum():+,.0f}원", f"승률 {(g.pnl > 0).mean():.0%}")
for k, g in C.groupby("sym"): print("  ", k[:3], len(g), f"{g.pnl.sum():+,.0f}원")
print(C.why_out.str.split(" ").str[0].value_counts().to_string())
J.drop(columns=["why_in", "feedback"], errors="ignore").to_csv(ROOT / f"research/orderblock/nov_live_replay_lev{LEV:g}.csv", index=False)
