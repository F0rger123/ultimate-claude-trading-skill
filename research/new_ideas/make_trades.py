import os,sys,pickle,json,time
from concurrent.futures import ProcessPoolExecutor
from strat import *
END=int(np.load("h/BTC.npy")[-1,0])//86400*86400
def flow(k):  # share of volume where buyers were the aggressive side, against its own last 30 days
    def f(v,tb):
        s=np.where(v>0,tb/np.maximum(v,1e-9),np.nan); s=np.nan_to_num(s,nan=.5); x=sma(s,k); return x-sma(s,180)
    return f
def one(n):
    t,g=grid([n],END); g=g[n]; T={}
    for k,f in FIVE.items(): T[k]=f(g)
    T["Donchian 2.5"]=donchian(g,2.5); T["Donchian any volume"]=donchian(g,2.8,0)
    for k in(1,6): T[f"Donchian with flow {k}"]=donchian(g,2.8,1.5,flow(k)); T[f"Donchian against flow {k}"]=donchian(g,2.8,1.5,lambda v,tb,k=k:-flow(k)(v,tb))
    T["Donchian no volume, with flow"]=donchian(g,2.8,0,flow(1))
    o,h,l,c=g[:4]; p=np.r_[np.nan,c[:-1]]; r=c/p-1; sd=np.sqrt(sma(np.nan_to_num(r)**2,720)); sd=np.r_[np.nan,sd[:-1]]; vm=sma(g[4],168); vm=np.r_[np.nan,vm[:-1]]; a=atr(h,l,c); no=np.zeros(len(c),bool); warm=np.arange(len(c))>np.argmax(~np.isnan(c))+800
    for z in(5,8):
        dn=(r<-z*sd)&(g[4]>4*vm)&warm; upx=(r>z*sd)&(g[4]>4*vm)&warm
        for hh in(24,72):
            T[f"Buy crashes {z}x, {hh}h"]=walk(g,1,dn,no,no,no,4*a,hh); T[f"Ride spikes {z}x, {hh}h"]=walk(g,1,upx,no,no,no,4*a,hh); T[f"Fade spikes {z}x, {hh}h"]=walk(g,1,no,upx,no,no,4*a,hh)
    return n,T,g.astype(np.float32)
if __name__=="__main__":
    names=sorted(f[:-4] for f in os.listdir("h")); t0=time.time(); tr={}; G=[]
    M=np.lib.format.open_memmap("cube.npy","w+",np.float32,(len(names),6,(END-T0)//H))
    with ProcessPoolExecutor(7) as ex:
        for i,(n,T,g) in enumerate(ex.map(one,names)): tr[n]=T; M[i]=g
    M.flush(); pickle.dump((names,END,tr),open("trades.pkl","wb")); print(len(names),"coins",round(time.time()-t0),"s")
