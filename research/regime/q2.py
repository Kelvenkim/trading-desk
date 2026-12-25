# -*- coding: utf-8 -*-
"""Q2 구조 레벨(15분봉 피벗 고점·저점)은 가짜 레벨보다 더 버티나? 손절을 바로 너머에 두면 얼마나 털리나?
피벗: 15분봉 좌우 8봉 최고/최저 (bt.py와 같음), 확인 시점(오른쪽 8봉 뒤)부터 7일간 추적
닿음: 1분봉이 레벨 ±0.01% 안. 다음 닿음은 레벨에서 0.3% 이상 멀어졌다가 다시 올 때 (최대 4번째까지)
판정: 닿은 뒤 60분 종가가 원래 쪽이면 '버팀', 아니면 '뚫림' → 뚫리면 추적 끝
털림 깊이: 닿은 뒤 60분 동안 레벨 너머로 최대 몇 % 나갔나
가짜 레벨: 같은 피벗을 ±0.3~1.0% 옮긴 가격 (같은 시점부터 추적) 5세트
"""
import sys, json, numpy as np, pandas as pd
from common import *
SYM=sys.argv[1] if len(sys.argv)>1 else "ETHUSDT"
m=load_1m(SYM); t1=m.t.values; h1=m.h.values; l1=m.l.values; c1=m.c.values; n1=len(m)
q=bars(m,"15min"); K=8
qh=q.h.values; ql=q.l.values; qt=q.t.values
piv=[]
for p in range(K,len(q)-K):
    w=slice(p-K,p+K+1)
    if qh[p]==qh[w].max(): piv.append((p,1,qh[p]))    # 저항
    if ql[p]==ql[w].min(): piv.append((p,-1,ql[p]))   # 지지
mid=m.t.min()+(m.t.max()-m.t.min())/2
TOL=1e-4; AWAY=0.003; W=7*1440; H=60
def track(start, side, L):
    """side=1 저항(아래에서 접근), -1 지지. 반환: [(k, 버팀, 너머최대%)]"""
    end=min(start+W,n1-H-1); i=start; out=[]; k=0; need_away=False
    # 시작 시점에 이미 너머면 제외
    if (c1[start]-L)*side>=0: return out
    while i<end and k<4:
        seg_h=h1[i:end]; seg_l=l1[i:end]
        if need_away:
            away=np.where((L-seg_l)*1>=L*AWAY)[0] if side==1 else np.where((seg_h-L)>=L*AWAY)[0]
            if len(away)==0: break
            i=i+away[0]; need_away=False; continue
        hit=np.where(seg_h>=L*(1-TOL))[0] if side==1 else np.where(seg_l<=L*(1+TOL))[0]
        if len(hit)==0: break
        j=i+hit[0]; k+=1
        beyond=((h1[j:j+H].max()-L)/L*100) if side==1 else ((L-l1[j:j+H].min())/L*100)
        held=(c1[j+H]-L)*side<0
        out.append((k,bool(held),float(max(beyond,0)),j))
        if not held: break
        i=j+H; need_away=True
    return out
rng=np.random.default_rng(3)
def run(shift_sets):
    rows=[]
    for (p,side,L) in piv:
        tconf=qt[p+K]+np.timedelta64(15,"m")
        start=int(np.searchsorted(t1,tconf))
        if start>=n1-H-2: continue
        for sid,mult in shift_sets(side):
            for (k,held,bey,j) in track(start,side,L*mult):
                rows.append(dict(set=sid,k=k,held=held,beyond=bey,y2=bool(t1[j]>=np.datetime64(mid))))
    return pd.DataFrame(rows)
real=run(lambda side:[("진짜",1.0)])
def fk(side):
    out=[]
    for s in range(5):
        u=rng.uniform(0.003,0.01)*rng.choice([-1,1]); out.append((f"가짜{s}",1+u))
    return out
fake=run(fk)
res={}
for nm,d in [("진짜",real),("가짜",fake)]:
    for yr in [False,True]:
        x=d[d.y2==yr]; key=f"{nm}|{'2년차' if yr else '1년차'}"
        r={"닿음수":len(x),"60분버팀%":round(x.held.mean()*100,1)}
        for k in [1,2,3,4]:
            xx=x[x.k==k]; r[f"{k}번째 버팀%"]=round(xx.held.mean()*100,1) if len(xx) else None; r[f"{k}번째 n"]=len(xx)
        # 털림: 버틴 경우 중에서 너머로 d% 이상 나갔던 비율 (= 손절을 d% 너머에 뒀으면 털렸을 비율)
        for dd in [0.05,0.1,0.2,0.3,0.5,1.0]:
            r[f"버텼는데 {dd}%↑ 나감"]=round((x[x.held].beyond>=dd).mean()*100,1)
            r[f"전체 {dd}%↑ 나감"]=round((x.beyond>=dd).mean()*100,1)
        res[key]=r; print(key,r)
json.dump(res,open(f"q2_{SYM}.json","w"),ensure_ascii=False,indent=1)
