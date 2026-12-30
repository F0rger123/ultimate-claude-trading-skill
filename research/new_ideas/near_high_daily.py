"""One account, looked at once a day: enter the 4 nearest / furthest from their high, leave when a coin drops out of the nearest / furthest N."""
from near_high_trades import *
def simb(k=60,top=4,keepn=8,stop=.35,gross=1.0,mult=1,fund=.00024,score=None,cap=.25,lag=0,uni_=None):
    s=dc/rmax(hh,k) if score is None else score; U=U20 if uni_ is None else uni_; cash=1.; pos={}; eq=[]; n=0; tr=[]
    for d in range(s0-1,ND):
        if d>=s0:
            for i in list(pos):
                q,sd,e,st,t0=pos[i]; o,h,l=O[d,i],Hi[d,i],Lo[d,i]
                if o!=o: px=dc[d,i] if np.isnan(raw[d,i]) else None
                else: px=min(o,st) if sd>0 and l<=st else max(o,st) if sd<0 and h>=st else None
                if sd>0: cash-=fund*q*dc[d-1,i]
                if px is not None: g=q*sd*(px-e); cash+=g-(COST[i]+.0005)*mult*q*px; tr.append((names[i],sd,t0,d,e,px,g)); del pos[i]
        E=cash+sum(q*sd*(dc[d,i]-e) for i,(q,sd,e,st,t0) in pos.items())
        if d>=s0: eq.append(max(E,1e-4))
        x=d-lag; j=np.flatnonzero(U[x]&alive[d]&OKC&~np.isnan(s[x])&~np.isnan(v30[x]))
        if len(j)<10 or E<.02: continue
        r=j[np.argsort(-s[x,j])]; kn=min(keepn,len(r)//2); stay={1:set(r[:kn].tolist()),-1:set(r[-kn:].tolist())}
        for i in list(pos):
            q,sd,e,st,t0=pos[i]
            if i not in stay[sd]: px=dc[d,i]; g=q*sd*(px-e); cash+=g-COST[i]*mult*q*px; tr.append((names[i],sd,t0,d,e,px,g)); del pos[i]
        for sd,lst in((1,r),(-1,r[::-1])):
            c=lst[:top]; w=1/v30[x,c]; w=np.minimum(w/w.sum()*gross/2,cap); have=sum(p[1]==sd for p in pos.values())
            for i,wt in zip(c.tolist(),w):
                if have<top and i not in pos: px=dc[d,i]; q=wt*E/px; cash-=COST[i]*mult*q*px; pos[i]=(q,sd,px,px*(1-sd*stop),d); n+=1; have+=1
    return np.array(eq),n,tr
L2=lambda e:"last 2 years %.1f%% a year"%(100*((e[-1]/e[-731])**.5-1))
if __name__=="__main__":
    print(HEAD); P=lambda nm,**a:(lambda r:show(nm,r[0],r[1],L2(r[0])))(simb(**a))
    for kn in(5,6,7,8,9,10): P(f"leave when out of the {kn}",keepn=kn)
    print("around leave=7"); 
    for k in(30,45,75,90): P(f"  {k}-day high",k=k,keepn=7)
    for t in(3,5): P(f"  {t} up {t} down",top=t,keepn=7)
    for st in(.25,.5): P(f"  stop {st:.0%}",stop=st,keepn=7)
    P("  2x costs",mult=2,keepn=7); P("  one day late",lag=1,keepn=7); P("  70% size",gross=.7,keepn=7)
    P("  70% size, leave 8",gross=.7,keepn=8)
