"""Trying to break the Coinbase premium idea."""
import os; REPO=os.path.dirname(os.path.dirname(os.getcwd()))
from ideas import *
import sys; sys.path.insert(0,REPO); from tradedesk import data as D
R=os.path.join(REPO,"data")
def cbd(s):
    b=D.load(D.cache_path(R,s+"-USD",3600)); o=np.full(ND*24,np.nan)
    for x in b:
        i=(x[0]-T0)//3600
        if 0<=i<len(o): o[i]=x[4]
    return o
CB={s:cbd(s) for s in("BTC","ETH","SOL")}; cd={s:ffill(v)[23::24] for s,v in CB.items()}
Z=DD
def st(n,c=4):
    v=np.full(ND,np.nan)
    if n in Z.files:
        x=Z[n]; i=(x[:,0]//86400-T0//86400).astype(int); k=(i>=0)&(i<ND); v[i[k]]=x[k,c]
    return v
b=IX["BTC"]; S={n:st(n) for n in("BUSD","USDC","TUSD","FDUSD")}
for n,v in S.items(): k=np.flatnonzero(~np.isnan(v)); print(n,len(k),(np.array([k[0],k[-1]])+T0//86400).astype("datetime64[D]") if len(k) else "")
def yearly(p,f): return " ".join("%6.1f"%f(p[s0+int(k*365.25):s0+int((k+1)*365.25)]) for k in range(8))
us=np.where(np.isnan(S["BUSD"]),S["USDC"],S["BUSD"]); us=np.where(np.isnan(us),S["TUSD"],us)
pr=ffill(1e4*(cd["BTC"]*us/dc[:,b]-1)); raw_=ffill(1e4*(cd["BTC"]/dc[:,b]-1))
print("premium median per year, 0.01%:",yearly(pr,np.nanmedian)); print("spread per year            :",yearly(pr,np.nanstd)); print("without stablecoin fix     :",yearly(raw_,np.nanmedian))
print("BTC yearly:",yearly(dc[:,b],lambda x:100*(x[-1]/x[0]-1))); print("ETH yearly:",yearly(dc[:,IX["ETH"]],lambda x:100*(x[-1]/x[0]-1))); print("SOL yearly:",yearly(dc[:,IX["SOL"]],lambda x:100*(x[-1]/x[0]-1)))
M=[IX[n] for n in("BTC","ETH","SOL")]; v30=volat()
def W(z,mode,lag=0,ms=M,scale=True):
    w=np.zeros_like(dc); z=np.r_[np.full(lag,np.nan),z[:len(z)-lag]] if lag else z
    for i in ms: w[:,i]=(np.sign(z) if mode=="both" else (z>0))*(np.minimum(1,.02/v30[:,i]) if scale else 1)/len(ms)*alive[:,i]
    return w
print(HEAD)
def Z_(p,k,n=60): return sma(p,k)-sma(p,n)
for lag in(0,1,2): show(f"buys only, 3 days, order {lag} days late",run(W(Z_(pr,3),"buy",lag))); show(f"both ways, 3 days, order {lag} days late",run(W(Z_(pr,3),"both",lag)))
for k in(1,2,5,10,14): show(f"buys only, {k} days, 1 day late",run(W(Z_(pr,k),"buy",1)))
for n in(30,90,120): show(f"buys only, 3 days vs {n}, 1 day late",run(W(Z_(pr,3,n),"buy",1)))
show("buys only, without the stablecoin fix, 1 day late",run(W(Z_(raw_,3),"buy",1)))
for s in("BTC","ETH","SOL"): show(f"buys only, {s} alone, 1 day late",run(W(Z_(pr,3),"buy",1,[IX[s]])))
show("(check) always hold the three, same sizing",run(W(np.ones(ND),"buy")))
z=Z_(pr,3); w=W(z,"buy",1); base=np.log(run(w)[-1]); rng=np.random.default_rng(5); x=[]
for _ in range(400):
    k=int(rng.integers(60,ND-s0-60)); zz=z.copy(); zz[s0-2:]=np.roll(z[s0-2:],k); x.append(np.log(run(W(zz,"buy",1))[-1]))
print("random dates beaten:",100*np.mean(np.array(x)<base),"% ; middle random",round(100*(np.exp(np.median(x)/8)-1),1),"% a year")
np.savez("prem.npz",z=z,eq=run(w),eq0=run(W(z,"buy",0)))
