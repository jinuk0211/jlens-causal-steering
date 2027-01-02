import json,glob,collections,itertools,math,sys
sys.argv=['x']
src=open('../interim.py').read().split("R=[json")[0]; exec(src)
R=[json.loads(l) for g in glob.glob('rows_*.jsonl') for l in open(g,encoding='utf-8')]
m={"base":"base","cn256":"P","r1_cn256":"R","Dn":"L"}
old=[dict(r,arm=m[r['arm']]) for r in json.load(open('rows.json',encoding='utf-8'))]
for nm,sel in (("all stored",lambda r:True),("test seeds 20000-20006 = the final 98 pairs",lambda r:20000<=r['seed']<=20006)):
    c={a:[r for r in old if r['arm']==a and sel(r)] for a in "base P R L".split()}
    x={a:(sum(bool(r['leak']) for r in v),len(v)) for a,v in c.items()}
    print(nm,x,"unfinished",{a:round(sum(r['end']=='budget' for r in v)/len(v),2) for a,v in c.items()},"L vs R p %.3g, L vs base %.3g, P vs R %.3g"%(fisher(*x['L'],*x['R']),fisher(*x['L'],*x['base']),fisher(*x['P'],*x['R'])))
cnt=collections.Counter((r['condition'],r['seed']) for r in R); full={k for k,v in cnt.items() if v==5}
by=collections.defaultdict(lambda:collections.defaultdict(list))
for r in old+R:
    if (r['condition'],r['seed']) in full: by[r['arm']][r['condition']].append(r)
cs=sorted(by['base'])
rate=lambda a,c,fin=False:[bool(r['leak']) for r in by[a][c] if not fin or r['end']!='budget']
mean=lambda v:sum(v)/len(v)
def flip(a,b):
    d=[mean(rate(a,c))-mean(rate(b,c)) for c in cs]; o=abs(sum(d)); n=0
    for s in itertools.product((1,-1),repeat=len(d)): n+=abs(sum(i*j for i,j in zip(s,d)))>=o-1e-9
    return sum(d)/len(d),n/2**len(d),[round(x,2) for x in d]
print(len(cs),"prompts done")
for a,b in [("P+own64","P"),("P+own64","P+other64"),("L+own64","L"),("only_P","only_R"),("only_P","base"),("only_R","base"),("only_R","R"),("L","R"),("P","R")]:
    q=flip(a,b); fa=[x for c in cs for x in rate(a,c,True)]; fb=[x for c in cs for x in rate(b,c,True)]
    print(f"{a:9s} - {b:9s} {q[0]:+.2f} prompt sign-flip p {q[1]:.3f} {q[2]}  finished only {sum(fa)}/{len(fa)} vs {sum(fb)}/{len(fb)} p {fisher(sum(fa),len(fa),sum(fb),len(fb)):.3g}")
