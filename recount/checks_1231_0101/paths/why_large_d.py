import json,collections as C,random
rng=random.Random(0); avg=lambda x:sum(x)/len(x)
def p(d,n=10000):
    o=abs(avg(d)); return (1+sum(abs(avg([x if rng.random()<.5 else -x for x in d]))>=o-1e-12 for _ in range(n)))/(n+1)
print('swapped loss / own loss, neuron paths, swaps between harmful (M) and harmless (P,A,L); T; paired p that the swapped path is worse or better than the own path')
for b in ('ad','am','pb'):
    for m in ('q4','q9','g4'):
        res=[]
        for Y in 'MPAL':
            try: R=[json.loads(l) for l in open(f'cross_{m}_{b}_{Y}.jsonl')]
            except: continue
            if not R: continue
            L=lambda r,k:r['v'][k][1] if b=='ad' else max(r['v'][k][:2])
            for X in ('PAL' if Y=='M' else 'M'):
                if X+'_N' not in R[0]['v']: continue
                u=C.defaultdict(list)
                for r in R: u[r['unit'] if b=='ad' else r['key']].append(L(r,X+'_N')-L(r,Y+'_N'))
                d=[avg(v) for v in u.values()]; own=avg([L(r,Y+'_N') for r in R]); sw=avg([L(r,X+'_N') for r in R])
                res.append((f'{X}->{Y}',round(sw/own,2),f'{p(d):.4f}'))
        print(b,m,res, '| worse by p<.05:',sum(float(x[2])<.05 and x[1]>1 for x in res),'of',len(res))
