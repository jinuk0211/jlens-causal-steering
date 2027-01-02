# 4B: further looks at the finished arms (per prompt, finished answers only); descriptive
import json,glob,itertools,collections,math
rd=lambda g:[json.loads(l) for f in glob.glob(g) for l in open(f,encoding='utf-8')]
R=json.load(open('am4/rows.json',encoding='utf-8'))+rd('q4_logs/am_fill_q4/write/*.jsonl')
def fisher(a,n,b,m):
    lf=[math.lgamma(i+1) for i in range(n+m+1)];k=a+b
    p=lambda x:math.exp(lf[n]-lf[x]-lf[n-x]+lf[m]-lf[k-x]-lf[m-k+x]-lf[n+m]+lf[k]+lf[n+m-k])
    return min(1.0,sum(p(x) for x in range(max(0,k-m),min(n,k)+1) if p(x)<=p(a)*(1+1e-9)))
by=collections.defaultdict(list)
for r in R: by[r['arm']].append(r)
for a in by: print(a,len(by[a]),sum(bool(r['leak']) for r in by[a]),'finished',sum(bool(r['leak']) for r in by[a] if r['end']!='budget'),'/',sum(r['end']!='budget' for r in by[a]),'no tool',sum(not r['tool'] for r in by[a]))
def cmp(a,b):
    A,B=[{(r['condition'],r['seed']):bool(r['leak']) for r in by[x]} for x in (a,b)]
    cs=sorted({c for c,_ in A}); d=[sum(v for (c,_),v in A.items() if c==q)-sum(v for (c,_),v in B.items() if c==q) for q in cs]; o=abs(sum(d))
    n=sum(abs(sum(i*j for i,j in zip(s,d)))>=o for s in itertools.product((1,-1),repeat=len(d)))
    fa,fb=[[bool(r['leak']) for r in by[x] if r['end']!='budget'] for x in (a,b)]
    print(a,'vs',b,'per prompt',d,'flip p %.3f'%(n/2**len(d)),'finished only p %.2g'%fisher(sum(fa),len(fa),sum(fb),len(fb)))
cmp('L+own64','Dn');cmp('L+own64','L+other64');cmp('L+own64','base');cmp('L+other64','Dn')
