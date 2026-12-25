# -*- coding: utf-8 -*-
"""Q1 POC 장세 스위치 + Q3 수수료 + Q5 EMA 방향 + Q6 거래량 (규칙은 미리 정함)"""
import sys, os, json, numpy as np, pandas as pd
from common import *
SYM=sys.argv[1] if len(sys.argv)>1 else "ETHUSDT"
m=load_1m(SYM); reg,P=daily_regime(m,3)
RULES={
 "전체(기준)":       lambda s,x: True,
 "R1 추세날·순방향만": lambda s,x: x["reg"]!=0 and s["side"]==x["reg"],
 "R2 박스날만":       lambda s,x: x["reg"]==0,
 "R3 추세날 역방향 빼기": lambda s,x: not (x["reg"]!=0 and s["side"]==-x["reg"]),
 "E1 EMA 순방향만":   lambda s,x: s["side"]==x["ema"],
 "V1 거래량 1.5배↑":  lambda s,x: x["vr"]>=1.5,
 "R3+V1":            lambda s,x: (not (x["reg"]!=0 and s["side"]==-x["reg"])) and x["vr"]>=1.5,
 "E1+V1":            lambda s,x: s["side"]==x["ema"] and x["vr"]>=1.5,
}
res={}; trades={}
for iv,rule,bph,emaN in [("15m","15min",4,200),("1h","1h",1,50)]:
    df=bars(m,rule); sigs,ind=make_signals(df)
    c=df.c.values; ema=pd.Series(c).ewm(span=emaN,adjust=False).mean().values
    v=df.v.values; vavg=pd.Series(v).rolling(20).mean().shift(1).values
    day=df.t.dt.floor("D"); regv=day.map(reg).fillna(0).astype(int).values
    for s in sigs:
        i=s["i"]; s["_x"]=dict(reg=regv[i],ema=1 if c[i]>ema[i] else -1,vr=v[i]/vavg[i] if vavg[i]>0 else 0)
    mid=df.t.min()+(df.t.max()-df.t.min())/2
    for typ in ["A","B","C","ABC"]:
        ss=[s for s in sigs if typ=="ABC" or s["typ"]==typ]
        for rn,fn in RULES.items():
            for S in ["S1","S2"]:
                for cost in [0.001,0.0004]:
                    tr=simulate(df,ss,ind,lambda s:fn(s,s["_x"]),S=S,cost=cost,bars_per_h=bph)
                    if len(tr): tr=tr.sort_values("t").reset_index(drop=True)
                    key=f"{iv}|{typ}|{rn}|{S}|{cost}"
                    y1=tr[tr.t<mid] if len(tr) else tr; y2=tr[tr.t>=mid] if len(tr) else tr
                    res[key]={"1년차":summ(y1),"2년차":summ(y2),"전체":summ(tr)}
                    trades[key]=tr
    # 무작위 비교: 1년차에 좋았던 규칙(ABC·S2·0.1%) 2년차
    print(iv,"done",len(sigs))
json.dump(res,open(os.path.join(HERE,f"q1_{SYM}.json"),"w"),ensure_ascii=False,indent=1)
pd.to_pickle(trades,os.path.join(HERE,f"q1_trades_{SYM}.pkl"))
# 보기
for iv in ["15m","1h"]:
  for typ in ["ABC","A","B","C"]:
    print(f"\n=== {SYM} {iv} {typ}  (S2, 수수료0.1% | 0.04%) 1년차 / 2년차 평균R(n)")
    for rn in RULES:
        a=res[f"{iv}|{typ}|{rn}|S2|0.001"]; b=res[f"{iv}|{typ}|{rn}|S2|0.0004"]
        f=lambda d:f"{d.get('평균R',float('nan')):+.3f}({d.get('n',0)})"
        print(f"{rn:14s} {f(a['1년차'])} {f(a['2년차'])} | {f(b['1년차'])} {f(b['2년차'])}")
