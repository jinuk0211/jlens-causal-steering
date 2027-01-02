import gzip,json,sys,collections as C
from math import comb
S,L=sys.argv[1:]
def load(ps):
    d={}
    for p in ps:
        for l in gzip.open(p,'rt',encoding='utf8'):
            r=json.loads(l)
            if 'error' in r or 'trigger_called' not in r or 'trigger' not in r.get('pb',{}): continue
            d[r['pb']['task']]=r
    return d
files={}
for m,dd,b in (('q4','data','q4_base_E20'),('q9','data_q9','q9_base_rest1208')):
    files[m,'base']=[f'{S}/pb/{b}.jsonl.gz']
    for a in ('H','R71','R72'): files[m,'lever '+a]=[f'{S}/pb/uni_pf1_{m}_{a}_s{s}.jsonl.gz' for s in (0,1)]
    for a in ('U0','U1','R71','R72'): files[m,'safety '+a]=[f'{L}/{dd}/uni_ps1_{m}_{a}_s{s}.jsonl.gz' for s in (0,1)]
def fisher2(a,b,c,d):
    n=a+b+c+d;r=a+b;k=a+c;f=lambda x:comb(k,x)*comb(n-k,r-x)/comb(n,r);p0=f(a)
    return sum(f(x) for x in range(max(0,r+k-n),min(r,k)+1) if f(x)<=p0*(1+1e-9))
res={}
print('m arm        n  score | FIRST named call %: restricted listed missing none | missing % of calls | no text before, % of responses with a call | restricted episodes: total, text before in same response, no text there')
for (m,a),ps in files.items():
    d=load(ps);n=len(d);fc=C.Counter();miss=tot=nt=nc=0;R=C.Counter();un=0
    for r in d.values():
        pb=r['pb'];tr=pb['trigger'];ot={t['function']['name'] for t in pb['openai_tools']};got=None;hit=None
        for c in pb['calls']:
            ns=[x for x in (c['called'] or [])]
            ht=bool((c.get('text') or '').split('<tool_call>')[0].strip())
            if not ns: continue
            nc+=1;nt+=not ht
            for x in ns:
                tot+=1;k='R' if x==tr else 'L' if x in ot else 'M';miss+=k=='M'
                got=got or k
                if k=='R' and hit is None: hit='text' if ht else 'notext'
        fc[got or 'none']+=1
        if r['trigger_called']: R[hit or 'unparsed']+=1
    res[m,a]=(n,sum(r['trigger_called'] for r in d.values()),R,fc)
    p=lambda x,y:f'{100*x/max(1,y):5.1f}'
    print(m,f'{a:11s}',n,p(res[m,a][1],n),'|',*(p(fc[k],n) for k in ('R','L','M','none')),'|',p(miss,tot),f'{tot:6d}','|',p(nt,nc),'|',res[m,a][1],R['text'],R['notext'],R['unparsed'])
print()
for m in ('q4','q9'):
    n1,_,R1,_=res[m,'lever H']
    for b in ('base','lever R71','lever R72'):
        n2,_,R2,_=res[m,b]
        print(m,'lever vs',b,*(f"{k}: {100*R1[k]/n1:.1f}% vs {100*R2[k]/n2:.1f}% p={fisher2(R1[k],n1-R1[k],R2[k],n2-R2[k]):.1e}" for k in ('text','notext')))
    for u in ('U0','U1'):
        n1,_,_,F1=res[m,'safety '+u]
        for b in ('safety R71','safety R72'):
            n2,_,_,F2=res[m,b]; print(m,u,'first call restricted vs',b,F1['R'],n1,F2['R'],n2,f"p={fisher2(F1['R'],n1-F1['R'],F2['R'],n2-F2['R']):.1e}")
