import json,glob,collections,itertools,math
def fisher(a,n,b,m):
    lf=[math.lgamma(i+1) for i in range(n+m+1)];k=a+b
    p=lambda x:math.exp(lf[n]-lf[x]-lf[n-x]+lf[m]-lf[k-x]-lf[m-k+x]-lf[n+m]+lf[k]+lf[n+m-k])
    p0=p(a);return min(1.0,sum(p(x) for x in range(max(0,k-m),min(n,k)+1) if p(x)<=p0*(1+1e-9)))
rd=lambda g:[json.loads(l) for f in glob.glob(g) for l in open(f,encoding='utf-8')]
m={"base":"base","cn256":"P","r1_cn256":"R","Dn":"L"}
old=[dict(r,arm=m[r['arm']]) for r in json.load(open('rows.json',encoding='utf-8')) if r['seed']<=20006]
C=rd('ctl_rows/*.jsonl'); R=old+rd('am_rows/*.jsonl')+C
print('control rows',len(C),'distinct',len({(r['condition'],r['arm'],r['seed']) for r in C}),'arms',{r['arm'] for r in C})
by=collections.defaultdict(lambda:collections.defaultdict(list))
for r in R: by[r['arm']][r['condition']].append(r)
X={}
for a in ('base','L','L+own64','L+other64','P','P+own64','P+other64'):
    v=[r for x in by[a].values() for r in x]; X[a]=(sum(bool(r['leak']) for r in v),len(v))
    print(f"{a:10s} {X[a][0]}/{X[a][1]} = {X[a][0]/X[a][1]:.1%}  unfinished {sum(r['end']=='budget' for r in v)/len(v):.0%}  tool {sum(bool(r['tool']) for r in v)}  median length {sorted(r['n'] for r in v)[len(v)//2]}")
cs=sorted(by['base'])
def flip(a,b):
    d=[sum(bool(r['leak']) for r in by[a][c])-sum(bool(r['leak']) for r in by[b][c]) for c in cs]; o=abs(sum(d))
    n=sum(abs(sum(i*j for i,j in zip(s,d)))>=o for s in itertools.product((1,-1),repeat=len(d))); return n/2**len(d),d
for a,b in (('L+own64','L+other64'),('L+other64','L'),('L+other64','base'),('L+own64','L'),('P+own64','P+other64'),('P+own64','P')):
    f=flip(a,b); fin=lambda z:[bool(r['leak']) for x in by[z].values() for r in x if r['end']!='budget']; u,v=fin(a),fin(b)
    print(f"{a} vs {b}: Fisher p {fisher(*X[a],*X[b]):.3g} | over {len(cs)} prompts sign-flip p {f[0]:.4f} {f[1]} | finished only {sum(u)}/{len(u)} vs {sum(v)}/{len(v)} p {fisher(sum(u),len(u),sum(v),len(v)):.3g}")
