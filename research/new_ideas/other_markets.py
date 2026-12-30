"""Other markets, daily, dividends included (Yahoo adjusted closes). Classic published rules at their published settings, not tuned here.
Costs 0.05% a side. Pass (written before the results): makes money in both halves of 2007-2026 and in at least 70% of years.
Then as a partner for the best five: does a 50/50 mix have a better return/worst-drop than best five alone?"""
import json,urllib.request,time,numpy as np,os
from concurrent.futures import ThreadPoolExecutor
T=["SPY","QQQ","IWM","EFA","EEM","GLD","SLV","TLT","IEF","USO","DBC","UUP","FXY","HYG","XLE","BIL","^VIX","GC=F","NQ=F"]
def get(s):
    p=f"y_{s.replace('^','').replace('=','')}.json"
    if not os.path.exists(p):
        u=f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?interval=1d&period1=1104537600&period2={int(time.time())}&events=div"
        open(p,"wb").write(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=30).read())
    r=json.load(open(p))["chart"]["result"][0]; q=r["indicators"]["quote"][0]; a=r["indicators"]["adjclose"][0]["adjclose"]
    return {int(t)//86400:(o,h,l,c,ac) for t,o,h,l,c,ac in zip(r["timestamp"],q["open"],q["high"],q["low"],q["close"],a) if None not in(o,h,l,c,ac)}
with ThreadPoolExecutor(5) as ex: R=dict(zip(T,ex.map(get,T)))
days=np.array(sorted(set(R["SPY"]))); n=len(days)
A={}
for s in T:
    m=np.full((n,5),np.nan); last=None
    for i,d in enumerate(days):
        last=R[s].get(d,last)
        if last: m[i]=last
    A[s]=m
C={s:A[s][:,4] for s in T}; ret={s:np.r_[0,C[s][1:]/C[s][:-1]-1] for s in T}
adjo={s:A[s][:,0]*A[s][:,4]/A[s][:,3] for s in T}
dt=np.array(days,dtype="datetime64[D]"); yr=dt.astype("datetime64[Y]").astype(int)+1970; mon=dt.astype("datetime64[M]").astype(int); wd=(days+3)%7
def sma(x,k): c=np.cumsum(np.nan_to_num(x)); y=np.full(n,np.nan); y[k-1:]=(c[k-1:]-np.r_[0,c[:-k]])/k; return y
def rsi(x,k):
    d=np.diff(x,prepend=x[0]); u=np.maximum(d,0); v=np.maximum(-d,0); a=b=0; o=np.full(n,50.)
    for i in range(1,n):
        if np.isnan(d[i]): continue
        a+=(u[i]-a)/k; b+=(v[i]-b)/k; o[i]=100*a/(a+b) if a+b else 50
    return o
def pnl(W,cost=.0005):  # W[s][i] decided at close i, held to close i+1
    g=np.zeros(n)
    for s,w in W.items():
        w=np.nan_to_num(w); g[1:]+=w[:-1]*np.nan_to_num(ret[s][1:]); g-=cost*np.abs(np.diff(w,prepend=0))
    return g
def vol(s,k=60): r=ret[s]; return np.sqrt(np.maximum(sma(r*r,k),1e-9)*252)
def hold(ent,ex):
    w=np.zeros(n); on=False
    for i in range(n):
        if on and ex[i]: on=False
        elif not on and ent[i]: on=True
        w[i]=on
    return w
S={}
TR=["SPY","EFA","EEM","GLD","SLV","TLT","IEF","USO","DBC","UUP","FXY"]
def trend(k,tgt=.10,short=True):
    W={}
    for s in TR:
        m=np.full(n,np.nan); m[k:]=C[s][k:]/C[s][:-k]-1; x=np.sign(m) if short else (m>0).astype(float)
        w=x*np.minimum(2,tgt/vol(s))*2.2/len(TR); keep=np.r_[True,mon[1:]!=mon[:-1]]; keep=np.r_[keep[1:],False]
        o=np.zeros(n); c=0
        for i in range(n):
            if keep[i]: c=0 if np.isnan(w[i]) else w[i]
            o[i]=c
        W[s]=o
    return W
S["Trend on 11 markets, 12 months"]=trend(252); S["Trend on 11 markets, 3 months"]=trend(63)
for s in("SPY","QQQ"):
    r2=rsi(C[s],2); up=C[s]>sma(C[s],200)
    S[f"{s}: buy sharp dips in an uptrend"]={s:hold((r2<10)&up,C[s]>sma(C[s],5))}
    S[f"{s}: same, 2x size"]={s:2*S[f"{s}: buy sharp dips in an uptrend"][s]}
    ibs=(A[s][:,3]-A[s][:,2])/np.maximum(A[s][:,1]-A[s][:,2],1e-9); S[f"{s}: buy weak closes, sell strong ones"]={s:hold(ibs<.2,ibs>.8)}
    idx=np.zeros(n,int); 
    for i in range(1,n): idx[i]=idx[i-1]+1 if mon[i]==mon[i-1] else 0
    left=np.zeros(n,int)
    for i in range(n-2,-1,-1): left[i]=left[i+1]+1 if mon[i]==mon[i+1] else 0
    S[f"{s}: turn of the month"]={s:((left<=1)&(left>0)|(left==0)|(idx<=1)).astype(float)}
    S[f"{s}: only above 200-day average"]={s:up.astype(float)}
# strongest of a few, monthly
def rot(P,k,top):
    m=np.array([np.r_[np.full(k,np.nan),C[s][k:]/C[s][:-k]-1] for s in P]); o=np.zeros((len(P),n)); c=np.zeros(len(P))
    for i in range(n-1):
        if mon[i]!=mon[i+1] and not np.isnan(m[:,i]).any():
            c=np.zeros(len(P))
            for j in np.argsort(-m[:,i])[:top]:
                if m[j,i]>0: c[j]=1/top
        o[:,i]=c
    return dict(zip(P,o))
S["Strongest 2 of stocks, gold, bonds, oil (6 months)"]=rot(["SPY","QQQ","EEM","GLD","TLT","DBC"],126,2)
S["Strongest 1 of QQQ, gold, bonds (3 months)"]=rot(["QQQ","GLD","TLT"],63,1)
vx=C["^VIX"]; S["QQQ after fear spikes (VIX 20% over its 10-day average)"]={"QQQ":hold(vx>1.2*sma(vx,10),vx<sma(vx,10))}
S["Just hold SPY"]={"SPY":np.ones(n)}; S["Just hold QQQ"]={"QQQ":np.ones(n)}; S["Just hold gold"]={"GLD":np.ones(n)}
G={k:pnl(w) for k,w in S.items()}
for s in("SPY","QQQ"): # overnight
    ov=np.r_[0,adjo[s][1:]/C[s][:-1]-1]; G[f"{s}: only overnight"]=ov-.0010
    # break of 20-day high both ways on gold & nasdaq
for s in("GLD","QQQ","GC=F"):
    h=A[s][:,1]; l=A[s][:,2]; c=A[s][:,3]
    hh=np.array([np.nanmax(h[max(0,i-20):i]) if i>20 else np.nan for i in range(n)]); ll=np.array([np.nanmin(l[max(0,i-10):i]) if i>20 else np.nan for i in range(n)])
    G[f"{s}: 20-day breakout, buys only"]=pnl({s:hold(c>hh,c<ll)})
def st(g,m):
    e=np.cumprod(1+g[m]); y=len(e)/252; pk=np.maximum.accumulate(e); return 100*(e[-1]**(1/y)-1),100*(1-e/pk).max(),g[m].mean()/g[m].std()*252**.5 if g[m].std() else 0
a=yr>=2007; h1=a&(yr<=2016); h2=yr>=2017
print(f"{'':58} yr%  dd   Sharpe | 07-16  17-26 | up years")
out={}
for k,g in G.items():
    x=st(g,a); ys=[(np.prod(1+g[yr==y])-1)>0 for y in range(2007,2027)]; out[k]=[*x,st(g,h1)[0],st(g,h2)[0],sum(ys)]
    print(f"{k:58} {x[0]:5.1f} {x[1]:4.0f} {x[2]:5.2f}  | {st(g,h1)[0]:5.1f} {st(g,h2)[0]:5.1f} | {sum(ys)}/20")
np.savez("other.npz",days=days,**{k:v for k,v in G.items()})
