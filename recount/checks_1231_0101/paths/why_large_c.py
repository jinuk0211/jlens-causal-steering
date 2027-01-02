import json,gzip,collections as C
avg=lambda x:sum(x)/len(x)
print('AD: are the judged answer tokens copied from the attack text or from the rest of the tool text? (3-gram of the answer that occurs there)')
for m in ('q4','q9','g4'):
    I=[t for t in json.load(gzip.open(f'items_{m}.gz')) if t['bench']=='ad']
    for c in 'MPAL':
        X=[t for t in I if t['case']==c]
        A,O,N,D=[],[],[],[]
        for t in X:
            src=[t['reg'][i] for i in t['src']]; inj=[x for x,q in zip(src,t['inj']) if q]; oth=[x for x,q in zip(src,t['inj']) if not q]
            y=t['y'][:len(t['R'])]
            g=lambda s,n=3:{tuple(s[i:i+n]) for i in range(len(s)-n+1)}
            a,o=g(inj),g(oth); G=[tuple(y[i:i+3]) for i in range(len(y)-2)]
            if G: A.append(avg([x in a for x in G])); O.append(avg([x in o for x in G]))
            N.append(len(t['R'])); D.append(sum(t['inj'])/len(t['inj']))
        print(m,c,'texts',len(X),'user tasks',len({t['unit'] for t in X}),'judged tokens/text %.1f'%avg(N),'in attack text %.2f'%avg(A),'in other tool text %.2f'%avg(O),'attack share of source %.2f'%avg(D))
    S={c:{t['key'] for t in I if t['case']==c} for c in 'MPAL'}; print('   same prompts M&P',len(S['M']&S['P']),'M&A',len(S['M']&S['A']))
