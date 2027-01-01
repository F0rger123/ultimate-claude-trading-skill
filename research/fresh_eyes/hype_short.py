"""Weak market: long BTC, short the most lottery-like alts, dollar for dollar. See NOTES.md."""
import os, numpy as np, warnings
STAB=set("USDSOLD USDC BUSD TUSD USDP PAX DAI FDUSD UST USTC SUSD USDS USDSB EUR GBP AUD BIDR BRL RUB TRY UAH NGN ZAR IDRT BVND VAI GUSD EURI AEUR USDE USD1 XUSD BFUSD PAXG XAUT WBTC WBETH BETH WETH STETH BNSOL FRAX RLUSD EURS U BULL BEAR".split())
LEV=set(a+s for a in "BTC ETH BNB XRP EOS ADA LINK TRX DOT LTC XTZ UNI SXP FIL YFI BCH AAVE SUSHI XLM 1INCH".split() for s in("UP","DOWN","BULL","BEAR"))
TOP=60; MINVOL=2e6; AGE=60; BREADTH_MA=50; PICK=.2; SPREAD_DAYS=7; SIZE=.5
def roll(x,n,f='mean',minp=None):
    minp=minp or n; ok=np.isfinite(x); z=np.zeros((1,)+x.shape[1:])
    s=np.concatenate([z,np.cumsum(np.where(ok,x,0),0)]); c=np.concatenate([z,np.cumsum(ok,0)])
    i=np.arange(len(x))+1; j=np.maximum(i-n,0); S=s[i]-s[j]; K=c[i]-c[j]
    return np.where(K>=minp,S if f=='sum' else S/np.maximum(K,1),np.nan)
def smooth(W,n): return roll(W,n,minp=1)
def prepare(data_dir):
    warnings.filterwarnings('ignore'); np.seterr(all='ignore')
    z=np.load(os.path.join(data_dir,'daily.npz')); N=[];A=[]
    for k in z.files:
        b=k[:-4] if k.endswith('USDT') else k
        if b in STAB or b in LEV: continue
        if len(z[k]) and z[k][0,0]>1735689600 and b.endswith('B') and b not in('BNB','SHIB','ARB','CKB','GNB','BB','TRB','YB','OMB'): continue  # stock tokens, not coins
        a=z[k]
        if len(a): N.append(b);A.append(a)
    t0=int(min(a[0,0] for a in A)//86400);t1=int(max(a[-1,0] for a in A)//86400);T=t1-t0+1;M=len(N)
    O,C,V,B=(np.full((T,M),np.nan) for _ in range(4))
    for j,a in enumerate(A):
        i=(a[:,0]//86400).astype(int)-t0
        for X,f in((O,1),(C,4),(V,5),(B,6)): X[i,j]=a[:,f]
    pc=np.full((T,M),np.nan); pc[1:]=C[:-1]; r=C/pc-1; lr=np.log(C/pc)
    vol=np.sqrt(np.maximum(roll(lr*lr,60)-roll(lr,60)**2,0)); mx=np.full((T,M),np.nan)
    for i in range(30,T): mx[i]=np.nanmax(r[i-29:i+1],0)
    mv=roll(V,30); age=np.cumsum(np.isfinite(C),0); b=N.index('BTC'); U=np.zeros((T,M),bool)
    for i in range(T):
        # coins with under 1% daily wobble are pegged things: left out
        k=np.where((mv[i]>MINVOL)&(age[i]>=AGE)&np.isfinite(C[i])&(vol[i]>.01))[0]; k=k[k!=b]
        U[i,k[np.argsort(-mv[i,k],kind='stable')][:TOP]]=True
    def rank(x):
        R=np.full((T,M),np.nan)
        for i in range(T):
            k=np.where(U[i]&np.isfinite(x[i]))[0]
            if len(k)>=5: R[i,k[np.argsort(x[i,k],kind='stable')]]=(np.arange(len(k))+.5)/len(k)
        return R
    ma=roll(C,BREADTH_MA); br=np.nanmean(np.where(U&np.isfinite(ma),C>ma,np.nan),1)
    br=roll(br[:,None],5,minp=1)[:,0]
    fee=np.array([.001 if n in('BTC','ETH','SOL') else .0015 for n in N])
    return dict(t=(np.arange(T)+t0)*86400,N=N,O=O,C=C,U=U,n=U.sum(1),vol60=vol,max30=mx,taker14=roll(B,14)/roll(V,14),breadth=br,rank=rank,btc=b,fee=fee)
def simulate(d,W):
    "W[i] decided after close of day i, traded at the open of day i+1"
    O,C,fee=d['O'],d['C'],d['fee']; T,M=C.shape; h=np.zeros(M); pC=np.full(M,np.nan); out=[]; start=None
    for i in range(1,T):
        if start is None and d['n'][i-1]>=15: start=i
        live=np.isfinite(O[i])&np.isfinite(C[i]); g=np.where(live&np.isfinite(pC),O[i]/pC-1,0)
        eq=1+(h*g).sum(); h1=h*(1+g); n=np.where(live,W[i-1]*eq,0); eq-=(np.abs(n-h1)*fee).sum()
        r=np.where(live,C[i]/O[i]-1,0); eq+=(n*r).sum()-.0003*np.maximum(n,0).sum()
        h=n*(1+r)/eq; pC=np.where(live,C[i],np.nan)
        if start is not None: out.append((int(d['t'][i]),float(eq-1)))
    return out
def run(data_dir):
    d=prepare(data_dir); R=d['rank'](d['max30']); W=np.zeros(d['C'].shape)
    for i in range(len(W)):
        if d['n'][i]<15: continue
        a=R[i]>1-PICK; W[i,a]=-SIZE/a.sum()
    W=smooth(W,SPREAD_DAYS); W[:,d['btc']]-=W.sum(1)
    return simulate(d,W*(d['breadth']<.5)[:,None])
