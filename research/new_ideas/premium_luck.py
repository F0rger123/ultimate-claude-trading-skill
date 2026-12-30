"""Premium idea: luck and sturdiness, orders 1 hour after the signal, Coinbase prices."""
import os; REPO=os.path.dirname(os.path.dirname(os.getcwd()))
from ideas import *
import sys; sys.path.insert(0,REPO); from tradedesk import data as D
R=os.path.join(REPO,"data"); v30=volat(); G=[];VV=[]; C={}
for s in("BTC","ETH","SOL"):
    c=np.full(ND*24,np.nan)
    for x in D.load(D.cache_path(R,s+"-USD",3600)):
        i=(x[0]-T0)//3600
        if 0<=i<len(c): c[i]=x[4]
    c=ffill(c); C[s]=c; p=c[np.minimum(np.arange(ND)*24+24,len(c)-1)]; G.append(np.nan_to_num(np.r_[0,p[1:]/p[:-1]-1])); VV.append(np.nan_to_num(np.minimum(1,.02/v30[:,IX[s]])/3)*~np.isnan(p))
Rr=np.array(G).T; V=np.array(VV).T
def eq(on,mult=1):
    w=on[:,None]*V; g=np.zeros(ND); g[1:]=(w[:-1]*Rr[1:]).sum(1)-.00024*w[:-1].sum(1); g-=mult*.0008*np.abs(np.diff(w,axis=0,prepend=0)).sum(1); return np.cumprod(1+g[s0:])
from premium_break import st as sd_
b=IX["BTC"]; us=np.where(np.isnan(sd_("BUSD")),sd_("USDC"),sd_("BUSD")); us=np.where(np.isnan(us),sd_("TUSD"),us)
cb=C["BTC"][23::24]; pr=ffill(1e4*(cb*us/dc[:,b]-1)); usdc=ffill(1e4*(cb*np.where(np.isnan(sd_("USDC")),us,sd_("USDC"))/dc[:,b]-1))
z=sma(pr,3)-sma(pr,60); on=(z>0).astype(float); e=eq(on); print(HEAD); show("premium 3 vs 60 days",e,int((np.diff(on[s0:])>0).sum()),"2xcost %.1f  in the market %.0f%% of days"%(stats(eq(on,2))["yr"],100*on[s0:].mean())); show("USDC only for the dollar price",eq((sma(usdc,3)-sma(usdc,60)>0).astype(float)))
print("% a year for other settings (rows: short average, columns: long average 20,30,45,60,75,90,120)")
al_=[]
for k in(1,2,3,4,5,7,10,14):
    row=[]
    for n in(20,30,45,60,75,90,120): s=stats(eq((sma(pr,k)-sma(pr,n)>0).astype(float))); row.append(s["yr"]); al_.append((s["yr"],s["h1"],s["h2"],s["dd"]))
    print(f"{k:3}",np.round(row,0).astype(int).tolist())
al_=np.array(al_); print("made money:",(al_[:,0]>0).sum(),"of",len(al_),"both halves:",((al_[:,1]>0)&(al_[:,2]>0)).sum(),"middle",round(np.median(al_[:,0]),1),"at least 15%:",(al_[:,0]>=15).sum())
rng=np.random.default_rng(7); x=[]; q=on[s0-1:]
for k in rng.integers(20,len(q)-20,3000): o=on.copy(); o[s0-1:]=np.roll(q,int(k)); x.append(eq(o)[-1])
x=np.array(x); print("beats %.2f%% of 3,000 random dates; middle random %.1f%%, hold with same sizing %.1f%%"%(100*(x<e[-1]).mean(),100*(np.median(x)**(1/8)-1),stats(eq(np.ones(ND)))["yr"]))
np.savez("prem_final.npz",eq=e,on=on)
