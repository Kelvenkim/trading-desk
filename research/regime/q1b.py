# -*- coding: utf-8 -*-
"""Q1 후속: 눈에 띈 것 확인 — 15m B + 거래량, 1h R3. 숫자 바꿔도 버티나 / 무작위 대비 / 손절폭 효과인지"""
import sys, json, numpy as np, pandas as pd
from common import *
SYM=sys.argv[1] if len(sys.argv)>1 else "ETHUSDT"
m=load_1m(SYM); reg,P=daily_regime(m,3); out={}
for iv,rule,bph,emaN in [("15m","15min",4,200),("1h","1h",1,50)]:
    df=bars(m,rule); sigs,ind=make_signals(df); c=df.c.values; v=df.v.values
    ema=pd.Series(c).ewm(span=emaN,adjust=False).mean().values
    vavg=pd.Series(v).rolling(20).mean().shift(1).values
    regv=df.t.dt.floor("D").map(reg).fillna(0).astype(int).values
    for s in sigs: i=s["i"]; s["_x"]=dict(reg=regv[i],ema=1 if c[i]>ema[i] else -1,vr=v[i]/vavg[i] if vavg[i]>0 else 0)
    mid=df.t.min()+(df.t.max()-df.t.min())/2; hold=24*bph
    def row(tr):
        d={}
        for yr,t in [("1년차",tr[tr.t<mid]),("2년차",tr[tr.t>=mid])]:
            if len(t)==0: d[yr]={"n":0}; continue
            mb,p95=rand_bench(df,t,reps=150,hold=hold)
            d[yr]=dict(**summ(t),총R_수수료전=round(float(t.r_gross.mean()),3),손절폭중앙=round(float(t.risk_pct.median()*100),2),무작위평균=round(mb,3),무작위상위5=round(p95,3))
        return d
    for typ in (["B","ABC"] if iv=="15m" else ["ABC","A"]):
        ss=[s for s in sigs if typ=="ABC" or s["typ"]==typ]
        cfgs={"전체":lambda s:True}
        if iv=="15m":
            for th in [1.2,1.5,2.0,3.0]: cfgs[f"거래량≥{th}"]=(lambda th: lambda s:s["_x"]["vr"]>=th)(th)
        else:
            cfgs["R3"]=lambda s: not (s["_x"]["reg"]!=0 and s["side"]==-s["_x"]["reg"])
            for N in [2,4]:
                rN,_=daily_regime(m,N); rv=df.t.dt.floor("D").map(rN).fillna(0).astype(int).values
                cfgs[f"R3 (POC {N}일)"]=(lambda rv: lambda s: not (rv[s["i"]]!=0 and s["side"]==-rv[s["i"]]))(rv)
        for nm,fn in cfgs.items():
            for S in ["S1","S2"]:
                tr=simulate(df,ss,ind,fn,S=S,cost=0.001,bars_per_h=bph)
                k=f"{iv}|{typ}|{nm}|{S}"; out[k]=row(tr)
                print(k, {y:{kk:out[k][y].get(kk) for kk in ["n","평균R","총R_수수료전","손절폭중앙","무작위평균","무작위상위5","t"]} for y in out[k]})
json.dump(out,open(f"q1b_{SYM}.json","w"),ensure_ascii=False,indent=1)
