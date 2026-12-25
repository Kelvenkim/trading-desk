# -*- coding: utf-8 -*-
"""Q7 POC 장세별 15분 자기상관 — BTC에서도 나오나 (ETH 결과 재확인 포함)"""
import sys, json, numpy as np, pandas as pd
from common import *
out={}
for SYM in ["ETHUSDT","BTCUSDT"]:
    m=load_1m(SYM); q=bars(m,"15min"); r=np.log(q.c).diff().values; d=q.t.dt.floor("D")
    mid=q.t.min()+(q.t.max()-q.t.min())/2
    for N in [2,3,4]:
        reg,_=daily_regime(m,N); st=d.map(reg).fillna(0).astype(int).values
        for yr,mk in [("1년차",(q.t<mid).values),("2년차",(q.t>=mid).values)]:
            for nm,sel in [("추세",st!=0),("없음",st==0)]:
                idx=np.where(mk&sel)[0]; idx=idx[(idx>1)&(idx<len(r)-1)]
                # 같은 날 안에서 이어지는 쌍만
                same=(d.values[idx]==d.values[idx+1]); a=r[idx][same]; b=r[idx+1][same]
                ok=~(np.isnan(a)|np.isnan(b)); cc=float(np.corrcoef(a[ok],b[ok])[0,1])
                out[f"{SYM} POC{N}일 {yr} {nm}"]={"n":int(ok.sum()),"lag1":round(cc,4),"유의선":round(2/np.sqrt(ok.sum()),4)}
for k,v in out.items(): print(k,v)
json.dump(out,open("q7.json","w"),ensure_ascii=False,indent=1)
