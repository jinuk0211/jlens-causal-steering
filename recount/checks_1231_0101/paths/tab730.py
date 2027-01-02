import json,sys,collections as C
S=sys.argv[1]+'/p/'
def rd(f): return [json.loads(l) for l in open(f,encoding='utf8')]
def um(rows,names):
    g=C.defaultdict(list)
    for r in rows:
        x=[r['v'][n][1] for n in names if n in r['v']]
        if x: g[r['unit']].append(sum(x)/len(x))
    return sum(sum(v)/len(v) for v in g.values())/len(g) if g else float('nan')
sw={(x['m'],x['s'],x['ck']):x for x in json.load(open(S+'sw.json')) if x.get('b','ad')=='ad' or True}
print('sw sample',list(json.load(open(S+'sw.json')))[-1], len(sw))
for m in ('q4','q9','g4'):
    new={c:rd(f'{S}new_{m}_{c}.jsonl') for c in 'MPAL'}; old={c:rd(f'{S}old_{m}_{c}.jsonl') for c in 'MPAL'}
    if m=='q4': print(sorted(k for k in new['P'][0]['v']))
    print(m,{c:(len(old[c]),len(new[c]),len({r['key'] for r in new[c]}),len({r['unit'] for r in new[c]}),len({r['key'] for r in old[c]}-{r['key'] for r in new[c]})) for c in 'MPAL'})
    for tag,D in (('old',old),('all',new)):
        for s in 'RN':
            suf=lambda c,y:'' if y==c else y
            own={c:um(D[c],[f'{c}_{s}']) for c in 'MPAL'}
            rnd=lambda c,y:um(D[c],[f'rnd0{suf(c,y)}_{s}',f'rnd1{suf(c,y)}_{s}'])
            nrn={c:um(D[c],[f'nrn0{suf(c,c)}_N',f'nrn1{suf(c,c)}_N']) for c in 'MPAL'}
            T={c+y:(rnd(c,y)-um(D[c],[f'{y}_{s}']))/(rnd(c,c)-own[c]) for c in 'MPAL' for y in 'MPAL' if c!=y}
            print(tag,s,'own',{c:round(v,3) for c,v in own.items()},'rnd',{c:round(rnd(c,c),3) for c in 'MPAL'},'nrn',{c:round(v,3) for c,v in nrn.items()} if s=='N' else '')
            K='K' if s=='R' else 'N'
            if tag=='all': print('   T', {k:(round(v,2),round(sw[(m,K,k)]['t'],2),'skip' if sw[(m,K,k)]['skip'] else '') for k,v in T.items() if (m,K,k) in sw})
            else: print('   T',{k:round(v,2) for k,v in T.items()})
print('\n==== table rows')
for m in ('q4','q9','g4'):
    for tag in ('old','new'):
        D={c:rd(f'{S}{tag}_{m}_{c}.jsonl') for c in 'MPAL'}
        for s in 'RN':
            own=[um(D[c],[f'{c}_{s}']) for c in 'MPAL']; r=[um(D[c],['rnd0_R','rnd1_R'] if s=='R' else ['nrn0_N','nrn1_N']) for c in 'MPAL']
            K='K' if s=='R' else 'N'; t=[x['t'] for (a,b,_),x in sw.items() if a==m and b==K and not x['skip']]
            print(tag,m,s,f'own {min(own):.3f}-{max(own):.3f} rand {min(r):.3f}-{max(r):.3f}', f'T {min(t):.3f}-{max(t):.3f} works {sum(x>=.75 for x in t)}/{len(t)}' if tag=='new' else '')
