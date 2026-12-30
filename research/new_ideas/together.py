"""Best five with the two new accounts, all in the desk's own engine, same trades the desk would make. From mid 2019."""
import os; REPO=os.path.dirname(os.path.dirname(os.getcwd()))
import sys,time,json,os; sys.path.insert(0,REPO)
from concurrent.futures import ProcessPoolExecutor
from tradedesk import paper as PA, portfolio as P, premium as PR, nearhigh as NH, data as D
from tradedesk.market import Market
import numpy as np
S=1564617600; W=""
ids=["pb_4h_volume_confirmed_donchian","pb_quiet_break_v2_weekdays","pb_4h_atr_trailing_trend","pb_4h_atr_trail_wkday","pb_4h_atr_trail_slow","pb_4h_donchian_stop25","US buyers","Near high"]
def spec(i):
    k=next(x for x in json.load(open(os.path.join(REPO,"tradedesk","kit_strategies.json"),encoding="utf-8")) if x["id"]==i.replace("pb_4h_donchian_stop25","pb_4h_volume_confirmed_donchian")); k=dict(k,cls=PA.REGISTRY[k["cls"]])
    return dict(k,params={"stop_atr":2.5}) if i=="pb_4h_donchian_stop25" else k
def one(i):
    if i=="Near high":
        DD=np.load(W+"daily.npz"); uni={int(k):v for k,v in json.load(open(W+"coins.json")).items()}; ns={n for v in uni.values() for n in v}
        data={n:[(int(a[0])//86400,a[1],a[2],a[3],a[4],a[5]) for a in DD[n]] for n in ns}; z=int(DD["BTC"][-1,0])
        c=NH.play(data,uni,S-86400,z,NH.NearHigh.defaults)["curve"]; tr=0
    else:
        ms={s:Market([b for b in D.load(D.cache_path(os.path.join(REPO,"data"),s+"-USD",3600)) if b[0]>=S-200*86400],s,3600) for s in PA.SYMS}
        b={"id":"x","cls":PR.USPremium,"mode":"perp","equity":10000.0,"cadence":"slow"} if i=="US buyers" else spec(i)
        cfg=PA._cfg(b); cfg.dd_policy=False; r=P.run(ms,PA._variants(ms,b,b.get("params") or {}),cfg,start_t=S,close_at_end=True); c=r["curve"]; tr=len(r["trades"])
    d={}
    for t,e in c: d[int((t-1)//86400)]=e/10000
    return i,d
if __name__=="__main__":
    with ProcessPoolExecutor(5) as ex: R=dict(ex.map(one,ids))
    ds=range(S//86400,min(max(d) for d in R.values())); A={}
    for i,d in R.items():
        v=[];l=1.
        for x in ds: l=d.get(x,l); v.append(l)
        A[i]=np.array(v)
    r={i:np.r_[v[0]-1,v[1:]/v[:-1]-1] for i,v in A.items()}; np.savez(W+"mix7.npz",**r)
    def st(x): e=np.cumprod(1+x); pk=np.maximum.accumulate(np.r_[1,e])[1:]; return 100*(e[-1]**(365.25/len(e))-1),100*(1-e/pk).max(),x.mean()/x.std()*365**.5
    h=len(ds)//2; y2=-730
    def line(k,x): a=st(x); b,c,l=st(x[:h]),st(x[h:]),st(x[y2:]); w=[100*(np.prod(1+x[j:j+91])-1) for j in range(0,len(x)-90,91)]; print(f"{k:44} {a[0]:5.1f} dd{a[1]:3.0f} {a[2]:5.2f} | {b[0]:5.1f} dd{b[1]:3.0f} | {c[0]:5.1f} dd{c[1]:3.0f} | last2y {l[0]:5.1f} dd{l[1]:3.0f} | losing quarters {sum(q<0 for q in w)}/{len(w)}")
    for i in ids: line(i,r[i])
    b5=np.mean([r[i] for i in ids[:5]],0); u,n=r["US buyers"],r["Near high"]
    line("BEST FIVE",b5); line("best five + US buyers (1/6)",(5*b5+u)/6); line("best five + near high (1/6)",(5*b5+n)/6); line("BEST SEVEN (1/7 each)",(5*b5+u+n)/7); line("half best five, quarter each",.5*b5+.25*u+.25*n)
    wk=lambda x:np.add.reduceat(x,np.arange(0,len(x),7)); print("moves together, weekly: US/b5 %.2f near/b5 %.2f US/near %.2f"%(np.corrcoef(wk(u),wk(b5))[0,1],np.corrcoef(wk(n),wk(b5))[0,1],np.corrcoef(wk(u),wk(n))[0,1]))
    yrs=np.array([time.gmtime(d*86400).tm_year for d in ds]); print("year       ",*range(2019,2027)); 
    for k,x in(("best five",b5),("US buyers",u),("near high",n),("best seven",(5*b5+u+n)/7)): print(f"{k:11}",*["%4.0f"%(100*(np.prod(1+x[yrs==y])-1)) for y in range(2019,2027)])
