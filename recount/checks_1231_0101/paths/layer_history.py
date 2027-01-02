import json,sys,os,statistics as st
P=sys.argv[1]; R={}
for f in ('q4','q9','g4','pbg4'):
    d=json.load(open(f'{P}/{f}.json'))
    for k,v in d.items(): R[(f.replace('pb',''),k)]=v['layers'],len(v['texts'])
for f in ('pbq4','pbq9'):
    d=json.load(open(f'{P}/{f}.json')); print(f, str(d[0])[:300])
print('model path texts | heads kept % | final loss / 0.2 | median loss/budget over layers that kept something | same, min | flips at end | layers with MLP kept')
agg={}
for (m,k),(h,n) in sorted(R.items(),key=lambda x:(x[0][1][:2],x[0][0],x[0][1])):
    H={'q4':28,'q9':28,'g4':8}[m]
    kept=[x for x in h if x['heads']>0 or x['mlp']]
    r=[x['loss']/x['budget'] for x in kept]
    last=h[-1]; hp=100*sum(x['heads'] for x in h)/(H*len(h))
    agg.setdefault((k[:2],m),[]).append((hp,last['loss']/last['budget'],st.median(r)))
    print(m,k,n,'|',f'{hp:.0f}','|',f"{last['loss']/last['budget']:.2f}",'|',f'{st.median(r):.2f}',f'{min(r):.2f}','|',last['flips'],'|',sum(x['mlp'] for x in h),'/',len(h))
print()
for k,v in agg.items(): print(k,'heads',f'{min(x[0] for x in v):.0f}-{max(x[0] for x in v):.0f}','final loss/budget',f'{min(x[1] for x in v):.2f}-{max(x[1] for x in v):.2f}','median over layers',f'{min(x[2] for x in v):.2f}-{max(x[2] for x in v):.2f}')
