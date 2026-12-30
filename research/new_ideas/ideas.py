"""New ideas on the wide coin list (point in time: the 20 most traded coins of each month, coins that later died included).

RULES WRITTEN BEFORE THE RESULTS. Dec 28 2018 to Dec 2026, eight years. Costs per side: 0.08% on BTC/ETH/SOL, 0.15% on other coins. Buys pay
0.024% a day funding, shorts collect nothing.
PASS = at least 15% a year, money made in both halves (2018-22 and 2022-26), at least 6 of 8 years up, still positive at double costs, and
better than 99% of random versions of itself.
PARTNER = fails the 15% bar, but makes money in both halves, moves on its own (correlation with the best five under 0.2) and lifts return per
worst drop of a mix with the best five in both halves."""
import json,pickle,sys
from lib import *
DD=np.load("daily.npz"); uni={int(k):v for k,v in json.load(open("coins.json")).items()}
names=sorted({n for v in uni.values() for n in v}|{"BTC","ETH","SOL","LTC","LINK","AVAX"}); IX={n:i for i,n in enumerate(names)}
END=int(max(DD["BTC"][:,0]))+86400; ND=(END-T0)//86400
def day(col):
    o=np.full((ND,len(names)),np.nan)
    for n in names:
        x=DD[n]; i=((x[:,0]-T0)//86400).astype(int); k=(i>=0)&(i<ND); o[i[k],IX[n]]=x[k,col]
    return o
uni={int(k):v for k,v in json.load(open("coins.json")).items()}; keys=sorted(uni)
def member(k=20):
    m=np.zeros((ND,len(names)),bool)
    for a,b in zip(keys,keys[1:]+[END]):
        for n in uni[a][:k]: m[max(0,(a-T0)//86400):(b-T0)//86400,IX[n]]=True
    return m
U20=member(20); s0=(START-T0)//86400
raw=day(4); alive=~np.isnan(raw); dc=np.array([ffill(raw[:,j]) for j in range(len(names))]).T; dv=np.nan_to_num(day(5)); dtb=np.nan_to_num(day(6)); hd=day(2)
dr=np.zeros_like(dc); dr[1:]=np.nan_to_num(dc[1:]/dc[:-1]-1); dr=np.clip(dr,-.99,5)
maj=np.array([n in("BTC","ETH","SOL") for n in names]); COST=np.where(maj,.0008,.0015)
def run(W,mult=1,fund=.00024):  # W[d]: weights decided at the close of day d, held the next day
    W=np.nan_to_num(W); g=np.zeros(ND); g[1:]=(W[:-1]*dr[1:]).sum(1); P=np.zeros_like(W); P[1:]=W[:-1]*(1+dr[1:]); 
    g-=mult*(np.abs(W-P)*COST).sum(1); g[1:]-=fund*np.maximum(W[:-1],0).sum(1); return np.cumprod(1+np.maximum(g[s0:],-.95))
def back(x,k): y=np.full_like(x,np.nan); y[k:]=x[:-k]; return y
def rets(k): return dc/back(dc,k)-1
def volat(k=30):
    c=np.cumsum(dr**2,0); y=np.full_like(dc,np.nan); y[k:]=(c[k:]-c[:-k])/k; return np.sqrt(y)+1e-4
def weekly(W,k=7,off=3):  # hold weights for k days
    o=W.copy(); 
    for d in range(1,ND):
        if (d-off)%k: o[d]=o[d-1]*(alive[d])
    return o
def rank(score,top=4,bot=4,gross=1.0,m=U20,long=True,short=True,inv=True):
    v=volat(); W=np.zeros_like(dc); ok=m&alive&~np.isnan(score)&~np.isnan(v)
    for d in range(s0-1,ND):
        j=np.flatnonzero(ok[d]); 
        if len(j)<10: continue
        o=j[np.argsort(score[d,j])]; 
        for q,sg,on in((o[-top:],1,long),(o[:bot],-1,short)):
            if on: w=1/v[d,q] if inv else np.ones(len(q)); W[d,q]+=sg*w/w.sum()*gross/((1 if long else 0)+(1 if short else 0))
    return W
