# -*- coding: utf-8 -*-
"""ETH 라운드 넘버 시험 (Osler 2000/2005 방식을 ETH 1분봉에 그대로)
질문 1) 라운드 넘버에서 가짜(아무) 가격보다 더 잘 튕기나?  (Osler 2000: 60.8% vs 56.2%)
질문 2) 라운드 넘버를 뚫으면 더 빨리 가나?                    (Osler 2005: 15분 0.061% vs 0.054%)
질문 3) 그걸로 수수료 빼고 돈이 되나?                          (Osler는 시험 안 함)
정의 (Osler와 같게)
  닿음 = 1분봉 고가~저가가 레벨 ±0.01% 안을 지나감, 직전 봉 종가가 레벨 어느 쪽에 있었는지로 접근 방향
         같은 레벨은 30분 안에 다시 닿아도 새 사건으로 안 셈
  튕김 = 닿은 뒤 15분(60분) 종가가 아직 원래 쪽에 있음
  돌파 가속 = 레벨 너머로 처음 종가 마감한 뒤 15분(60분) 동안 그 방향으로 간 %
라운드: 100달러 단위(1,500 · 1,600) / 50달러 단위(1,550, 100 제외) / 10달러 단위(1,510, 50 제외)
가짜 레벨: 같은 간격인데 끝자리가 둥글지 않게 옮긴 것(예 1,513.37) 100세트 → 분포와 비교
1년차·2년차 따로
"""
import numpy as np, pandas as pd, json, os
HERE=os.path.dirname(os.path.abspath(__file__))
df=pd.read_pickle(os.path.join(HERE,"data/ETHUSDT_1m.pkl"))
t=df.t.values; o,h,l,c=[df[x].values for x in "ohlc"]; n=len(df)
mid_t=df.t.min()+(df.t.max()-df.t.min())/2; y2=(df.t>=mid_t).values
TOL=1e-4; CD=30; H=[15,60]

def events(step, off, exclude_step=None):
    """레벨 = off + k*step. exclude_step: 그 배수인 레벨은 제외(예: 50 시험에서 100 제외)"""
    lo=l*(1-TOL); hi=h*(1+TOL)
    k0=np.ceil((lo-off)/step); k1=np.floor((hi-off)/step)
    idx=np.where(k1>=k0)[0]
    rows=[]
    # 대부분 한 봉에 레벨 하나. 여러 개면 전부
    for extra in range(0,4):
        m=idx[(k0[idx]+extra)<=k1[idx]]
        if len(m)==0: break
        rows.append(np.c_[m, k0[m]+extra])
    ev=np.vstack(rows); i=ev[:,0].astype(int); L=off+ev[:,1]*step
    if exclude_step:
        keep=np.abs(np.round(L/exclude_step)*exclude_step-L)>1e-6; i,L=i[keep],L[keep]
    keep=i>0; i,L=i[keep],L[keep]
    side=np.where(c[i-1]<L,1,-1)   # 1 = 아래에서 위로 접근(저항 시험), -1 = 위에서 접근(지지 시험)
    # 이미 레벨 너머에서 출발한 경우(직전 종가가 레벨과 같음) 제외
    keep=np.abs(c[i-1]-L)>L*TOL; i,L,side=i[keep],L[keep],side[keep]
    # 쿨다운
    o_=np.lexsort((i,L)); i,L,side=i[o_],L[o_],side[o_]
    newL=np.r_[True, L[1:]!=L[:-1]]; gap=np.r_[CD+1, np.diff(i)]
    keep=newL|(gap>CD); i,L,side=i[keep],L[keep],side[keep]
    keep=i<n-200; return i[keep],L[keep],side[keep]

def stats(step, off, ex=None):
    i,L,s=events(step,off,ex); out={}
    for yr,mask in [("1년차",~y2[i]),("2년차",y2[i])]:
        ii,LL,ss=i[mask],L[mask],s[mask]; r={"n":int(len(ii))}
        for hh in H:
            # 튕김: hh분 뒤 종가가 접근한 쪽에 남아 있음
            r[f"튕김{hh}"]=float(np.mean((c[ii+hh]-LL)*ss<0))
            # 레벨에서 되밀린 크기(%) : 양수 = 튕김 방향
            r[f"되밀림{hh}"]=float(np.mean(-(c[ii+hh]-LL)*ss/LL)*100)
        out[yr]=r
    # 돌파 가속: 닿은 뒤 60분 안에 처음 레벨 너머로 종가 마감한 봉 j, 그 뒤 hh분 이동
    acc={"1년차":{h_:[] for h_ in H},"2년차":{h_:[] for h_ in H}}
    for ii,LL,ss in zip(i,L,s):
        seg=(c[ii:ii+60]-LL)*ss>LL*TOL
        if not seg.any(): continue
        j=ii+int(np.argmax(seg)); yr="2년차" if y2[j] else "1년차"
        for hh in H: acc[yr][hh].append((c[j+hh]-c[j])*ss/c[j]*100)
    for yr in acc:
        for hh in H: out[yr][f"돌파후{hh}"]=float(np.mean(acc[yr][hh])) if acc[yr][hh] else np.nan
        out[yr]["돌파n"]=len(acc[yr][15])
    return out

rng=np.random.default_rng(11)
def fake_offs(step,k=100):
    offs=[]
    while len(offs)<k:
        u=rng.uniform(0,step)
        if step>=50:
            d10=u%10
            if min(d10,10-d10)<1.5 or abs(d10-5)<1.5: continue
        else:
            d=u%10
            if min(d,10-d)<1.5 or abs(d-5)<1.5: continue
        offs.append(u)
    return offs

res={}
for name,step,ex in [("100달러",100,None),("50달러",50,100),("10달러",10,50)]:
    real=stats(step,0.0,ex)
    fakes=[stats(step,u,None) for u in fake_offs(step, 100 if step>10 else 60)]
    res[name]={"진짜":real,"가짜":{}}
    for yr in ["1년차","2년차"]:
        keys=[k for k in real[yr] if k not in("n","돌파n")]
        res[name]["가짜"][yr]={}
        for k in keys:
            arr=np.array([f[yr][k] for f in fakes]); arr=arr[~np.isnan(arr)]
            res[name]["가짜"][yr][k]={"평균":float(arr.mean()),"진짜보다_큰_비율":float((arr>=real[yr][k]).mean())}
        res[name]["가짜"][yr]["n평균"]=float(np.mean([f[yr]["n"] for f in fakes]))
    print(name, json.dumps(real, ensure_ascii=False))
    for yr in ["1년차","2년차"]:
        print("  가짜",yr,{k:(round(v["평균"],4),round(v["진짜보다_큰_비율"],2)) for k,v in res[name]["가짜"][yr].items() if isinstance(v,dict)}, "n", round(res[name]["가짜"][yr]["n평균"]))
json.dump(res,open(os.path.join(HERE,"result_rn.json"),"w"),ensure_ascii=False,indent=1)
