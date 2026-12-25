# -*- coding: utf-8 -*-
"""Q4 한국 시간대별: 변동성, 15분봉 자기상관, 우리 신호 성적 (4시간 단위)"""
import sys, json, numpy as np, pandas as pd
from common import *
SYM=sys.argv[1] if len(sys.argv)>1 else "ETHUSDT"
m=load_1m(SYM); q=bars(m,"15min"); q["r"]=np.log(q.c).diff(); q["kst"]=(q.t+pd.Timedelta(hours=9)).dt.hour
mid=q.t.min()+(q.t.max()-q.t.min())/2; out={"시간별":{}, "신호":{}}
q["r_next"]=q.r.shift(-1)
for hr in range(24):
    x=q[q.kst==hr]
    out["시간별"][hr]={"15분 평균 변동폭%":round(float(x.r.abs().mean()*100),3),
                     "거래량(평균 대비)":round(float(x.v.mean()/q.v.mean()),2)}
blk=lambda hr:f"{(hr//4)*4:02d}~{(hr//4)*4+4:02d}시"
q["blk"]=q.kst.map(blk)
for b in sorted(q.blk.unique()):
    for yr,mk in [("1년차",q.t<mid),("2년차",q.t>=mid)]:
        x=q[mk&(q.blk==b)].dropna()
        out["시간별"][f"{b} {yr} lag1"]=round(float(np.corrcoef(x.r,x.r_next)[0,1]),4)
tr=pd.read_pickle(f"q1_trades_{SYM}.pkl")
for key in ["15m|ABC|전체(기준)|S2|0.001","15m|B|V1 거래량 1.5배↑|S2|0.001","1h|ABC|전체(기준)|S2|0.001"]:
    t=tr[key].copy(); t["blk"]=((t.t+pd.Timedelta(hours=9)).dt.hour).map(blk); t["y2"]=t.t>=mid
    g=t.groupby(["blk","y2"]).r.agg(["count","mean"]).round(3)
    out["신호"][key]={f"{a} {'2년차' if b else '1년차'}":{"n":int(r["count"]),"평균R":float(r["mean"])} for (a,b),r in g.iterrows()}
    print(key); print(g.unstack())
hrs=pd.DataFrame(out["시간별"]).T.iloc[:24]; print(hrs)
for k,v in out["시간별"].items():
    if "lag1" in str(k): print(k,v)
json.dump(out,open(f"q4_{SYM}.json","w"),ensure_ascii=False,indent=1)
