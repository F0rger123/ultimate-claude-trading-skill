from ideas import *
import pickle
nm,END,TR=pickle.load(open('trades.pkl','rb')); cube=np.load('cube.npy',mmap_mode='r'); CI={n:i for i,n in enumerate(nm)}; names=[n for n in nm if not(n.endswith('B') and n not in('BNB','SHIB','ARB','TRB'))]
_c={}
def ch(n):
    if n not in _c: _c[n]=ffill(np.asarray(cube[CI[n],3],np.float64))
    return _c[n]
t=np.arange(T0,END,3600); K=("Donchian","Quiet Break","4h trail","trail weekdays","trail slow"); MA=["BTC","ETH","SOL"]
RES={}
def P(name,eq,n="",x=""): RES[name]=eq; return show(name,eq,n,x)
um=[(k,set(v)) for k,v in sorted(uni.items())]; import bisect; uk=[k for k,_ in um]
def inu(n,i,k=20): 
    j=bisect.bisect_right(uk,T0+i*3600)-1; return j>=0 and n in uni[uk[j]][:k]
def tr(k,coins=None,top=0,flt=None):
    return [(n,x) for n in (coins or names) for x in TR[n][k] if (not top or inu(n,x[0],top)) and (flt is None or flt(n,x))]
def acct(k,coins=None,top=0,**kw):
    T=tr(k,coins,top,kw.pop("flt",None)); fee=.0008 if coins==MA else .0014; return port(T,{n:ch(n) for n in {a for a,_ in T}},t,fee=fee,**kw)
def five(name,coins=None,top=0,ks=K,**kw):
    R=[acct(k,coins,top,**kw) for k in ks]; e=np.mean([r[0] for r in R],0); P(name,e,sum(r[1] for r in R)); return e
print(HEAD); print("--- A. same best five, more coins")
B=five("A Best five on BTC, ETH, SOL (what we run)",MA)
for k in K: P("    "+k,*acct(k,MA)[:2])
alt=[n for n in names if n not in MA]
five("A Best five on the 20 biggest coins, risk 0.5%",None,20,risk=.005); five("A same, risk 1%",None,20); five("A same, risk 0.5%, room for 3x",None,20,risk=.005,cap=3.)
five("A 10 biggest, risk 0.5%",None,10,risk=.005,cap=1.5); five("A 20 biggest without BTC, ETH, SOL",alt,20,risk=.005)
for k in K: P("    20 coins: "+k,*acct(k,None,20,risk=.005)[:2])
print("--- C. who is the aggressor? (order flow)")
for k in("Donchian any volume","Donchian with flow 1","Donchian against flow 1","Donchian with flow 6","Donchian against flow 6","Donchian no volume, with flow","Donchian 2.5"):
    P("C "+k+", 3 coins",*acct(k,MA)[:2]); P("C "+k+", 20 coins",*acct(k,None,20,risk=.005)[:2])
print("--- F. crashes and spikes")
for k in TR["BTC"]:
    if "x," in k: P("F "+k+", 20 coins",*acct(k,None,20,risk=.005)[:2])
pickle.dump(RES,open("res1.pkl","wb"))

btc=ch("BTC"); ND2=len(btc)//24; r=np.r_[0,btc[1:]/btc[:-1]-1][:ND2*24].reshape(ND2,24)
print("BTC average move per hour of day, 0.01%, 2018-22:",np.round(1e4*r[s0:s0+1461].mean(0),1).tolist()); print("                                         2022-26:",np.round(1e4*r[s0+1461:].mean(0),1).tolist())
def clock(name,g): e=np.cumprod(1+g[s0:]-.0016*(g[s0:]!=0)); show(name,e,"","before costs %.1f"%stats(np.cumprod(1+g[s0:]))["yr"])
clock("E BTC only 21:00-24:00 UTC",np.prod(1+r[:,21:24],1)-1); clock("E BTC only 14:00-21:00 UTC (US day)",np.prod(1+r[:,14:21],1)-1)
