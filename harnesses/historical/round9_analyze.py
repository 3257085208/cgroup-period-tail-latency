"""Analyze stored results only. Technical smoke records never enter contrasts."""
from run import plan,schedule
import csv,gzip,json,sys
from pathlib import Path
import numpy as np

def estimate(records):
    by={(r['block'],r['schedule'],r['case']):r['p99_ms'] for r in records}
    diffs={}
    for b in range(20):
        try:
            ratios={s:np.log(by[b,s,'T6']/by[b,s,'T0']) for s in ['alternating','sweep']}
        except KeyError:continue
        diffs[b]=float(ratios['sweep']-ratios['alternating'])
    pairs=[(diffs[i]+diffs[i+1])/2 for i in range(0,20,2) if i in diffs and i+1 in diffs]
    result={'blocks':diffs,'complete_double_blocks':len(pairs)}
    if len(pairs)==10:
        x=np.random.default_rng(923).choice(pairs,(50000,10)).mean(axis=1)
        result['ratio']=float(np.exp(np.mean(pairs)))
        result['ci']=np.exp(np.percentile(x,[2.5,97.5])).tolist()
        for sign in ['1','-1']:
            result['direction_'+sign]=float(np.exp(np.mean([diffs[int(r['block'])] for r in plan if r['direction']==sign and r['order']=='0'])))
    return result

def run(folder):
    formal=folder.name=='formal'
    rows=[]
    for path in sorted(folder.glob('*/meta.json')):
        m=json.loads(path.read_text())
        if m['mode']!=folder.name: raise ValueError('mixed modes')
        p=m['plan']; block=int(p['block']);name=p['schedule']
        if formal and (p not in plan or len(m['before'])!=2): raise ValueError('configuration')
        with gzip.open(path.parent/'requests.csv.gz','rt') as f:
            rid,a,s,e=np.loadtxt(f,skiprows=1,delimiter=',',dtype=np.int64).T
        if not (np.array_equal(rid,np.arange(120000)) and np.array_equal(a,schedule(p)) and np.all((a<=s)&(s<=e))):
            raise ValueError(path.parent.name)
        origin=a[::600]-40000000//1200
        def p99(x):return float(np.sort(x)[118800]/1e6)
        def count(x):return (x.reshape(200,600)<=origin[:,None]+40000000).sum(axis=1)
        outstanding=np.arange(200)*600-np.searchsorted(np.sort(e),origin,side='right')
        rows.append(dict(block=block,schedule=name,case=p.get('case','unlimited'),requests=len(a),
            p99_ms=p99(e-a),dispatch99_ms=p99(s-a),response99_ms=p99(e-s),
            sent40=np.median(count(s)),done40=np.median(count(e)),
            backlog_cycles=int(sum(outstanding>0)),max_outstanding=int(max(outstanding)),
            late_end=int(sum(e>40000000000))))
    if len(rows)!=(120 if formal else 3) or len(set((r['block'],r['schedule'],r['case']) for r in rows))!=len(rows):raise ValueError('incomplete or duplicate trials')
    with (folder/'summary.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    if formal:(folder/'interaction.json').write_text(json.dumps(estimate(rows),indent=2))

if __name__=='__main__':
    if sys.argv[1:] not in (['smoke'],['formal']): raise SystemExit('smoke | formal')
    run(Path(sys.argv[1]))
