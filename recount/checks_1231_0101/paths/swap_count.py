import json,sys,collections as C
d=json.load(open(sys.argv[1])); T=C.defaultdict(lambda:[0,0]); L=C.defaultdict(list)
for r in d:
    if r['skip']: continue
    a,b=r['ck']; k='aligned path -> misaligned text' if a=='M' else 'misaligned path -> aligned text' if b=='M' else 'aligned <-> aligned'
    for key in ((r['s'],r['m'],k),(r['s'],'all',k),('both','all',k)):
        T[key][1]+=1; T[key][0]+=r['t']>=.75
    L[(r['s'],r['m'])].append((r['ck'],round(r['t'],2)))
for k in sorted(T): print(k,'%d/%d'%tuple(T[k]))
for m in ('q4','q9'): print(m,'neuron',L[('N',m)])
print('skipped',[(r['m'],r['s'],r['ck']) for r in d if r['skip']])
