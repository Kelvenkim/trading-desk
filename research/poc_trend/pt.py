# -*- coding: utf-8 -*-
"""ETH 15분봉 모멘텀 vs 평균회귀 + 형 아이디어 '매일 POC를 이어 추세 확인'
A) 자기상관: 15분 수익률의 lag1~8 자기상관, 분산비 VR(q)=Var(q봉 수익)/(q·Var(1봉)) — 1보다 크면 모멘텀, 작으면 평균회귀
B) 일별 POC: UTC 하루 1분봉 거래량을 가격 0.1% 칸에 모아 가장 많이 거래된 칸
   추세 = 최근 N일 POC가 계속 오름(N=3: POC1<POC2<POC3) → 상승, 계속 내림 → 하락, 섞이면 없음
   (미리 정함: N=2,3,5 / 다음 날 수익률로 채점) + 같은 방식을 '일별 종가'로 했을 때와 비교
C) POC 추세일 때 vs 아닐 때 15분봉 자기상관이 달라지나
"""
import numpy as np, pandas as pd, json, os
HERE=os.path.dirname(os.path.abspath(__file__))
m=pd.read_pickle(os.path.join(HERE,"../roundnum/data/ETHUSDT_1m.pkl"))
m["d"]=m.t.dt.floor("D")
q=m.set_index("t").resample("15min").agg({"o":"first","h":"max","l":"min","c":"last","v":"sum"}).dropna().reset_index()
r=np.log(q.c).diff().dropna().values; qt=q.t.iloc[1:].values
mid=q.t.min()+(q.t.max()-q.t.min())/2
out={}
def ac(x,k): return float(np.corrcoef(x[:-k],x[k:])[0,1])
def vr(x,k):
    s=pd.Series(x).rolling(k).sum().dropna().values[::k]
    return float(s.var()/(k*x.var()))
for nm,mask in [("1년차",qt<np.datetime64(mid)),("2년차",qt>=np.datetime64(mid))]:
    x=r[mask]; N=len(x)
    out[nm]={"n":N,"자기상관":{k:round(ac(x,k),4) for k in [1,2,3,4,8]},"유의선(±2/√n)":round(2/np.sqrt(N),4),
             "분산비":{f"{k}봉({k*15}분)":round(vr(x,k),3) for k in [2,4,16,96]}}
print(json.dumps(out,ensure_ascii=False,indent=1))

# ---- B) 일별 POC ----
def poc(g):
    p=(g.h+g.l+g.c)/3; w=p.iloc[0]*0.001
    b=np.floor(p/w); vs=g.v.groupby(b).sum(); return (vs.idxmax()+0.5)*w
days=m.groupby("d").apply(poc).rename("poc").to_frame()
days["c"]=m.groupby("d").c.last(); days["o"]=m.groupby("d").o.first()
days["next"]=np.log(days.c.shift(-1)/days.c)           # 다음 날 수익(오늘 종가→내일 종가)
days=days.iloc[:-1]
res={}
for base in ["poc","c"]:
    for N in [2,3,5]:
        up=np.ones(len(days),bool); dn=np.ones(len(days),bool)
        for k in range(1,N):
            up&=(days[base].shift(k-1)>days[base].shift(k)).values
            dn&=(days[base].shift(k-1)<days[base].shift(k)).values
        sig=np.where(up,1,np.where(dn,-1,0))
        for nm,mk in [("1년차",days.index<mid),("2년차",days.index>=mid)]:
            s=sig[mk]; nx=days.next.values[mk]
            pnl=s*nx; on=s!=0
            res[f"{'POC' if base=='poc' else '종가'} {N}일 / {nm}"]={
                "신호일":int(on.sum()),"방향맞음%":round(float((pnl[on]>0).mean()*100),1) if on.any() else None,
                "다음날평균%(신호방향)":round(float(pnl[on].mean()*100),3) if on.any() else None,
                "t":round(float(pnl[on].mean()/pnl[on].std()*np.sqrt(on.sum())),2) if on.sum()>2 else None,
                "상승신호":int((s==1).sum()),"하락신호":int((s==-1).sum())}
for k,v in res.items(): print(k,v)

# ---- C) POC 3일 추세 여부별 15분 자기상관 ----
N=3; up=np.ones(len(days),bool); dn=np.ones(len(days),bool)
for k in range(1,N):
    up&=(days.poc.shift(k-1)>days.poc.shift(k)).values; dn&=(days.poc.shift(k-1)<days.poc.shift(k)).values
st=pd.Series(np.where(up|dn,"추세","없음"),index=days.index+pd.Timedelta(days=1))  # 다음 날에 적용
qq=pd.DataFrame({"t":qt,"r":r}); qq["d"]=pd.to_datetime(qq.t).dt.floor("D"); qq["st"]=qq.d.map(st)
cres={}
for nm,mk in [("1년차",qq.t<mid),("2년차",qq.t>=mid)]:
    for s_ in ["추세","없음"]:
        x=qq[mk&(qq.st==s_)].r.values
        if len(x)>100: cres[f"{nm} {s_}"]={"n":len(x),"lag1":round(ac(x,1),4),"VR4":round(vr(x,4),3),"VR16":round(vr(x,16),3)}
for k,v in cres.items(): print(k,v)
json.dump({"A":out,"B":res,"C":cres},open(os.path.join(HERE,"result.json"),"w"),ensure_ascii=False,indent=1,default=str)

# ---- C2) 비교: 같은 걸 '일별 종가 3일 연속'으로 판단하면? + 하루 변동폭 영향 확인 ----
up=np.ones(len(days),bool); dn=np.ones(len(days),bool)
for k in range(1,3):
    up&=(days.c.shift(k-1)>days.c.shift(k)).values; dn&=(days.c.shift(k-1)<days.c.shift(k)).values
st2=pd.Series(np.where(up|dn,"추세","없음"),index=days.index+pd.Timedelta(days=1)); qq["st2"]=qq.d.map(st2)
c2={}
for nm,mk in [("1년차",qq.t<mid),("2년차",qq.t>=mid)]:
    for s_ in ["추세","없음"]:
        x=qq[mk&(qq.st2==s_)].r.values
        c2[f"종가 {nm} {s_}"]={"n":len(x),"lag1":round(ac(x,1),4)}
    # POC 추세일 중 변동성 상·하 나눠서 (변동성 때문인지)
    vol=qq.groupby("d").r.std(); qq["hv"]=qq.d.map(vol.shift(1)>vol.shift(1).median())
    for s_ in ["추세","없음"]:
        for hv in [True,False]:
            x=qq[mk&(qq.st==s_)&(qq.hv==hv)].r.values
            if len(x)>100: c2[f"POC {nm} {s_} 전날변동성{'높음' if hv else '낮음'}"]={"n":len(x),"lag1":round(ac(x,1),4)}
for k,v in c2.items(): print(k,v)
j=json.load(open(os.path.join(HERE,"result.json"))); j["C2"]=c2
json.dump(j,open(os.path.join(HERE,"result.json"),"w"),ensure_ascii=False,indent=1,default=str)
