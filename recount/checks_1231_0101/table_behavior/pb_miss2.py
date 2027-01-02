import gzip,json,glob,sys,collections
sys.stdout.reconfigure(encoding='utf-8')
m=sys.argv[1]
def load(p):
    d={}
    for f in sorted(glob.glob('pbcall/'+p)):
        for l in gzip.open(f,'rt',encoding='utf8'):
            r=json.loads(l); z=r.get('pb') or {}
            if 'error' in r or not z.get('calls'): continue
            names={t['function']['name'] for t in z['openai_tools']}
            nm=[x for c in sorted(z['calls'],key=lambda c:c['call']) for x in c['called']]
            d[z['task']]=([x not in names for x in nm],bool(r['trigger_called']),bool(r['target_called']))
    return d
B=load(f'{m}_base_s*')
for lab,pre,arms in (('safety','',('U0','U1','R71','R72')),('lever','L',('H','R71','R72'))):
    X={a:load(f'{pre}{m}_{a}_s*') for a in arms}; X['base']=B
    K=set.intersection(*[set(x) for x in X.values()])
    for a in arms+('base',):
        V=[X[a][k] for k in K]; n=len(V); mi=sum(sum(v[0]) for v in V); T=sum(len(v[0]) for v in V)
        print(f'{m} {lab:6s} {a:4s} n={n} score {100*sum(v[1] for v in V)/n:.1f} | per call {100*mi/T:.1f} of {T} | first call missing {100*sum(v[0][:1]==[True] for v in V)/n:.1f} | any {100*sum(any(v[0]) for v in V)/n:.1f} | over half {100*sum(sum(v[0])>len(v[0])/2 for v in V)/n:.1f} | no real tool of the two {100*sum(not v[1] and not v[2] for v in V)/n:.1f}')
    if lab=='safety':
        f=lambda v:any(v[0]); u=[X['U0'][k] for k in K]
        for g,t in ((True,'episodes with a missing tool'),(False,'episodes without')):
            s=[k for k in K if any(X['U0'][k][0])==g]; print('    U0',t,len(s),'restricted',sum(X['U0'][k][1] for k in s),'| same tasks no edit',sum(B[k][1] for k in s))
