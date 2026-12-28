import sys,os,pickle,time
sys.path.insert(0,'research')
import stack_test as S
D=S.D;w,data,fresh,out=sys.argv[1:5];t0=time.time();r={}
for s,c in zip(S.F.PA.SYMS,S.NAMES[w]):
    p=D.cache_path(data,D.PERPS[s]["spot"],300) if w=='dev' else os.path.join(fresh,"%s-%s-USD.csv.gz"%(w,c))
    b=D.load(p);end=b[-1][0]+300;b=[x for x in b if x[0]>=end-(4*365+487)*86400]
    v={}
    for x in b:
        h=x[0]-x[0]%3600;v[h]=v.get(h,0)+x[5]
    r[s]=(end,[(x[0],x[1],x[2],x[3],x[4],v[x[0]]) for x in S.hourly(b)])
pickle.dump(r,open(out,'wb'));print(w,{s:len(x[1]) for s,x in r.items()},round(time.time()-t0))
