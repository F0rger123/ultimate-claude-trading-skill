"""Closer look at 'buy weak closes, sell strong ones' on stock indexes. Is it real, and does it survive realistic orders?"""
import numpy as np,json,re
src=open("other_markets.py").read().split("S={}")[0]; exec(src)
def pn(w,s,cost=.0005): g=np.zeros(n); w=np.nan_to_num(w); g[1:]=w[:-1]*np.nan_to_num(ret[s][1:]); return g-cost*np.abs(np.diff(w,prepend=0))
def nextopen(w,s,cost=.0005): # decide at the close, trade at the next open
    o=adjo[s]; c=C[s]; g=np.zeros(n); w=np.nan_to_num(w); on=np.r_[0,o[1:]/c[:-1]-1]; dy=c/o-1
    p=np.r_[0,w[:-1]]; pp=np.r_[0,0,w[:-2]]; g=(1+pp*on)*(1+p*np.nan_to_num(dy))-1; return g-cost*np.abs(p-pp)
def st(g,m): e=np.cumprod(1+g[m]); pk=np.maximum.accumulate(e); return 100*(e[-1]**(252/len(e))-1),100*(1-e/pk).max(),g[m].mean()/g[m].std()*252**.5
a=yr>=2007; h1=a&(yr<=2016); h2=yr>=2017
def line(k,g,x=""): s=st(g,a); print(f"{k:52} {s[0]:5.1f} {s[1]:4.0f} {s[2]:5.2f} | {st(g,h1)[0]:5.1f} {st(g,h2)[0]:5.1f} | {x}")
W={}
for s in("SPY","QQQ","IWM","EFA","EEM","GLD","TLT","XLE"):
    ibs=(A[s][:,3]-A[s][:,2])/np.maximum(A[s][:,1]-A[s][:,2],1e-9); w=hold(ibs<.2,ibs>.8); W[s]=w
    line(s+" at the close",pn(w,s),f"in the market {100*w[a].mean():.0f}% of days, {int((np.diff(w[a])>0).sum()/20)} trades a year"); line(s+" at the next open",nextopen(w,s))
print("--- other settings, SPY / QQQ at the close")
for lo,hi in((.1,.9),(.15,.75),(.25,.75),(.3,.7),(.2,.5)):
    for s in("SPY","QQQ"):
        ibs=(A[s][:,3]-A[s][:,2])/np.maximum(A[s][:,1]-A[s][:,2],1e-9); line(f"{s} {lo}/{hi}",pn(hold(ibs<lo,ibs>hi),s))
print("--- long after a weak close, short after a strong one")
for s in("SPY","QQQ"):
    ibs=(A[s][:,3]-A[s][:,2])/np.maximum(A[s][:,1]-A[s][:,2],1e-9); line(s+" short side only",pn(-hold(ibs>.8,ibs<.2),s))
print("--- luck: same days in the market, moved to random dates")
rng=np.random.default_rng(3)
for s in("SPY","QQQ"):
    r=st(pn(W[s],s),a)[0]; x=[st(pn(np.where(a,np.roll(W[s],int(k)),0),s),a)[0] for k in rng.integers(50,n-50,2000)]; print(s,"beats",100*np.mean(np.array(x)<r),"% of random dates; middle random",round(np.median(x),1))
print("--- by year"); 
for s in("SPY","QQQ"): print(s,[round(100*(np.prod(1+pn(W[s],s)[yr==y])-1)) for y in range(2007,2027)],"hold",[round(100*(C[s][yr==y][-1]/C[s][yr==y-1][-1]-1)) for y in range(2007,2027)])
g=(pn(W["SPY"],"SPY")+pn(W["QQQ"],"QQQ"))/2; line("SPY+QQQ half each",g); line("same, 1.5x size",1.5*g-.5*.05/252*((W["SPY"]+W["QQQ"])/2>0)); line("same, 2x size",2*g-.05/252*((W["SPY"]+W["QQQ"])/2>0))
np.savez("ibs.npz",days=days,g=g,qqq=pn(W["QQQ"],"QQQ"),spy=pn(W["SPY"],"SPY"))
