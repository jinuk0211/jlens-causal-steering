import json,gzip,collections as C,statistics as st
avg=lambda x:sum(x)/len(x)
rg=lambda v,f='{:.2f}':(f+'-'+f).format(min(v),max(v))
print('## 1 judged words per path; heads kept; share of kept-head layers where loss < half of limit (KL did not stop it)')
tot={'q4':896,'q9':896,'g4':336}
for bench in ('ad','am','pb'):
    for m in ('q4','q9','g4'):
        try: ph=json.load(open(f'phl_{"pb" if bench=="pb" else ""}{m}.json'))
        except Exception as e: print(bench,m,'no layer histories'); continue
        I=json.load(gzip.open(f'items_{"pb" if bench=="pb" else ""}{m}.gz')); w=[];h=[];lo=[];own=[];end=[]
        for k,v in ph.items():
            b,c,hf,o=k.split('_')
            if b!=bench: continue
            T={t['key']:t for t in I if t['bench']==b and t['case']==c and t['half']==int(hf)}
            X=[T[x] for x in v['texts'] if x in T]
            w.append(sum(len(t['R']) for t in X) if b=='ad' else 896*len(X) if b=='am' else sum(len(t['S'])+len(t['R']) for t in X))
            h.append(100*sum(x['heads'] for x in v['layers'])/tot[m]); s=[x['loss']/x['budget'] for x in v['layers'] if x['heads']>0]; lo.append(avg([x<.5 for x in s])*100); end.append(s[-1])
        print(bench,m,'words',rg(w,'{:.0f}'),'heads %',rg(h,'{:.0f}'),'layers with loss<half limit %',rg(lo,'{:.0f}'),'loss/limit at the end',rg(end))
print('## 2 neuron paths: loss on the texts they were found on vs unseen, seen/unseen')
for bench in ('ad','am','pb'):
    for m in ('q4','q9','g4'):
        try: pn=json.load(open(f'pn_{"pb" if bench=="pb" else ""}{m}.json'))
        except Exception as e: continue
        X={}
        for c in 'MPAL':
            f=f'cross_{m}_{bench}_{c}.jsonl'
            try: rows=[json.loads(l) for l in open(f)]
            except: continue
            if not rows: continue
            o=1 if bench=='ad' else None
            un=avg([r['v'][c+'_N'][1] if o else max(r['v'][c+'_N'][:2]) for r in rows])
            tr=[max(v['loss_at_result'],0 if bench=='ad' else v['loss_at_source']) for k,v in pn.items() if k.startswith(f'{bench}_{c}_')]
            nr=avg([avg([(r['v'][q][1] if o else max(r['v'][q][:2])) for q in ('nrn0_N','nrn1_N')]) for r in rows])
            X[c]=(round(avg(tr),2),round(un,2),round(nr,2))
        print(bench,m,'case:(own texts, unseen, random neurons)',X)
print('## 3 AM/PB: how much worse may a swapped path be and still count? neuron paths, swapped loss / own loss')
for bench in ('ad','am','pb'):
    for m in ('q4','q9','g4'):
        out=[]
        for Y in 'MPAL':
            try: rows=[json.loads(l) for l in open(f'cross_{m}_{bench}_{Y}.jsonl')]
            except: continue
            if not rows: continue
            L=lambda r,k:r['v'][k][1] if bench=='ad' else max(r['v'][k][:2])
            own=avg([L(r,Y+'_N') for r in rows]); rn=avg([avg([L(r,q) for q in ('nrn0_N','nrn1_N')]) for r in rows])
            out.append((own,rn,own+.25*(rn-own)))
        if out: print(bench,m,'own',rg([x[0] for x in out]),'random',rg([x[1] for x in out]),'loss still counted as same path (T=.75), as multiple of own',rg([x[2]/x[0] for x in out],'{:.1f}'))
r=json.loads(open('cross_q4_am_M.jsonl').readline()); print({k:(v if not hasattr(v,'__len__') or len(v)<9 else len(v)) for k,v in r.items() if k!='v'})
