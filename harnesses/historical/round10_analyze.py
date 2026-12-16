"""Evaluate prespecified contrasts. Offline lookup assumes known workload labels."""
from pathlib import Path
import gzip,json,sys,math,csv
import numpy as np
from plan import design,periods
def summary(folder):
    result=[]
    for path in sorted(folder.glob('*/meta.json')):
        m=json.loads(path.read_text());p=m['plan'];dur=m['seconds']
        assert m['mode']==folder.name
        with gzip.open(path.parent/'requests.csv.gz','rt') as f:
            i,a,s,e=np.loadtxt(f,delimiter=',',skiprows=1,dtype=np.int64).T
        assert np.all((a<=s)&(s<=e)) and a.min()>=0 and a.max()<dur*1e9
        closed=p['work']=='closed'
        if closed:
            assert np.array_equal(a,s)
            for k in range(16):
                ids=i[i%16==k]
                assert len(ids)>0 and np.array_equal(ids,np.arange(len(ids))*16+k)
        else:
            assert np.array_equal(i,np.arange(dur*3000))
            assert np.array_equal(a,i//600*200000000+(2*(i%600)+1)*40000000//1200)
        def pc(v):return float(np.sort(v)[int(.99*len(v))]/1e6)
        result.append(dict(**p,n=len(i),p99=pc(e-a),dispatch=pc(s-a),response=pc(e-s),rps=float(sum(e<dur*1e9)/dur),late=int(sum(e>=dur*1e9)),carry=None if closed else int(sum(e>=(i//600+1)*200000000)),origin=m['origin_ns']))
    return result

def analyze(rows):
    assert len(rows)==400
    for p,r in zip(design(),sorted(rows,key=lambda r:r['origin'])):
        assert all(p[k]==r[k] for k in p)
    d={(r['block'],r['work'],r['case']):r for r in rows}
    def series(w,c,key='p99'):
        return np.log([d[b,w,c][key] for b in range(20)])
    def ci(x):
        u=x.reshape(-1,2).mean(axis=1)
        means=np.random.default_rng(10077).choice(u,(50000,len(u))).mean(axis=1)
        return [float(np.exp(x.mean())),*np.exp(np.percentile(means,[2.5,97.5])).tolist()]
    result={}
    for w in ['burst','closed','get','nginx']:
        result[w]=ci(series(w,'H5')-series(w,'H50'))
    effect={k:series('burst',k+'5')-series('burst',k+'50') for k in 'HES'}
    result['equal_hierarchy']=ci(effect['E'])
    result['single']=ci(effect['S'])
    result['parent_interaction']=ci(effect['E']-effect['S'])
    result['headroom_interaction']=ci(effect['H']-effect['E'])
    candidates=['H'+str(p) for p in periods]
    modes=['burst','closed']
    def score(w,c):return series(w,c)[:10].mean()
    fixed=min(candidates,key=lambda c:sum(score(w,c) for w in modes))
    chosen={w:min(candidates,key=lambda c:score(w,c)) for w in modes}
    delta={w:series(w,chosen[w])[10:]-series(w,fixed)[10:] for w in modes}
    rel=ci((delta['burst']+delta['closed'])/2)
    capacity={w:ci(series(w,chosen[w],'rps')[10:]-series(w,fixed,'rps')[10:]) for w in modes}
    eligible=(len(set(chosen.values()))>1 and rel[0]<=.95 and rel[2]<1 and all(v[1]>=.98 for v in capacity.values()) and all(ci(x)[0]<=1.05 for x in delta.values()))
    result['screen']=dict(fixed=fixed,by_mode=chosen,heldout_ratio=rel,by_mode_ratio={w:ci(v) for w,v in delta.items()},rps=capacity,advance=bool(eligible))
    return result

if __name__=='__main__':
    folder=Path(sys.argv[1]);assert folder.name in ('preflight','formal','local','pilot')
    rows=summary(folder)
    with (folder/'summary.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    if folder.name=='formal':
        (folder/'analysis.json').write_text(json.dumps(analyze(rows),indent=2))
    elif folder.name=='pilot':
        assert len(rows)==6 and {(r['work'],r['case']) for r in rows}=={('burst','H5'),('burst','S50'),('burst','E5'),('closed','H50'),('get','H5'),('nginx','H5')}
        (folder/'PASS').write_text('pilot records validated, review before proceeding\n')
    else:
        assert len(rows)==4 and {r['work'] for r in rows}=={'burst','closed','get','nginx'}
        if folder.name=='preflight':
            assert all(r['dispatch']<=40 and r['carry']==0 and not r['late'] for r in rows if r['work']!='closed')
            (folder/'PASS').write_text('unlimited preflight complete\n')
