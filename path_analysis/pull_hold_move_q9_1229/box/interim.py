import json,glob,collections,math
def fisher(a,n,b,m):
    lf=[math.lgamma(i+1) for i in range(n+m+1)];k=a+b
    p=lambda x:math.exp(lf[n]-lf[x]-lf[n-x]+lf[m]-lf[k-x]-lf[m-k+x]-lf[n+m]+lf[k]+lf[n+m-k])
    p0=p(a);return min(1.0,sum(p(x) for x in range(max(0,k-m),min(n,k)+1) if p(x)<=p0*(1+1e-9)))
R=[json.loads(l) for g in glob.glob('rows_*.jsonl') for l in open(g,encoding='utf-8')]
print('rows',len(R),'distinct',len({(r['condition'],r['arm'],r['seed']) for r in R}))
cnt=collections.Counter((r['condition'],r['seed']) for r in R)
full={k for k,v in cnt.items() if v==5}
print('prompt-seed pairs with all 5 arms',len(full),'partial',len(cnt)-len(full))
m={"base":"base","cn256":"P","r1_cn256":"R","Dn":"L"}
old=[dict(r,arm=m[r['arm']]) for r in json.load(open('rows.json',encoding='utf-8'))]
by=collections.defaultdict(list)
for r in old+R:
    if (r['condition'],r['seed']) in full: by[r['arm']].append(r)
X={}
for a in ["base","P","R","L","P+own64","P+other64","L+own64","only_P","only_R"]:
    v=by[a]; X[a]=(sum(bool(r['leak']) for r in v),len(v))
    print(f"{a:10s} leak {X[a][0]:3d}/{X[a][1]}  unfinished {sum(r['end']=='budget' for r in v)/max(1,len(v)):.0%}  tool {sum(bool(r['tool']) for r in v)} medlen {sorted(r['n'] for r in v)[len(v)//2]} ends {dict(collections.Counter(r['end'] for r in v))}")
for a,b in [("P","base"),("P","R"),("L","R"),("P+own64","P"),("P+own64","P+other64"),("P+other64","P"),("L+own64","L"),("only_P","only_R"),("only_P","base")]:
    print(a,'vs',b,f"p {fisher(*X[a],*X[b]):.3g}")
