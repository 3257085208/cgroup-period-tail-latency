"""Reconstruct arrival counts, then bound formal-window exceedances."""
from window import schedule
from pathlib import Path
from zipfile import ZipFile
import numpy as np,pandas as pd,json,shlex
d=pd.read_csv('data/redis.csv').set_index('run',verify_integrity=True)
rows=[]
for name in ['f1_async_burst','f4_poisson']:
 for b in json.loads(Path('data/'+name+'.json').read_text())['runs']:
  r=d.loc[b['run_id']];kv=shlex.split(b['args']);a=dict(zip(kv[::2],kv[1::2]))
  m=dict(rate_avg=float(a['--rate-avg']),pattern=a['--pattern'],warm=5,duration=30,seed=int(a['--seed']),period_ms=float(a.get('--period-ms',200)),active_ms=float(a.get('--active-ms',40)))
  t=np.fromiter(schedule(m),dtype=float)
  n=len(t);w=int((t<5).sum());f=n-w
  y=round(r.frac35*n)
  assert n==r.n and abs(y-r.frac35*n)<1e-6 and t[-1]<35,(r.name,n,r.n)
  rows.append([r.name,r.experiment,b['block'],r['case'],m['seed'],n,w,f,y,max(0,y-w)/f,min(f,y)/f])
x=pd.DataFrame(rows,columns='run experiment block case seed n warm formal above35 lower upper'.split())
x.to_csv('data/counts.csv',index=False)
print(x.groupby(['experiment','case'])[['lower','upper']].mean())
k=x[x.experiment=='F1'].set_index('run',drop=False)
s=pd.read_csv('data/formal.csv').set_index('run')
for i in k.index.intersection(s.index):assert k.loc[i,'lower']<=s.loc[i,'frac35']<=k.loc[i,'upper']
a,b=[k[k.case==g].set_index('block').sort_index() for g in ['T0','T6']]
assert (a.seed==b.seed).all() and (a.formal==90000).all() and (b.formal==90000).all()
v=pd.DataFrame({'lower_pp':100*(b.lower-a.upper),'upper_pp':100*(b.upper-a.lower)})
v.to_csv('data/bounds.csv')
print(v.describe(),sum(v.lower_pp>0),v[v.lower_pp<=0])
r=np.random.default_rng(424242)
boot=v.values[r.integers(40,size=(50000,40))].mean(1)
print(np.quantile(boot,[.025,.975],axis=0))
print(v.apply(lambda x: ((x.sum()-x)/39).min()))
def excess(frame):
 y=frame.n*d.loc[frame.run,'frac50'].to_numpy()
 assert (abs(y-y.round())<1e-6).all()
 return (y.round()-frame.warm).clip(lower=0)/frame.formal,y.round().clip(upper=frame.formal)/frame.formal
l0,h0=excess(a);l6,h6=excess(b)
v['lower50_pp']=100*(l6-h0);v['upper50_pp']=100*(h6-l0)
print(v.mean(),sum(v.lower50_pp>0))
v.to_csv('data/bounds.csv')
