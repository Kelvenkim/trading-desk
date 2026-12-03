"""12/4: 크기 계산용 손절폭 최소값(F)을 실제 오더블록 거래에 적용하면 $ 결과가 어떻게 되나.
손절 위치·진입은 그대로, 크기만 dist/max(dist,F) 배로 줄어든다고 근사 (수수료·노출 한도 변화 무시)."""
import json
for f in ['ob_paper', 'coin_ob', 'lev10_ob', 'amd_paper', 'coin_amd']:
    tr = json.load(open(f'data/us/{f}.json'))['journal']
    rp = lambda t: t.get('risk_pct') or 1
    row = [f"{f}: {len(tr)}번 지금 ${sum(t['pnl'] for t in tr):+.0f} (최악 ${min(t['pnl'] for t in tr):.0f})"]
    for F in (0.1, 0.2, 0.3, 0.5):
        v = [t['pnl'] * min(1, rp(t) / F) for t in tr]
        row.append(f"최소 {F}%: ${sum(v):+.0f} (최악 ${min(v):.0f})")
    print(" | ".join(row))
