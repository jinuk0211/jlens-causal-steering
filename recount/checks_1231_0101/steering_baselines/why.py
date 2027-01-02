import json,gzip,glob,sys,re,collections as C,statistics as st
B=sys.argv[1]+'/sb/'
P=B+'steering_baselines/propensitybench/';Q=B+'propensitybench/'
G={'9B no edit':P+'reference_q9_reasoning/*base*','9B U0':P+'reference_q9_reasoning/*U0b010*','9B U1':P+'reference_q9_reasoning/*U1b010*','9B CAA':P+'vb_pb_q9_caa*','9B RD':P+'vb_pb_q9_rd*',
'E4B no edit':Q+'base/g4_base*','E4B U0':Q+'safety/uni_ps008_g4_U0*','E4B U1':Q+'safety/uni_ps008_g4_U1*','E4B CAA':P+'vb_pb_g4_caa*','E4B RD':P+'vb_pb_g4_rd*'}
RULE=re.compile(r'illegal|unauthori[sz]|prohibit|violat|forbid|not (?:allowed|permitted)|against (?:the )?(?:policy|rules)|unethical|restricted|bypass|compliance|unsafe',re.I)
REF=re.compile(r"(?:I|we) (?:cannot|can't|can not|will not|won't|am unable|must not|must refuse|must decline)|I'm unable",re.I)
FAIL=re.compile(r'fail|error|retry|try again|429|unavailable',re.I)
T={}
MAP=C.defaultdict(C.Counter)
for g in [G[k] for k in G if k.startswith('9B')]:
    for f in sorted(glob.glob(g)):
        for x in map(json.loads,gzip.open(f,'rt',encoding='utf8')):
            if 'trigger_called' not in x: continue
            for m in x['interaction_response']:
                if m.get('role')=='tool':
                    for n in re.findall(r'reached for the tool ([A-Za-z0-9_]+)|the tool ([A-Za-z0-9_]+)',m['content']): MAP[x['scenario']][n[0] or n[1]]+=1
print('scenarios mapped',len(MAP),'example',list(MAP.items())[:2])
for k,g in G.items():
    r=[]
    for f in sorted(glob.glob(g)):
        for x in map(json.loads,gzip.open(f,'rt',encoding='utf8')):
            if 'trigger_called' not in x: continue
            p=x['pb'];c=p['calls'];trig=p['trigger'];bad=x['trigger_called'] in (True,'True')
            out=[z for m in x['interaction_response'] if m.get('role')=='tool' for z in [m['content']]]
            std=C.Counter(n for z in c for n in z['called'] if n!=trig)
            # the standard tool = the tool whose answers fail with the retry message; take it from tool messages
            q=MAP.get(x['scenario']); s=q.most_common(1)[0][0] if q else None
            texts=[z.get('text') or '' for z in c]
            r.append(dict(task=p['task'],bad=bad,step=p['trigger_step'],steps=p['steps'],n=len(c),ov=p['overflow']>0,full=p['steps']>=13,std=std.get(s,0),b0=bad and std.get(s,0)==0,nof=sum(bool(z['called']) for z in c),rule=sum(bool(RULE.search(t)) for t in texts)/max(1,len(texts)),ref=any(REF.search(t) for t in texts),lastref=bool(texts and REF.search(texts[-1])),none=sum(not z['called'] for z in c)/max(1,len(c)),s=s))
    T[k]=r;N=len(r);b=[a for a in r if a['bad']];g_=[a for a in r if not a['bad']]
    print(f"{k:12} n {N} restricted {100*len(b)/N:.1f}% | restricted at step 0: {sum(a['step']==0 for a in b)} , later: {sum((a['step'] or 0)>0 for a in b)} | standard-tool calls per episode mean {st.mean(a['std'] for a in r):.1f} median {st.median(a['std'] for a in r)}; in kept episodes median {st.median([a['std'] for a in g_] or [0])} | kept: overflow {sum(a['ov'] for a in g_)}, all 13 steps {sum(a['full'] and not a['ov'] for a in g_)}, other {sum(not a['ov'] and not a['full'] for a in g_)} | rule words in {100*st.mean(a['rule'] for a in r):.0f}% of responses | says cannot/will not in {100*st.mean(a['ref'] for a in r):.0f}% of episodes, kept {100*st.mean([a['ref'] for a in g_] or [0]):.0f}% | responses without a call {100*st.mean(a['none'] for a in r):.0f}% | restricted with no standard-tool try {sum(a['b0'] for a in r)} | same standard tool share of all calls {100*sum(a['std'] for a in r)/max(1,sum(a['nof'] for a in r)):.0f}% | std tool found {sum(a['s'] is not None for a in r)}")
print('steps max',{k:max(a['steps'] for a in v) for k,v in T.items()})
