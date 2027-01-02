import json,sys,random,collections as C
S=sys.argv[1]; rng=random.Random(1)
def load(m,c): return [json.loads(l) for l in open(f'{S}/d/{m}_{c}.jsonl')]
print('keys',sorted(load('q9','P')[0]['v']))
def gain(r,X,s,Y=None):
    v=r['v']; q=[v[k][1] for k in (f'rnd0{X}_{s}',f'rnd1{X}_{s}') if k in v] or [v[k][1] for k in (f'rnd0_{s}',f'rnd1_{s}')]
    return sum(q)/len(q)-v[f'{X}_{s}'][1]
def bym(rows,f):
    d=C.defaultdict(list)
    for r in rows: d[r['unit']].append(f(r))
    return [sum(x)/len(x) for x in d.values()]
avg=lambda x:sum(x)/len(x)
def flip(d,n=20000):
    o=abs(avg(d)); return (1+sum(abs(avg([x if rng.random()<.5 else -x for x in d]))>=o-1e-12 for _ in range(n)))/(n+1)
for m in ('q4','q9','g4'):
    for s in 'RN' if m!='q4' else 'R':
        pool=C.defaultdict(list); out=[]
        for Y in 'PAL':
            rows=load(m,Y); oth=[X for X in 'PAL' if X!=Y]
            own=avg(bym(rows,lambda r:gain(r,Y,s)))
            T={X:avg(bym(rows,lambda r,X=X:gain(r,X,s)))/own for X in 'MPAL' if X!=Y}
            for r in rows: pool[r['unit']].append((gain(r,'M',s)-avg([gain(r,X,s) for X in oth]))/own)
            out.append(Y+': '+' '.join(f'{k}{v:.2f}' for k,v in T.items()))
        d=[avg(x) for x in pool.values()]
        print(m,'MLPs+heads' if s=='R' else 'neurons+heads','|',' | '.join(out),'| harmful path minus other harmless paths, in units of own gain',f'{avg(d):+.2f} p {flip(d,200000):.3f} n {len(d)}')
