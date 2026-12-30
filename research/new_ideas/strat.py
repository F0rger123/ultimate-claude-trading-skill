"""The best five, rewritten for whole arrays (checked against the engine), usable on any coin."""
from lib import *
def four(g):
    o,h,l,c,v,tb=bars(g,4); return o,h,l,ffill(c) if False else c,v,tb
def donchian(g,stop=2.8,vr=1.5,flow=None):
    o,h,l,c,v,tb=bars(g,4); a=atr(h,l,c); e5,e2=ema(c,50),ema(c,200); va=sma(v,20); hh,ll=roll(h,30,"max"),roll(l,30,"min")
    warm=np.arange(len(c))>np.argmax(~np.isnan(c))+200; ok=(v>vr*va)&warm; up=e5>e2; L=(c>hh)&up&ok; S=(c<ll)&~up&ok
    if flow is not None: f=flow(v,tb); L&=f>0; S&=f<0
    return walk(g,4,L,S,c<roll(l,10,"min"),c>roll(h,10,"max"),stop*a,126)
def trail(g,stop=3.0,n=10,wk=False):
    o,h,l,c,v,tb=bars(g,4); a=atr(h,l,c); e=ema(c,100); e6=np.r_[[np.nan]*6,e[:-6]]; hc,lc=roll(c,n,"max"),roll(c,n,"min"); p=np.r_[np.nan,c[:-1]]; hp,lp=np.r_[np.nan,hc[:-1]],np.r_[np.nan,lc[:-1]]
    N=len(c); warm=np.arange(N)>np.argmax(~np.isnan(c))+100
    L=(c>e)&(e>e6)&(c>hc)&(p<=hp)&warm; S=(c<e)&(e<e6)&(c<lc)&(p>=lp)&warm
    if wk: d=((np.arange(N)*4+4)//24+(T0//86400)+3)%7; L&=d<5; S&=d<5
    out=[]; free=-1; O,HI,LO=g[0],g[1],g[2]; M=len(O)
    for i in np.flatnonzero(L|S).tolist():
        s=1 if L[i] else -1; t=(i+1)*4
        if t<=free or t>=M-1 or not a[i]>0 or O[t]!=O[t]: continue
        E=O[t]; dist=stop*a[i]; st=max(E-s*dist,E*.02); best=h[i] if s>0 else l[i]; done=None
        for j in range(i+1,min(i+1+180,N)):
            w=(LO[j*4:j*4+4]<=st) if s>0 else (HI[j*4:j*4+4]>=st)
            if w.any(): k=j*4+int(w.argmax()); done=(k,min(O[k],st) if s>0 else max(O[k],st),1); break
            if c[j]==c[j]: best=max(best,h[j]) if s>0 else min(best,l[j])
            if (c[j]-e[j])*s<0 or (c[j]-(best-s*stop*a[j]))*s<0 or j==min(i+180,N-1):
                k=min((j+1)*4,M-1)
                if O[k]==O[k]: done=(k,O[k],0); break
        if done is None: k=int(np.flatnonzero(~np.isnan(g[3]))[-1]); done=(k,g[3][k],0)
        out.append((t,done[0],s,E,done[1],abs(E-st),done[2])); free=done[0]-1
    return out
def quiet(g,n=48):
    o,h,l,c=g[:4]; N=len(c); a=atr(h,l,c); up=np.diff(h,prepend=np.nan); dn=-np.diff(l,prepend=np.nan)
    tr=a; pd=100*wilder(np.where((up>dn)&(up>0),up,0.),14)/tr; md=100*wilder(np.where((dn>up)&(dn>0),dn,0.),14)/tr; adx=wilder(100*abs(pd-md)/np.maximum(pd+md,1e-9),14)
    b=bars(g,4)[3]; e4=ema(b,200); k=(np.arange(N)+1)//4-2; e=np.where(k>=0,e4[np.maximum(k,0)],np.nan); e3=ema(c,30); p=np.r_[np.nan,c[:-1]]; pe=np.r_[np.nan,e3[:-1]]
    hr=np.arange(N)+1; d=(hr//24+T0//86400+3)%7; H_=hr%24; wk=((d>0)|(H_>=5))&(d<5)&((d<4)|(H_<21)); warm=np.arange(N)>np.argmax(~np.isnan(c))+800
    ok=(a/c<.015)&(adx>=22)&wk&warm
    return walk(g,1,(c>roll(h,n,"max"))&(c>e)&ok,(c<roll(l,n,"min"))&(c<e)&ok,(c<e3)&(p>=pe),(c>e3)&(p<=pe),3.5*a,240)
FIVE={"Donchian":donchian,"Quiet Break":quiet,"4h trail":trail,"trail weekdays":lambda g:trail(g,wk=True),"trail slow":lambda g:trail(g,3.5,16)}
