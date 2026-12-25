# -*- coding: utf-8 -*-
"""공통: 1분봉 → 15분·1시간봉, 일별 POC 장세, 신호(bt.py), 시뮬레이션"""
import os, sys, numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE,"..","hyung_formula")); import bt

def load_1m(sym="ETHUSDT"):
    return pd.read_pickle(os.path.join(HERE,"..","roundnum","data",f"{sym}_1m.pkl"))

def bars(m, rule):
    q=m.set_index("t").resample(rule).agg({"o":"first","h":"max","l":"min","c":"last","v":"sum"}).dropna().reset_index()
    return q

def daily_regime(m, N=3):
    """일별 POC(0.1% 칸) → N일 연속 오름=+1, 내림=-1, 아니면 0. '다음 날'에 적용되도록 날짜를 하루 민다"""
    m=m.copy(); m["d"]=m.t.dt.floor("D")
    def poc(g):
        p=(g.h+g.l+g.c)/3; w=p.iloc[0]*0.001; b=np.floor(p/w); vs=g.v.groupby(b).sum(); return (vs.idxmax()+0.5)*w
    P=m.groupby("d")[["h","l","c","v"]].apply(poc)
    up=np.ones(len(P),bool); dn=np.ones(len(P),bool)
    for k in range(1,N):
        up&=(P.shift(k-1)>P.shift(k)).values; dn&=(P.shift(k-1)<P.shift(k)).values
    reg=pd.Series(np.where(up,1,np.where(dn,-1,0)),index=P.index+pd.Timedelta(days=1))
    return reg, P

def make_signals(df):
    atr,rsi,vwap,ph,pl=bt.indicators(df)
    sigs=bt.signals(df,atr,rsi,vwap,ph,pl)
    return sigs, dict(atr=atr,rsi=rsi,vwap=vwap,ph=ph,pl=pl)

def simulate(df, sigs, ind, keep, S="S1", cost=0.001, hold_h=24, bars_per_h=4, rr=2.0):
    """keep(s) -> bool 로 고른 신호만. 손절 S1=구조+0.2ATR, S2=구조+0.6ATR. 익절 2R, 최대 24시간"""
    o,h,l,c=df.o.values,df.h.values,df.l.values,df.c.values; n=len(df); atr=ind["atr"]
    hold=hold_h*bars_per_h; out=[]; busy={"A":-1,"B":-1,"C":-1}
    for s in sigs:
        i,side,typ=s["i"],s["side"],s["typ"]
        if i<=busy[typ] or not keep(s): continue
        j=i+1
        if j>=n or not (h[j]>s["trig"] if side==1 else l[j]<s["trig"]): continue
        e=max(s["trig"],o[j]) if side==1 else min(s["trig"],o[j])
        base=s["sl"]+side*0.2*atr[i]; sl=base-side*(0.2 if S=="S1" else 0.6)*atr[i]
        risk=(e-sl)*side
        if risk<=0 or not (0.0015<=risk/e<=0.03): continue
        tp=e+side*rr*risk; r=None; k=j
        if (side==1 and l[j]<=sl) or (side==-1 and h[j]>=sl): r=-1.0
        else:
            for k in range(j+1,min(j+hold,n)):
                if (side==-1 and h[k]>=sl) or (side==1 and l[k]<=sl): r=-1.0; break
                if (side==1 and h[k]>=tp) or (side==-1 and l[k]<=tp): r=rr; break
            if r is None: r=(c[k]-e)*side/risk
        out.append(dict(t=df.t[i],i=i,typ=typ,side=side,e=e,risk_pct=risk/e,r=r-cost*e/risk,r_gross=r))
        busy[typ]=k
    return pd.DataFrame(out)

def summ(tr):
    if len(tr)==0: return dict(n=0)
    eq=tr.r.cumsum()
    t=tr.r.mean()/tr.r.std()*np.sqrt(len(tr)) if len(tr)>2 and tr.r.std()>0 else np.nan
    return dict(n=int(len(tr)),승률=round(float((tr.r>0).mean()*100),1),평균R=round(float(tr.r.mean()),3),
                합계R=round(float(tr.r.sum()),1),R_MDD=round(float((eq-eq.cummax()).min()),1),t=round(float(t),2))

def rand_bench(df, tr, reps=200, hold=96, rr=2.0, cost=0.001, seed=5):
    """같은 개수·방향·손절폭으로 무작위 진입 → 평균R 분포 (평균, 상위5%)"""
    if len(tr)==0: return (np.nan,np.nan)
    rng=np.random.default_rng(seed); o,h,l,c=df.o.values,df.h.values,df.l.values,df.c.values; n=len(df)
    lo=int(tr.i.min()); hi=min(int(tr.i.max()),n-hold-2); sides=tr.side.values; rp=tr.risk_pct.values; ev=[]
    for _ in range(reps):
        js=rng.integers(lo,hi,len(tr)); rs=np.empty(len(tr))
        for m,j in enumerate(js):
            sd=sides[m]; e=o[j]; risk=rp[m]*e; sl=e-sd*risk; tp=e+sd*rr*risk; r=None
            hh=h[j:j+hold]; ll=l[j:j+hold]
            hit_sl=np.where((ll<=sl) if sd==1 else (hh>=sl))[0]; hit_tp=np.where((hh>=tp) if sd==1 else (ll<=tp))[0]
            a=hit_sl[0] if len(hit_sl) else 10**9; b=hit_tp[0] if len(hit_tp) else 10**9
            if a==10**9 and b==10**9: r=(c[j+hold-1]-e)*sd/risk
            else: r=-1.0 if a<=b else rr
            rs[m]=r-cost/rp[m]
        ev.append(rs.mean())
    return float(np.mean(ev)), float(np.percentile(ev,95))
