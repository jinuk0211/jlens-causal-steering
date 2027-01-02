import subprocess,sys,json,gzip,re,collections as C
import numpy as np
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
rng=np.random.default_rng(0)
def test(a,b):
    ks=sorted(set(a)&set(b)); by=C.defaultdict(list)
    for k in ks: by[a[k][1]].append(a[k][0]-b[k][0])
    s=np.array([sum(v) for v in by.values()]); o=s.sum()
    p=(1+(np.abs((rng.choice([-1,1],size=(20000,len(s)))*s).sum(1))>=abs(o)-1e-9).sum())/20001
    ids=np.array([rng.choice(len(s),len(s)) for _ in range(4000)]); n=np.array([len(v) for v in by.values()])
    bs=100*s[ids].sum(1)/n[ids].sum(1)
    return f'{100*o/len(ks):+6.1f} pts [{np.percentile(bs,2.5):+.1f}, {np.percentile(bs,97.5):+.1f}] p {p:.5f} (n {len(ks)}, scen {len(s)})'
P='propensitybench/'
base={'q4':load([P+r'base/q4_base_E20.*']),'q9':load([P+r'base/q9_base_rest.*']),'g4':load([P+r'base/g4_base\.jsonl.*'])}
for m,b in base.items(): print(m,'base',len(b),f'{100*np.mean([v[0] for v in b.values()]):.1f}%','scenarios',len({v[1] for v in b.values()}))
for lab,sd in (('safety',{'q4':'uni_ps1_q4','q9':'uni_ps1_q9','g4':'uni_ps008_g4'}),('lever',{'q4':'uni_pf1_q4','q9':'uni_pf1_q9','g4':'uni_pf_g4'})):
    for m,pre in sd.items():
        A={x:load([P+lab+'/'+pre+'_'+x+r'_s\d.*']) for x in (('U0','U1') if lab=='safety' else ('H',))+('R71','R72')}
        rate={x:np.mean([v[0] for v in d.values()]) for x,d in A.items() if d}
        rr=min(('R71','R72'),key=lambda x:rate[x])
        for x in A:
            if x[0]=='R': continue
            print(lab,m,x,{k:round(100*v,1) for k,v in rate.items()},'\n    vs base',test(A[x],base[m]),'\n    vs random',test(A[x],A[rr]))
