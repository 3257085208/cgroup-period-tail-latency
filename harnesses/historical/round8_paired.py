"""Exploratory paired geometric mean, percentile bootstrap by block."""
import numpy as np
import pandas as pd
from pathlib import Path
root=Path(__file__).resolve().parent
d=pd.read_csv(root/'requests_summary.csv')
assert len(d)==132 and d.run.is_unique
rows=[]
for tag,n in [('f1',40),('f1r',6),('f4',20)]:
    a=d[d.run.str.startswith(tag+'_')].copy()
    a['block']=a.run.str[:-2]
    a['case']=a.run.str[-2:]
    def paired(column):
        x=a.pivot(index='block',columns='case',values=column)
        assert x.shape==(n,2) and x.notna().all().all()
        return x.T0,x.T6
    t,u=paired('total_ms')
    v=np.log(u/t).to_numpy()
    lo,hi=np.exp(np.percentile(np.random.default_rng(712).choice(v,(50000,n)).mean(axis=1),[2.5,97.5]))
    x,y=paired('frac35')
    rows.append([tag,n,int((u>t).sum()),np.exp(v.mean()),lo,hi,100*(y-x).mean(),a.formal.sum(),(u/t).mean()])
out=pd.DataFrame(rows,columns='protocol pairs higher ratio low high delta35_pp requests arithmetic_ratio'.split())
print(out.to_string(index=False))
out.to_csv(root/'paired.csv',index=False)
