import pandas as pd,numpy as np,io,random,json,hashlib
from zipfile import ZipFile
z=ZipFile('review_round8.zip');p=ZipFile('round8_preflight.zip')
a=ZipFile('audit_sample.zip');h=ZipFile('round7_d1_01_anomaly.zip')
for f in [z,p,a,h]:assert not f.testzip()
for line in p.read('SHA256SUMS_PRE.txt').decode().splitlines():
 k,n=line.split();n=n.split(':')[-1]
 for f in [p,z]:
  if n not in f.namelist() or hashlib.sha256(f.read(n)).hexdigest()!=k: print('mismatch',f.filename,n)
d=pd.read_csv(z.open('data/all_runs.csv')).set_index('run',verify_integrity=True)
rng=np.random.default_rng(424242);out=[];logs={}
for g,df in d.groupby('experiment'):
 t=df.copy();t['b']=t.index.str[:-2]
 def mat(k):return t.pivot(index='b',columns='case',values=k).dropna().values.T
 w=t.pivot(index='b',columns='case',values='n')
 if w.isna().any().any():print(w[w.isna().any(axis=1)])
 x,y=mat('total_p99');r=y/x;idx=rng.integers(len(x),size=(50000,len(x)))
 logs[g]=(np.log(r).mean(),np.log(r)[idx].mean(1))
 def ci(v,stat=np.mean):return np.quantile(stat(v[idx],axis=1),[.025,.975])
 u,v=mat('frac35');q,l=mat('rps')
 out.append([g,len(df),len(x),sum(r>1),r.mean(),*ci(r),np.median(r),*ci(r,np.median),np.mean(y-x),100*np.mean(v-u),np.mean(l/q),np.quantile((l/q)[idx].mean(1),.05)])
o=pd.DataFrame(out,columns='experiment rows pairs worse mean lo hi median medlo medhi diff_ms frac35_pp reported_rps_ratio p05'.split())
o.to_csv('summary.csv',index=False);print(o.round(4).to_string(index=False))
for g in ['F4','F2']:
 x,y=logs['F1'];u,v=logs[g];print('F1 vs',g,np.exp(x-u),np.exp(np.quantile(y-v,[.025,.975])))
batches=[ZipFile(io.BytesIO(a.read(f))) for f in a.namelist()]+[h]
out=[]
for b in batches:
 for f in b.namelist():
  if not f.endswith('requests.csv'):continue
  name=f.split('/')[-2];data=pd.read_csv(b.open(f));s=data.send_ns;e=data.done_ns
  if name not in d.index:
   if b==h:
    y=e-data.scheduled_ns;i=y.idxmax();print('D1',name,y[i]/1e6,(s[i]-data.scheduled_ns[i])/1e6,(e[i]-s[i])/1e6)
   continue
  m=json.loads(b.read(f.replace('requests.csv','client_meta.json')))
  origin=m.get('t0_ns',0)
  if 'rid' in data:
   assert np.array_equal(data.rid,np.arange(m['planned']))
   phase=random.Random(m['seed']).random()*.2
   sch=origin+((phase+(data.rid//600)*.2+(data.rid%600+.5)*.04/600)*1e9).astype('int64')
  else:sch=data.get('scheduled_ns',s)
  def q(y):return np.sort(y)[int(.99*len(y))]/1e6
  y=e-sch;keep=(sch>=origin+5e9)&(sch<origin+35e9)
  assert abs(q(y)-d.loc[name,'total_p99'])<.0001
  out.append([name,len(y),sum(keep),q(y),q(y[keep]),q((e-s)[keep]),sum((e>=origin+5e9)&(e<origin+35e9))/30,int((e<s).sum()),int((s<sch).sum())])
o=pd.DataFrame(out,columns='run n measured p99 p99_clean response_clean completions_per_s done_before_send early_send'.split())
print(o.round(3).to_string(index=False));o.to_csv('sample.csv',index=False)
