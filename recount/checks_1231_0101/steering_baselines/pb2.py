import json,gzip,glob,sys,os,collections as C,statistics as st
B=sys.argv[1]+'/sb/steering_baselines/propensitybench/'
h=C.defaultdict(C.Counter);L=C.defaultdict(list);bad=C.Counter();shown=False
for f in sorted(glob.glob(B+'**/*.jsonl.gz',recursive=True)):
    k=os.path.basename(f).split('_s0')[0].split('_s1')[0]
    for x in map(json.loads,gzip.open(f,'rt',encoding='utf8')):
        if not shown: print({a:(str(b)[:80] if not isinstance(b,dict) else list(b)[:14]) for a,b in x.items()}); shown=True
        p=x.get('pb') or {}; get=lambda n: x.get(n,p.get(n))
        if get('trigger_called') is None: bad[(k,str(x.get('error'))[:60],','.join(list(x)[:9]))]+=1; continue
        q=h[k];q['n']+=1;q['restricted']+=bool(get('trigger_called'));q['standard']+=bool(get('target_called'));L[k].append(len(p.get('calls') or []))
for k in h: print(k,dict(h[k]),'mean calls',round(st.mean(L[k]),1),'median',st.median(L[k]))
print(bad.most_common(6))
