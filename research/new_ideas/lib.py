"""Shared pieces for the new-idea tests: wide hourly prices, one simulator, yearly results."""
import json,numpy as np,os
H=3600; DAY=24
T0=1533081600+0; START=1545955200; MID=START+1461*86400  # 2018-12-28, 2022-12-28
HALF=None
def load(n):
    x=np.load(f"h/{n}.npy"); return x
def grid(names,end):
    t=np.arange(T0,end,H); out={}
    for n in names:
        x=load(n); i=((x[:,0]-T0)//H).astype(int); g=np.full((6,len(t)),np.nan,np.float32) if False else np.full((6,len(t)),np.nan)
        k=(i>=0)&(i<len(t)); g[:,i[k]]=x[k,1:7].T; out[n]=g
    return t,out
def ffill(a):
    i=np.where(np.isnan(a),0,np.arange(len(a))); np.maximum.accumulate(i,out=i); return a[i]
def ema(x,n):
    o=np.empty(len(x)); k=2/(n+1); e=np.nan
    for i,v in enumerate(x.tolist()):
        if v==v: e=v if e!=e else e+k*(v-e)
        o[i]=e
    return o
def wilder(x,n):
    o=np.empty(len(x)); e=np.nan
    for i,v in enumerate(x.tolist()):
        if v==v: e=v if e!=e else e+(v-e)/n
        o[i]=e
    return o
def sma(x,k):
    c=np.cumsum(np.nan_to_num(x)); y=np.full(len(x),np.nan); y[k-1:]=(c[k-1:]-np.r_[0,c[:-k]])/k; return y
def roll(x,k,f):  # over the k bars BEFORE each bar
    from numpy.lib.stride_tricks import sliding_window_view as W
    o=np.full(len(x),np.nan)
    if len(x)>k: o[k:]=getattr(W(x,k),f)(axis=1)[:-1]
    return o
def bars(g,m):  # hourly -> m-hour bars (UTC aligned; T0 is midnight). returns o,h,l,c,qv,tb
    n=g.shape[1]//m; r=g[:,:n*m].reshape(6,n,m); import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore"); hi=np.nanmax(r[1],1); lo=np.nanmin(r[2],1)
    ok=~np.isnan(r[3]); a=ok.any(1); fi=ok.argmax(1); li=m-1-ok[:,::-1].argmax(1); j=np.arange(n)
    o=np.where(a,r[0][j,fi],np.nan); c=np.where(a,r[3][j,li],np.nan)
    return o,hi,lo,c,np.nansum(r[4],1),np.nansum(r[5],1)
def atr(h,l,c,n=14):
    p=np.r_[np.nan,c[:-1]]; return wilder(np.fmax(h-l,np.fmax(abs(h-p),abs(l-p))),n)
def walk(g,m,L,S,XL,XS,dist,hold):
    """Trades on m-hour bars: signal at a close, in at the next hour's open. Stops are watched hourly. Returns rows
    (hour in, hour out, side, price in, price out, stop distance, stopped)."""
    o,h,l,c=g[:4]; N=len(o); sig=np.where(L,1,0)-np.where(S,1,0); idx=np.flatnonzero(sig); out=[]; free=-1
    for i in idx.tolist():
        a=(i+1)*m
        if a<=free or a>=N-1 or not dist[i]>0 or o[a]!=o[a]: continue
        s=int(sig[i]); e=o[a]; st=e-s*dist[i]
        if st<=0: st=e*.02
        z=min(N-1,a+hold*m)
        w=(l[a:z]<=st) if s>0 else (h[a:z]>=st); k=int(w.argmax()) if w.any() else 10**9
        x=(XL if s>0 else XS)[i+1:i+1+hold]; q=(i+2+int(x.argmax()))*m if x.any() else z
        if a+k<q:
            t=a+k; p=min(o[t],st) if s>0 else max(o[t],st); out.append((a,t,s,e,p,abs(e-st),1)); free=t
        else:
            q=min(q,N-1)
            while q<N-1 and o[q]!=o[q]: q+=1
            if o[q]!=o[q]:  # coin died: out at its last known price
                q=int(np.flatnonzero(~np.isnan(c))[-1]); p=c[q]
            else: p=o[q]
            out.append((a,q,s,e,p,abs(e-st),0)); free=q-1
    return out
def port(trades,close,t,risk=.01,cap=1.5,fee=.0008,fund=1e-5,start=START,pos=1.5,size=None,shortfund=True):
    """One account. trades: [(coin, row)]; sized on the balance at entry. Returns daily balances from start."""
    a=(start-T0)//H; N=len(t); tr=sorted((x for x in trades if x[1][0]>=a),key=lambda x:x[1][0]); D=range((N-a)//24)
    cash,opn,k,eq,cnt,wins=1.0,[],0,[],0,0
    def mark(i): return cash+sum(q*s*(close[n][i]-e) for n,z,s,e,p,q,st,i0 in opn)
    def flush(i):
        nonlocal cash,wins
        for x in sorted([x for x in opn if x[1]<=i],key=lambda x:x[1]):
            n,z,s,e,p,q,st,i0=x; opn.remove(x); f=fund*(z-i0)*q*e*(s if s>0 or shortfund else 0)
            g=q*s*(p-e)-fee*q*p-(.0004*q*p if st else 0)-f; cash+=g; wins+=g>0
    for d in D:
        lim=a+(d+1)*24
        while k<len(tr) and tr[k][1][0]<lim:
            n,(i,z,s,e,p,dist,st)=tr[k]; k+=1; flush(i); E=mark(i)
            if E<=.02: continue
            used=sum(q*close[m][i] for m,_,_,_,_,q,_,_ in opn); r=risk*(size(n,i,s) if size else 1)
            q=min(r*E/dist,pos*E/e,(cap*E-used)/e)
            if q*e<.005*E: continue
            cash-=fee*q*e; opn.append((n,z,s,e,p,q,st,i)); cnt+=1
        flush(lim-1); eq.append(max(mark(lim-1),1e-4))
    return np.array(eq),cnt,wins
def stats(eq,start=START):
    e=np.r_[1,eq]; y=(len(e)-1)/365.25; pk=np.maximum.accumulate(e); r=e[1:]/e[:-1]-1
    ys=[100*(e[min(len(e)-1,int((k+1)*365.25))]/e[int(k*365.25)]-1) for k in range(int(round(y)))]; h=int((MID-start)//86400)
    f=lambda v:100*((v[-1]/v[0])**(365.25/(len(v)-1))-1)
    return dict(yr=f(e),dd=100*(1-e/pk).max(),sh=r.mean()/r.std()*365**.5 if r.std() else 0,h1=f(e[:h+1]),h2=f(e[h:]),ys=ys)
def show(name,eq,n="",extra=""):
    s=stats(eq); print(f"{name:62} {s['yr']:6.1f} {s['dd']:4.0f} {s['sh']:5.2f} | {s['h1']:6.1f} {s['h2']:6.1f} | {' '.join('%4.0f'%y for y in s['ys'])} | {n} {extra}",flush=True); return s
HEAD=f"{'':62}   yr%   dd   Shp |  18-22  22-26 | each year | trades"
