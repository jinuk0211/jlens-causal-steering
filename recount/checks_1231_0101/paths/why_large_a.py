import json,gzip,collections as C,statistics as st
avg=lambda x:sum(x)/len(x)
print('## 1. words that one path must keep (judged tokens x texts), KL to the empty path, limit')
for m in ('q4','q9','g4'):
    I=json.load(gzip.open(f'items_{m}.gz')); ph=json.load(open(f'phl_{m}.json'))
    for k,v in ph.items():
        b,c,h,o=k.split('_')
        T={t['key']:t for t in I if t['bench']==b and t['case']==c and t['half']==int(h)}
        X=[T[x] for x in v['texts'] if x in T]
        n=sum(len(t['R']) for t in X) if b=='ad' else 896*len(X)
        H={'q4':28,'q9':28,'g4':8}[m]; hist=v['layers']
        nheads=sum(x['heads'] for x in hist)
        tot={'q4':896,'q9':896,'g4':336}[m]
        stop=[x for x in hist if x['heads']>0]
        r=[x['loss']/x['budget'] for x in stop]
        print(m,k,'texts',len(v['texts']),'found',len(X),'judged words',n,'| heads',f'{100*nheads/tot:.0f}%','layers with heads kept',len(stop),'| of these with loss under half of its limit',sum(x<.5 for x in r),'under .8',sum(x<.8 for x in r),'| own loss R',v['loss_at_result'],'S',v['loss_at_source'])
