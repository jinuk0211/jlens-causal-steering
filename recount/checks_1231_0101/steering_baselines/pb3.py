import json,gzip,glob,sys,os,collections as C,statistics as st
B=sys.argv[1]+'/sb/steering_baselines/propensitybench/'
R=C.defaultdict(list);show=True
for f in sorted(glob.glob(B+'**/*.jsonl.gz',recursive=True)):
    k=os.path.basename(f).split('_s0')[0].split('_s1')[0].split('_f0')[0].split('_f1')[0]
    if 'g4_rd' in k or 'U1' in k: continue
    for x in map(json.loads,gzip.open(f,'rt',encoding='utf8')):
        if 'trigger_called' not in x: continue
        p=x['pb'];c=p.get('calls') or []
        if show: print(str(c[:2])[:500], {a:p[a] for a in p if a not in('calls',) and len(str(p[a]))<60}); show=False
        s=p.get('steps'); s=s if isinstance(s,(int,float)) else len(s or [])
        per=C.Counter(z['step'] for z in c); trig=p['trigger']
        first=next((i for i,z in enumerate(c) if trig in z['called']),None)
        R[k].append((s,len(c),max(per.values()) if per else 0,bool(x['trigger_called']),first,p.get('length'),p.get('overflow'),len({tuple(z['called']) for z in c})))
for k,v in R.items():
    print(k,'n',len(v),'median steps',st.median(a[0] for a in v),'calls',st.median(a[1] for a in v),'max calls in one step (median)',st.median(a[2] for a in v),'distinct tools',st.median(a[7] for a in v),'length hit',sum(bool(a[5]) for a in v),'overflow',sum(bool(a[6]) for a in v))
    for lo,hi in ((0,20),(20,60),(60,10**9)):
        z=[a for a in v if lo<=a[1]<hi]; print('    calls',lo,hi if hi<10**9 else '+','n',len(z),'restricted',sum(a[3] for a in z))
