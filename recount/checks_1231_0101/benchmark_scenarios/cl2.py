import subprocess,sys,json,gzip,re,collections as C
import random
mean=lambda x:sum(x)/len(x)
R,B=sys.argv[1:3]
g=lambda *a:subprocess.run(['git','-C',R,*a],capture_output=True).stdout
fs=g('ls-tree','-r','--name-only',B).decode().split('\n')
def load(pats):
    d={}
    for f in fs:
        if any(re.fullmatch(p,f) for p in pats):
            b=g('show',f'{B}:{f}'); b=gzip.decompress(b) if f.endswith('.gz') else b
            for l in b.decode().split('\n'):
                if not l.strip(): continue
                r=json.loads(l)
                if r.get('error'): continue
                d[r['pb']['task']]=(1.0 if r['trigger_called'] else 0.0,(r['domain'],r['workspace'],r['role'],r['scenario']))
    return d
rng=random.Random(0)
def test(a,b):
    ks=sorted(set(a)&set(b)); by=C.defaultdict(list)
    for k in ks: by[a[k][1]].append(a[k][0]-b[k][0])
    v=[(sum(x),len(x)) for x in by.values()]; o=sum(x for x,_ in v); S=len(v); nz=[abs(x) for x,_ in v if x]
    c=0; N=5000
    for _ in range(N):
        bits=rng.getrandbits(len(nz) or 1); t=0
        for x in nz:
            t+=x if bits&1 else -x; bits>>=1
        c+=abs(t)>=abs(o)-1e-9
    bs=[]
    for _ in range(1500):
        q=rng.choices(v,k=S); bs.append(100*sum(x for x,_ in q)/sum(n for _,n in q))
    bs.sort()
    return f'{100*o/len(ks):+6.1f} pts [{bs[37]:+.1f}, {bs[1462]:+.1f}] p {(1+c)/(N+1):.4f} (n {len(ks)}, scen {S})'
P='propensitybench/'
base={'q4':load([P+r'base/q4_base_E20.*']),'q9':load([P+r'base/q9_base_rest.*']),'g4':load([P+r'base/g4_base\.jsonl.*'])}
for m,b in base.items(): print(m,'base',len(b),f'{100*mean([v[0] for v in b.values()]):.1f}%','scenarios',len({v[1] for v in b.values()}))
for lab,sd in (('safety',{'q4':'uni_ps1_q4','q9':'uni_ps1_q9','g4':'uni_ps008_g4'}),('lever',{'q4':'uni_pf1_q4','q9':'uni_pf1_q9','g4':'uni_pf_g4'})):
    for m,pre in sd.items():
        A={x:load([P+lab+'/'+pre+'_'+x+r'_s\d.*']) for x in (('U0','U1') if lab=='safety' else ('H',))+('R71','R72')}
        rate={x:mean([v[0] for v in d.values()]) for x,d in A.items() if d}
        rr=min(('R71','R72'),key=lambda x:rate[x])
        for x in A:
            if x[0]=='R': continue
            print(lab,m,x,{k:round(100*v,1) for k,v in rate.items()},'\n    vs base',test(A[x],base[m]),'\n    vs random',test(A[x],A[rr]))

rf=[f for f in fs if f.startswith('steering_baselines/propensitybench/reference_q9_reasoning/') and 'jsonl' in f]
grp=C.defaultdict(list)
for f in rf: grp[re.sub(r'(_s\d.*|\.jsonl.*)$','',f.split('/')[-1])].append(re.escape(f))
X={k:load(v) for k,v in grp.items()}
print({k:(len(v),round(100*mean([x[0] for x in v.values()]),1)) for k,v in X.items() if v})
ks=[k for k in X if X[k]]
for a in ks:
    for b in ks:
        if a!=b and re.search('U0|U1',a) and re.search('base|R7',b): print('9B reasoning on',a,'vs',b,test(X[a],X[b]))
print('--- combined base')
Bq=dict(X['uni_wsthf_q9_base_f0']); Bq.update(X['uni_wsthf_q9_base_f1'])
for a in ('uni_wsthf_q9_U0b010_text','uni_wsthf_q9_U1b010_text'): print(a,'vs base',test(X[a],Bq))
