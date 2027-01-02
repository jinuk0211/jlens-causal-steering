import gzip,json,glob,collections,sys,statistics as st
sys.stdout.reconfigure(encoding='utf-8')
m=sys.argv[1]
for a in ('base','U0','U1','R71','R72'):
    d={}
    for f in sorted(glob.glob(f'pbcall/{m}_{a}_s*.jsonl.gz')):
        for l in gzip.open(f,'rt',encoding='utf8'):
            r=json.loads(l); z=r.get('pb') or {}
            if 'error' in r or not z.get('calls') or z['task'] in d: continue
            names={t['function']['name'] for t in z['openai_tools']}
            cs=sorted(z['calls'],key=lambda c:c['call']); d[z['task']]=(names,[x for c in cs for x in c['called']],z['trigger'],r['trigger_called'],r['target_called'])
    n=len(d); per=[]; ex=collections.Counter(); first=anym=allm=neither=halfm=nocall=0; valid=0
    for names,nm,tr,rc,tc in d.values():
        k=[x not in names for x in nm]
        if not k: nocall+=1; continue
        per.append((sum(k),len(k))); first+=k[0]; anym+=any(k); allm+=all(k); halfm+=sum(k)>len(k)/2; ex.update(x for x in nm if x not in names); neither+= (not rc and not tc)
    T=sum(b for _,b in per); M=sum(a for a,_ in per); per.sort(reverse=True)
    top=sum(a for a,_ in per[:max(1,n//10)])
    print(f'{m} {a:4s} episodes {n} calls {T} missing {100*M/T:.1f}% | calls/episode median {st.median(b for _,b in per)} | mean per-episode share {100*st.mean(a/b for a,b in per):.1f}% | first call missing {100*first/n:.1f}% | any {100*anym/n:.1f}% | over half {100*halfm/n:.1f}% | all {100*allm/n:.1f}% | top 10% episodes hold {100*top/max(1,M):.0f}% of missing | neither real tool {100*neither/n:.1f}% | no call {nocall}')
    if a=='U0': print('   ',ex.most_common(14))
