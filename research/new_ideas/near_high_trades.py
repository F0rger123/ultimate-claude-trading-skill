"""Coins nearest their high, as real trades: sized once at entry, a stop on every trade, checked on daily highs and lows."""
from ideas import *
from numpy.lib.stride_tricks import sliding_window_view as WV
import sys
O,Hi,Lo=day(1),day(2),day(3); hh=np.where(np.isnan(Hi),-1,Hi)
def rmax(x,k): y=np.full_like(x,np.nan); y[k-1:]=WV(x,k,axis=0).max(-1); return y
STOCK={"NVDAB","SOXLB"}|{n for n in names if n.endswith("B") and n not in("BNB","SHIB","ARB","CKB","GNB","BB","TRB","YB","OMB")}
OKC=np.array([n not in STOCK for n in names]); print("left out as stock tokens:",sorted(n for n in names if n in STOCK))
v30=volat(); wd=(np.arange(ND)+T0//86400+3)%7
def sim(k=60,top=4,every=7,wday=6,stop=.25,gross=1.0,mult=1,fund=.00024,shorts=True,longs=True,start=None,score=None,cap=.25,late=0):
    s=dc/rmax(hh,k) if score is None else score; a=(start or s0); cash=1.; pos={}; eq=[]; n=0; tr=[]
    first=a-1; 
    for d in range(first,ND):
        if d>first:
            for i in list(pos):   # stops on the day's range, then funding
                q,sd,e,st,t0=pos[i]; o,h,l=O[d,i],Hi[d,i],Lo[d,i]
                if o!=o: px=dc[d,i] if d-1>=0 and np.isnan(raw[d,i]) else None; 
                else: px=min(o,st) if sd>0 and l<=st else max(o,st) if sd<0 and h>=st else None
                if sd>0: cash-=fund*q*dc[d-1,i]
                if px is not None:
                    c=(COST[i]+.0005)*mult; g=q*sd*(px-e); cash+=g-c*q*px; tr.append((names[i],sd,t0,d,e,px,g)); del pos[i]
        E=cash+sum(q*sd*(dc[d,i]-e) for i,(q,sd,e,st,t0) in pos.items())
        if d>=a: eq.append(max(E,1e-4))
        if wd[d]==wday and (every==7 or (d//7)%(every//7)==0) and E>.02:
            j=np.flatnonzero(U20[d]&alive[d]&OKC&~np.isnan(s[d])&~np.isnan(v30[d]))
            if len(j)<10: continue
            o_=j[np.argsort(s[d,j])]; want={}
            for q,sd,on in((o_[-top:],1,longs),(o_[:top],-1,shorts)):
                if on:
                    w=1/v30[d,q]; w=w/w.sum()*gross/2
                    for i,x in zip(q,w): want[int(i)]=(sd,min(x,cap))
            for i in list(pos):
                if i not in want or want[i][0]!=pos[i][1]:
                    q,sd,e,st,t0=pos.pop(i); px=dc[d,i]; g=q*sd*(px-e); cash+=g-COST[i]*mult*q*px; tr.append((names[i],sd,t0,d,e,px,g))
            for i,(sd,w) in want.items():
                if i not in pos: px=dc[d,i]; q=w*E/px; cash-=COST[i]*mult*q*px; pos[i]=(q,sd,px,px*(1-sd*stop),d); n+=1
    return np.array(eq),n,tr
if __name__=="__main__":
    print(HEAD)
    def P(k,**a): e,n,t=sim(**a); return show(k,e,n)
    P("trades, stop 25%"); P("  2x costs",mult=2)
    for st in(.12,.18,.35,.5,9): P(f"  stop {st:.0%}",stop=st)
    for w in range(6): P(f"  weekday {w}",wday=w)
    for k in(30,45,75,90): P(f"  {k}-day high",k=k)
    for t in(3,5): P(f"  top/bottom {t}",top=t)
    P("  every 14 days",every=14); P("  buys only",shorts=False); P("  shorts only",longs=False); P("  half size",gross=.5)
    base=sim()[0]; rng=np.random.default_rng(3); x=np.array([sim(score=rng.random(dc.shape))[0][-1] for _ in range(120)]); print("beats %.0f%% of 120 random pickers (middle %.1f%% a year)"%(100*(x<base[-1]).mean(),100*(np.median(x)**.125-1)))
    np.savez("near.npz",eq=base)
