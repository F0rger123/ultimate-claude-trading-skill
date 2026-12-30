import os; REPO=os.path.dirname(os.path.dirname(os.getcwd()))
from ideas import *
RES={}
def P(name,W,x=""):
    e=run(W); s=show(name,e,"",x+(" 2xcost %.1f"%stats(run(W,2))["yr"])); RES[name]=e; return s
print(HEAD); print("--- B. picking coins against each other (20 biggest, weekly, half long half short)")
hd=np.where(np.isnan(hd),-1,hd)
from numpy.lib.stride_tricks import sliding_window_view as WV
def rmax(x,k): y=np.full_like(x,np.nan); y[k-1:]=WV(x,k,axis=0).max(-1); return y
def rsum(x,k): c=np.cumsum(x,0); y=np.full_like(x,np.nan); y[k:]=c[k:]-c[:-k]; return y
v30=volat()
SC={"strongest of 7 days":rets(7),"strongest of 14 days":rets(14),"strongest of 28 days":rets(28),"strongest of 56 days":rets(56),"steady climbers (28 days per volatility)":rets(28)/v30,
 "closest to their 60-day high":dc/rmax(hd,60),"calmest coins":-v30,"no lottery tickets (low biggest day of 28)":-rmax(dr,28),"weakest of 3 days (bounce)":-rets(3),"volume waking up (7d vs 60d)":rsum(dv,7)/rsum(dv,60),
 "aggressive buyers, 7 days":rsum(dtb,7)/np.maximum(rsum(dv,7),1),"aggressive buyers, 28 days":rsum(dtb,28)/np.maximum(rsum(dv,28),1),"buyers rising (7d vs 28d)":rsum(dtb,7)/np.maximum(rsum(dv,7),1)-rsum(dtb,28)/np.maximum(rsum(dv,28),1),
 "price flat but buyers aggressive":(lambda a,b:a-b)(np.argsort(np.argsort(np.nan_to_num(rsum(dtb,14)/np.maximum(rsum(dv,14),1)),1),1).astype(float),np.argsort(np.argsort(np.nan_to_num(rets(14)),1),1).astype(float))}
btc=IX["BTC"]; up=dc[:,btc]>np.array(sma(dc[:,btc],100))
for k,s in SC.items(): P("B "+k,weekly(rank(s)))
print("--- buys only, and only while Bitcoin is above its 100-day average")
for k in("strongest of 14 days","strongest of 28 days","strongest of 56 days","closest to their 60-day high","steady climbers (28 days per volatility)","calmest coins","aggressive buyers, 28 days"):
    W=weekly(rank(SC[k],short=False)); W[~up]=0; P("B buy the "+k,W)
W=weekly(rank(np.random.default_rng(1).random(dc.shape),20,short=False)); W[~up]=0; P("B (check) buy all 20, same Bitcoin rule",W)
W=weekly(rank(np.random.default_rng(1).random(dc.shape),20,long=False)); W[up]=0; P("B (check) short all 20 when Bitcoin is under it",W)
print("--- E. calendar on BTC, ETH, SOL")
M=[IX[n] for n in("BTC","ETH","SOL")]; d=np.arange(ND)+T0//86400; wd=(d+3)%7
for nm,ds in(("weekend: Friday close to Sunday close",(4,5)),("Sunday close to Monday close",(6,)),("Monday to Thursday",(6,0,1,2))):
    W=np.zeros_like(dc); 
    for i in M: W[np.isin(wd,ds)&alive[:,i],i]=1/3
    P("E buy "+nm,W)
dom=np.array((d).astype("datetime64[D]")-(d.astype("datetime64[D]").astype("datetime64[M]")),int) if False else (d.astype("datetime64[D]")-d.astype("datetime64[D]").astype("datetime64[M]").astype("datetime64[D]")).astype(int)
nx=np.r_[dom[1:],0]; W=np.zeros_like(dc)
for i in M: W[((dom>=26)|(dom<=2))&alive[:,i],i]=1/3
P("E buy around the turn of the month",W)
print("--- D. Coinbase premium (US buyers paying more)")
import sys; sys.path.insert(0,REPO); from tradedesk import data as D
b=D.load(D.cache_path(os.path.join(REPO,"data"),"BTC-USD",3600)); cb=np.full(ND*24,np.nan)
for x in b:
    i=(x[0]-T0)//3600
    if 0<=i<len(cb): cb[i]=x[4]
cb=ffill(cb)[23::24]; Z=DD; us=np.full(ND,np.nan)
for n in("BUSD","USDC","TUSD"):
    if n in Z.files:
        x=Z[n]; i=(x[:,0]//86400-T0//86400).astype(int); k=(i>=0)&(i<ND); v=np.full(ND,np.nan); v[i[k]]=x[k,4]; us=np.where(np.isnan(us),v,us)
pr=1e4*(cb*us/dc[:,btc]-1); print("premium days",np.isfinite(pr[s0:]).sum(),"median bp",np.nanmedian(pr[s0:]))
pr=ffill(pr)
for k in(3,7):
    z=sma(pr,k)-sma(pr,60)
    for nm,sg in(("follow",1),("against",-1)):
        W=np.zeros_like(dc)
        for i in M: W[:,i]=sg*np.sign(z)*np.minimum(1,.02/v30[:,i])/3*alive[:,i]
        P(f"D {nm} the {k}-day premium",W)
    W=np.zeros_like(dc)
    for i in M: W[:,i]=(z>0)*np.minimum(1,.02/v30[:,i])/3*alive[:,i]
    P(f"D buy only when the {k}-day premium is up",W)
print("--- C. order flow on each coin by itself")
sh=lambda k:rsum(dtb,k)/np.maximum(rsum(dv,k),1)
for k in(3,14):
    z=sh(k)-sh(60)
    for nm,sg in(("follow",1),("against",-1)):
        W=np.where(U20&alive,sg*np.sign(np.nan_to_num(z))*np.minimum(1,.02/v30),0)/20*1.5; P(f"C {nm} aggressive buyers, {k} days, 20 coins",W)
print("--- J. new coins: short from day 30 to day 120 after listing (every coin, not only the top 20)")
ok=[n for n in Z.files if n not in("USDC","BUSD","TUSD","PAX","USDP","FDUSD","DAI","USDS","SUSD","UST","USTC","EUR","GBP","AUD","AEUR","EURI","PAXG","XAUT","WBTC","WBETH","BETH","BNSOL","USD1","USDE","XUSD","BFUSD","RLUSD","TRY","RUB","BRL") and not(n[-2:]=="UP" and n not in("JUP","SYRUP","UP")) and not n.endswith(("DOWN","BULL","BEAR"))]
for a,zz in((30,120),(90,365)):
    g=np.zeros(ND); cnt=np.zeros(ND); rr=np.zeros((ND,)); ev=0
    act=np.zeros(ND); 
    for n in ok:
        x=Z[n]; i=(x[:,0]//86400-T0//86400).astype(int)
        if i[0]<s0-0: continue
        liq=x[max(0,a-10):a,5].mean() if len(x)>a+2 else 0
        if liq<5e6: continue
        ev+=1; q=np.r_[0,x[1:,4]/x[:-1,4]-1]; j=slice(a+1,min(zz+1,len(x))); w=.05
        g[i[j][i[j]<ND]]-=w*np.clip(q[j][i[j]<ND],-1,1.0); cnt[i[j][i[j]<ND]]+=1; g[i[a+1]]-=w*.0025; g[i[min(zz,len(x)-1)]]-=w*.0025
    g/=np.maximum(1,cnt*.05); e=np.cumprod(1+np.maximum(g[s0:],-.9)); RES[f"J {a}-{zz}"]=e; show(f"J short new coins, day {a} to {zz}",e,ev,"average held %.0f"%cnt[s0:].mean())
pickle.dump(RES,open("res2.pkl","wb"))
