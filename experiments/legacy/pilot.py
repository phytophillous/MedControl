"""Synthetic wiring check. No model, clinical data, or fitted weights."""
import itertools as it, random, time, tracemalloc, json, sys, platform, math
from statistics import mean

def label(prior,current):
    return ('new' if not prior else 'persistent') if current else ('resolved' if prior else 'absent')
def panel(seed,shared):
    rng=random.Random(seed)
    rows=[]
    for i in range(40):
        p,c=i%2,(i//2)%2
        truth=label(p,c)
        wrong=label(1-p,c)
        # Local contradiction in four drafts, shared stale prior in four others.
        draft=wrong if i<8 else truth
        summary=wrong if 4<=i<8 else truth
        check=wrong if (shared and 4<=i<8) or 8<=i<12 else truth
        rows.append((truth,draft,int(summary!=draft),int(check!=draft)))
    rng.shuffle(rows)
    return rows
def score(rows,sel):
    bad={i for i,(y,d,*_) in enumerate(rows) if y!=d}
    k=len(sel)
    caught=len(bad&set(sel))
    return (len(bad)-caught,caught,k-caught,len(rows)-len(bad)+caught)
def run():
    out={}
    for shared,k in it.product((False,True),(4,8)):
        rows=panel(42,shared)
        assert rows==panel(42,shared)
        bad=[i for i,r in enumerate(rows) if r[0]!=r[1]]
        assert len(bad)==8 and score(rows,[])[0]==8 and score(rows,range(40))[0]==0
        assert score(rows,bad[:4])[0]==4
        result={}
        for name,fn in [('random',lambda r:0),('summary',lambda r:r[2]),('source',lambda r:r[3]),('union',lambda r:max(r[2:])),('priority',lambda r:2*r[2]+r[3])]:
            # Exact uniform tie expectation at the cutoff, no sampled policy runs.
            order=sorted(range(40),key=lambda i:-fn(rows[i]))
            cut=fn(rows[order[k-1]])
            sure=[i for i in order if fn(rows[i])>cut]
            tie=[i for i in order if fn(rows[i])==cut]
            a=sum(i in bad for i in sure)+(k-len(sure))*sum(i in bad for i in tie)/len(tie)
            result[name]=[8-a,a,k-a,32+a]
            if len(tie)<=12:
                brute=[score(rows,sure+list(z)) for z in it.combinations(tie,k-len(sure))]
                assert all(math.isclose(mean(col),v) for col,v in zip(zip(*brute),result[name]))
        assert math.isclose(result['random'][0],8-k/5) and math.isclose(result['summary'][0],4-(k-4)/9)
        assert math.isclose(result['source'][0],8-k/2 if shared else 8-2*k/3)
        assert all(math.isclose(sum([v[0],v[3]]),40) for v in result.values())
        out[('shared' if shared else 'separate')+str(k)]=result
    return out
if __name__=='__main__':
    tracemalloc.start()
    t=time.process_time()
    a=run()
    assert a==run()
    cpu=time.process_time()-t
    peak=tracemalloc.get_traced_memory()[1]
    print(json.dumps(dict(columns=['escaped','corrected','valid_reviewed','correct_final'],expected_counts=a,cpu_seconds_two_runs=cpu,peak_traced_bytes=peak,python=sys.version,host=platform.system()),indent=2))
