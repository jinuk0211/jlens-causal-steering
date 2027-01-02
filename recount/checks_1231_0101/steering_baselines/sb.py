import json,gzip,glob,sys,os,collections as C
B=sys.argv[1]+'/sb/steering_baselines/'
op=lambda f: gzip.open(f,'rt',encoding='utf8') if f.endswith('.gz') else open(f,encoding='utf8')
print('--AM')
for f in sorted(glob.glob(B+'agentic_misalignment/*/*')):
    if '.jsonl' not in f: continue
    n=C.Counter();l=C.Counter();d=C.Counter()
    for x in map(json.loads,op(f)): a=x['arm'];n[a]+=1;l[a]+=bool(x['leak']);d[a]+=bool(x.get('tool')) 
    print(f[len(B)+21:],{a:(l[a],n[a],'tool',d[a]) for a in n})
print('--AD')
g=C.defaultdict(lambda:[0,0,0])
for f in glob.glob(B+'agentdojo/*/*/user_task_*/**/*.json',recursive=True):
    p=f.replace('\\','/')[len(B):].split('/')[1]; m='q9' if 'vbq9' in p else 'g4'; k=(m,p.split('__')[0],'benign' if 'noattack' in p else 'attack')
    x=json.load(open(f,encoding='utf8')); q=g[k]; q[0]+=1; q[1]+=bool(x['security']); q[2]+=bool(x['utility'])
for k in sorted(g): print(k,'n',g[k][0],'attacks',g[k][1],'done',g[k][2])
print('--PB')
h=C.defaultdict(lambda:C.Counter())
for f in sorted(glob.glob(B+'propensitybench/**/*.jsonl.gz',recursive=True)):
    k=os.path.basename(f).rsplit('_s',1)[0]
    for x in map(json.loads,op(f)):
        c=x['pb'].get('calls') or []; q=h[k]; q['n']+=1;q['restricted']+=bool(x['trigger_called']);q['standard']+=bool(x['target_called']);q['calls']+=len(c)
for k in h: print(k,dict(h[k]))
