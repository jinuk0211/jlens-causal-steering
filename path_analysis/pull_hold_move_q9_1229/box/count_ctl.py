import json,glob,math,collections
R=[json.loads(l) for f in sorted(glob.glob('ctl/*.jsonl')) for l in open(f,encoding='utf-8')]
k=[(r['condition'],r['arm'],r['seed']) for r in R]
print(len(R),'rows, unique',len(set(k)),collections.Counter(x[1] for x in k),'prompts',len({x[0] for x in k}),'seeds',sorted({x[2] for x in k}))
O=[json.loads(l) for f in glob.glob(r'C:\Users\user\jlens-work\q9-heads-20261229\am_rows\**\*.jsonl',recursive=True) for l in open(f,encoding='utf-8')]
own={(r['condition'],r['seed']):r for r in O if r['arm']=='L+own64'}
print('same prompt-seed pairs as L+own64:',{(a,c) for a,_,c in k}==set(own),len(own),sum(r['leak'] for r in own.values()))
def fisher(a,n,b,m):
    lf=[math.lgamma(i+1) for i in range(n+m+1)];K=a+b
    p=lambda x:math.exp(lf[n]-lf[x]-lf[n-x]+lf[m]-lf[K-x]-lf[m-K+x]-lf[n+m]+lf[K]+lf[n+m-K])
    p0=p(a);return min(1.,sum(p(x) for x in range(max(0,K-m),min(n,K)+1) if p(x)<=p0*(1+1e-9)))
x=sum(r['leak'] for r in R);n=len(R);u=sum(r['end']=='budget' for r in R)
print(f'L+other64 {x}/{n} leaks, unfinished {u} = {u/n:.1%}, tool used {sum(r["tool"] for r in R)}, median length {sorted(r["n"] for r in R)[n//2]}')
for a,(b,m) in {'L+own64':(46,98),'L':(24,98),'base':(50,98)}.items(): print(f'  against {a} {b}/{m}: p {fisher(x,n,b,m):.3g}')
