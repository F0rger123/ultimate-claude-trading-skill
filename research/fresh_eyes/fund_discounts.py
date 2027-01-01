"""Closed-end funds: buy funds whose discount to published asset value suddenly widened, short the opposite.
Needs yahoo.npz (made by fetch_extra.py) in data_dir/extra/, else ./cache/. Standard library + numpy."""
import os
import numpy as np
L=63          # trading days of 'normal' discount
ENTER=.05     # act when the gap is 5% away from normal (after removing the move common to all funds)
EXIT=.015     # close when within 1.5% of normal
SLOT=.075     # 7.5% of the account per fund
MAXN=10       # at most 10 longs and 10 shorts -> 1.5x total
COST=.0015; CARRY=.0003
JUMP=.25      # a one-day jump this large in the gap is a data break / split: fund ignored for L days
WARM=260
def _load(data_dir):
    here=os.path.dirname(os.path.abspath(__file__)); p=os.path.join(data_dir,'extra','yahoo.npz')
    return np.load(p if os.path.isdir(os.path.join(data_dir,'extra')) else os.path.join(here,'cache','yahoo.npz'))
def _align(x,cal,col,ff=0):
    o=np.full(len(cal),np.nan); i=np.searchsorted(cal,x[:,0]); ok=i<len(cal); ok[ok]&=cal[i[ok]]==x[ok,0]; o[i[ok]]=x[ok,col]
    age=0; last=np.nan
    for k in range(len(o)):
        if np.isfinite(o[k]): last=o[k]; age=0
        else:
            age+=1
            if age<=ff: o[k]=last
    return o
def run(data_dir,detail=False,cost=COST):
    z=_load(data_dir); S=sorted(k[2:] for k in z.files if k.startswith('P_') and 'N_'+k[2:] in z.files); cal=z['SPY'][:,0]; T,n=len(cal),len(S)
    M=lambda p,c,ff=0:np.column_stack([_align(z[p+s],cal,c,ff) for s in S])
    C,O,A,N=M('P_',4,3),M('P_',1),M('P_',6,3),M('N_',4,1)
    with np.errstate(all='ignore'): d=np.log(C/N)
    d[~np.isfinite(d)]=np.nan
    # one-day breaks: blank the fund until L days have passed
    for j in range(n):
        last=np.nan; until=-1
        for t in range(T):
            v=d[t,j]
            if np.isfinite(v):
                if abs(v-last)>JUMP: until=t+L
                last=v
            if t<=until: d[t,j]=np.nan
    with np.errstate(all='ignore'): AO=O*A/C
    AO=np.where(np.isfinite(AO)&(AO>0),AO,A)
    out=[]; pos=np.zeros(n); h=np.zeros(n); W=np.zeros((T,n)); new=None
    for t in range(T):
        r=0.
        if t>0:
            g0=np.nan_to_num(AO[t]/A[t-1]-1); g1=np.nan_to_num(A[t]/AO[t]-1); dd=(cal[t]-cal[t-1])/86400
            g=1+(h*g0).sum(); h2=(h+h*g0)/g; w=h2 if new is None else new
            x=(w*g1); r=g*(1+x.sum()-np.abs(w-h2).sum()*cost-np.maximum(w,0).sum()*CARRY*dd)-1; h=(w+x)/(1+x.sum())
            if t>=WARM: out.append((int(cal[t]),float(r)))
        # decide tonight (asset values are published in the evening), trade at the next open
        new=None
        if t<L: continue
        w=d[t-L:t]; c=np.isfinite(w).sum(0); m=np.where(c>=.8*L,np.nansum(w,0)/np.maximum(c,1),np.nan)
        y=d[t]-m; f=np.isfinite(y)
        old=pos.copy()
        if f.sum()>=20: y=y-np.median(y[f])
        else: y[:]=np.nan; 
        pos[(pos>0)&(y>-EXIT)]=0; pos[(pos<0)&(y<EXIT)]=0; pos[~np.isfinite(C[t])]=0
        for s in (1,-1):
            k=MAXN-int((pos==s).sum()); sc=np.where(np.isfinite(y),-s*y,-9); q=np.where((pos==0)&(sc>ENTER))[0]
            if k>0: pos[q[np.argsort(-sc[q],kind='stable')][:k]]=s
        # also re-set sizes when the total has drifted over the 1.5x limit
        if (pos!=old).any() or np.abs(h).sum()>1.5: new=pos*SLOT
        W[t]=pos
    return (out,W,S) if detail else out
