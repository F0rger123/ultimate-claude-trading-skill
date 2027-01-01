"""Strong market: hold calm, steadily bought coins (long only, 0.5x). See NOTES.md."""
from strategy import prepare, simulate, smooth
import numpy as np
def run(data_dir):
    d=prepare(data_dir)
    score=d['rank'](d['rank'](d['taker14'])-d['rank'](d['max30'])-d['rank'](d['vol60']))
    W=np.zeros(d['C'].shape)
    for i in range(len(W)):
        if d['n'][i]<15: continue
        a=score[i]>.8; W[i,a]=.5/a.sum()
    W=smooth(W,7)*(d['breadth']>=.5)[:,None]
    return simulate(d,W)
