"""Read selected Lua experiment zip files (including nested audit samples). No extraction."""
import sys,io,json,random,zipfile
from pathlib import Path
import numpy as np
import pandas as pd
def schedule(m):
 r=random.Random(m['seed']);rate=m['rate_avg'];end=m['warm']+m['duration']
 if m['pattern']=='burst':
  p=m['period_ms']/1000;w=m['active_ms']/1000;n=round(rate*p);phase=r.random()*p
  for k in range(int(end/p)+2):
   for j in range(n):
    t=phase+k*p+(j+.5)*w/n
    if t<=end:yield t
 elif m['pattern']=='poisson':
  t=0
  while (t:=t+r.expovariate(rate))<=end:yield t
 else:raise ValueError(m['pattern'])
def records(src):
 with zipfile.ZipFile(src) as z:
  for f in z.namelist():
   if f.endswith('.zip'):yield from records(io.BytesIO(z.read(f)))
   if not f.endswith('/requests.csv'):continue
   name=Path(f).parent.name
   if not name.startswith(('f1','f2','f3','f4')):continue
   m=json.loads(z.read(f[:-12]+'client_meta.json'));x=pd.read_csv(z.open(f))
   o=m.get('t0_ns',0);s=x.send_ns-o;e=x.done_ns-o
   lo=int(m.get('warm',5)*1e9);hi=lo+int(m.get('duration',30)*1e9)
   if 'rid' in x:
    times=np.array([int(t*1e9) for t in schedule(m)],dtype=np.int64)
    if not np.array_equal(np.sort(x.rid),np.arange(len(times))):raise ValueError('missing/duplicate IDs: '+name)
    a=pd.Series(times[x.rid]);full=True
   else:a=x.get('scheduled_ns',s);full=False
   if not ((a<=s)&(s<=e)).all():raise ValueError('clock order: '+name)
   if 'status' in x and not (x.status==':').all():raise ValueError('check replies: '+name)
   keep=(a>=lo)&(a<hi)
   def p99(y):
    t=np.sort(y[keep]);return t[int(.99*len(t))]/1e6
   yield dict(run=name,n=len(a),formal=keep.sum(),total_ms=p99(e-a),dispatch_ms=p99(s-a),response_ms=p99(e-s),frac35=((e-a)[keep]>35e6).mean(),completion_rps=((e>=lo)&(e<hi)).sum()*1e9/(hi-lo),includes_carry_in=full,seed=m.get('seed'),iters=m.get('lua_iters'))
if __name__=='__main__':
 df=pd.DataFrame(t for path in sys.argv[1:] for t in records(path))
 df.set_index('run',verify_integrity=True).sort_index().to_csv(sys.stdout)
