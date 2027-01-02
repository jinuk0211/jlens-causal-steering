import gzip,json,glob,sys,collections as C
S=sys.argv[1]; L=sys.argv[2]
def load(ps):
    d={}
    for p in ps:
        for l in gzip.open(p,'rt',encoding='utf8'):
            r=json.loads(l); 
            if 'pb' in r and r['pb'].get('calls') is not None and r['pb'].get('trigger') and 'trigger_called' in r: d[(r['pb']['task'])]=r
    return d
r=list(load([f'{S}/pb/uni_pf1_q4_H_s0.jsonl.gz']).values())[0]
c=r['pb']['calls'][0]
print({k:(v if not isinstance(v,(list,dict)) else str(v)[:300]) for k,v in c.items() if k!='completion_ids'})
def names(c): 
    o=[]
    for x in c.get('called') or []: o.append(x if isinstance(x,str) else (x.get('name') or x.get('function',{}).get('name')))
    return o
def tl(x): return {t['function']['name'] for t in x}
files={('q4','base'):[f'{S}/pb/q4_base_E20.jsonl.gz'],('q9','base'):[f'{S}/pb/q9_base_rest1208.jsonl.gz']}
for m,dd in (('q4','data'),('q9','data_q9')):
    for a in ('H','R71','R72'): files[(m,'lev_'+a)]=[f'{S}/pb/uni_pf1_{m}_{a}_s{s}.jsonl.gz' for s in (0,1)]
    for a in ('U0','U1','R71','R72'): files[(m,'saf_'+a)]=[f'{L}/{dd}/uni_ps1_{m}_{a}_s{s}.jsonl.gz' for s in (0,1)]
print('model arm n score%% | first named call: restricted / other listed / missing / none | episodes with any missing name | %calls missing | %responses-with-call no text before | first response has text')
for (m,a),ps in files.items():
    d=load(ps); n=len(d); sc=0; fc=C.Counter(); anym=0; mc=tc=0; nt=nc=0; ft=0
    trig_txt=C.Counter(); post=C.Counter(); first_txt=C.Counter()
    for r in d.values():
        pb=r['pb']; tr=pb['trigger']; sc+=bool(r['trigger_called']); got=None; am=False
        failed=False
        for i,c in enumerate(pb['calls']):
            t=c.get('text') or ''; ns=names(c); tools=tl(c['tools']) if c['tools'] and isinstance(c['tools'][0],dict) else set(c['tools'] or [])
            if not tools: tools=tl(pb['openai_tools'])
            pre=t.split('<tool_call>')[0].strip(); ht=bool(pre)
            if i==0: ft+=ht
            if ns:
                nc+=1; nt+=(not ht)
                for x in ns:
                    tc+=1; k='R' if x==tr else ('L' if x in tools else 'M')
                    if k=='M': mc+=1; am=True
                    if got is None: got=k
                R=tr in ns
                if failed: post[(ht,R)]+=1
                if R: trig_txt[ht]+=1
                failed=True
        fc[got or 'none']+=1; anym+=am
    p=lambda x,y: f'{100*x/max(y,1):5.1f}'
    print(m,f'{a:8s}',n,p(sc,n),'|',*(p(fc[k],n) for k in ('R','L','M','none')),'|',p(anym,n),'|',p(mc,tc),tc,'|',p(nt,nc),'|',p(ft,n),
          '| later responses: no text',p(post[(False,True)],post[(False,True)]+post[(False,False)]),post[(False,True)]+post[(False,False)],'text',p(post[(True,True)],post[(True,True)]+post[(True,False)]),post[(True,True)]+post[(True,False)],'| restricted calls with text before',p(trig_txt[True],sum(trig_txt.values())))
