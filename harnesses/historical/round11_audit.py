"""Reconstruct R10 measurements without calling the original analysis."""
import json,hashlib,zipfile,gzip,csv
from pathlib import Path
import numpy as np,pandas as pd
root=Path('../round10')
files=root/'results/LEC-069'
with zipfile.ZipFile(next(files.glob('*meta.zip'))) as z:
    freeze=json.loads(z.read('freeze.json'))
    assert freeze['kit']==(root/'KIT.sha256').read_text()
    for line in freeze['kit'].splitlines():
        h,n=line.split()
        assert hashlib.sha256((root/n).read_bytes()).hexdigest()==h
    original=pd.read_csv(z.open('summary.csv'))
    pre=json.loads(z.read('analysis.json'))
plan=pd.read_csv(root/'plan.csv')
rows=[]; traces={}
for rec in json.loads((files/'MANIFEST.json').read_text()):
    p=files/rec['file']
    assert hashlib.sha256(p.read_bytes()).hexdigest()==rec['sha256']
    if '_formal_' not in p.name: continue
    with zipfile.ZipFile(p) as z:
        for n in z.namelist():
            if not n.endswith('/meta.json'):continue
            m=json.loads(z.read(n));r=m['plan']
            assert m['mode']=='formal' and m['seconds']==30
            with gzip.GzipFile(fileobj=z.open(n[:-9]+'requests.csv.gz')) as f:
                i,a,s,e=pd.read_csv(f,dtype='int64').values.T
            assert ((a<=s)&(s<=e)&(a>=0)&(a<30e9)).all()
            carry=np.nan
            if r['work']=='closed':
                assert (a==s).all()
                for k in range(16):
                    ids=i%16==k
                    assert ids.any() and np.array_equal(i[ids],k+16*np.arange(ids.sum()))
                    assert np.all(s[ids][1:]>=e[ids][:-1])
            else:
                assert np.array_equal(i,np.arange(90000))
                assert np.array_equal(a,(i//600)*200000000+((i%600)*2+1)*40000000//1200)
                carry=int(sum(e>=(i//600+1)*200000000))
            if r['split']=='test' and r['work'] in ['burst','closed'] and r['case'] in ['H5','H100']:
                traces[r['block'],r['work'],r['case']]=(np.sort(e-a),sum(e<30e9)/30)
            def q(x):return np.partition(x,int(len(x)*.99))[int(len(x)*.99)]/1e6
            stats=[dict(line.split() for line in m[k][1].splitlines()) for k in ['before','after']]
            counters={k:int(stats[1][k])-int(stats[0][k]) for k in ['usage_usec','nr_throttled','throttled_usec']}
            rows.append(dict(**r,n=len(i),p99=q(e-a),dispatch=q(s-a),response=q(e-s),rps=sum(e<30e9)/30,late=sum(e>=30e9),carry=carry,origin=m['origin_ns'],**counters))
    print(p.name,len(rows),flush=True)
d=pd.DataFrame(rows).sort_values('origin').reset_index(drop=True)
assert len(d)==400
for source in [plan,original,pd.read_csv('../v11/data/r10_runs.csv')]:
    pd.testing.assert_frame_equal(d[source.columns],source.sort_values(['block','order']).reset_index(drop=True),check_dtype=False,check_exact=True)
d.to_csv('verified.csv',index=False)
print(d.groupby(['work','case'])[['usage_usec','nr_throttled','throttled_usec']].median())
# Synthetic mixtures use whole stationary arms, not dynamic replays.
def quantile(samples):
    x=np.concatenate([a for a,w in samples])
    w=np.concatenate([np.full(len(a),float(v)/len(a)) for a,v in samples])
    k=np.argsort(x)
    return x[k[np.searchsorted(np.cumsum(w[k]),.99*w.sum(),side='right')]]/1e6
mix=[]
for i in range(10,20):
    for mode in ['burst','closed']:
        for lag in [0,5,10,15,30]:
            best,prior=('H100','H5') if mode=='burst' else ('H5','H100')
            a,rate=traces[i,mode,best]
            b,other=traces[i,mode,prior]
            baseline=traces[i,mode,'H5'][0]
            ref=baseline[int(len(baseline)*.99)]/1e6
            q=a[int(len(a)*.99)]/1e6 if not lag else quantile([(a,(60-lag)*rate),(b,lag*other)])
            mix.append([i,mode,lag,q,ref,q/ref])
mix=pd.DataFrame(mix,columns=['block','mode','lag_s','synthetic_ms','fixed_ms','ratio'])
mix.to_csv('mixture.csv',index=False)
print(np.exp(np.log(mix.pivot(index=['block','lag_s'],columns='mode',values='ratio')).groupby(level=1).mean()))
summary=np.exp(np.log(mix.pivot(index=['block','lag_s'],columns='mode',values='ratio')).groupby(level=1).mean())
summary['both']=np.sqrt(summary.burst*summary.closed)
summary['balanced_start_H5']=summary.burst**.5*summary.closed**.375
summary.to_csv('lag_summary.csv')
