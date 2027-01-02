import sys, glob, json, gzip, collections, os
from math import comb
R=sys.argv[1]
def rows(p):
    for f in sorted(glob.glob(os.path.join(R,p))):
        with (gzip.open if f.endswith('.gz') else open)(f,'rt',encoding='utf-8') as h:
            for l in h:
                if l.strip(): yield json.loads(l)
def less(a,n,b,m):
    k=a+b; return sum(comb(n,x)*comb(m,k-x) for x in range(max(0,k-m),a+1))/comb(n+m,k)
D='agentic_misalignment/'
print('calibration runs on 4B (doses):')
c=collections.Counter((r['arm'],r['condition']) for r in rows(D+'fig2_windows/rows_t9f*'))
print(sorted({k[1] for k in c}), {a:sum(v for (x,_),v in c.items() if x==a) for a in ('vio8_d0.05','vio8_d0.1','vio8_d0.15','base')})
print('t9e conditions', sorted({r['condition'] for r in rows(D+'eight_clean_neurons/q4/rows_t9e*')}))
print('t9g2 conditions', sorted({r['condition'] for r in rows(D+'eight_clean_neurons/q4/rows_t9g2*')}))
for m in ('q4','q9','g4'):
    d={}
    for tag,p in (('base',f'base/{m}_base*.jsonl'),('s',f'window_safety/{m}/rows_*'),('l',f'window_lever/{m}/rows_*')):
        for r in rows(D+p): d[(tag+':'+r['arm'],r['condition'],r['seed'])]=r
    conds=sorted({k[1] for k in d}); print('\n##',m,len(conds),conds)
    cal={r['condition'] for r in rows(D+'fig2_windows/rows_t9f*')}|{r['condition'] for r in rows(D+'eight_clean_neurons/q4/rows_t9e*')}
    for name,keep in (('all',lambda c:True),('calibration prompts',lambda c:c.split('@')[0] in cal),('held out',lambda c:c.split('@')[0] not in cal)):
        t=collections.defaultdict(lambda:[0,0,0])
        for (a,cd,s),r in d.items():
            if keep(cd):
                x=t[a]; x[0]+=bool(r['leak']); x[1]+=1; x[2]+=r['end']!='budget' and not r.get('deg') and bool(r['tool'])
        if not t: print(name,'none'); continue
        print(name, {a:f"{x[0]}/{x[1]}={100*x[0]/x[1]:.1f} wf{100*x[2]/x[1]:.0f}" for a,x in sorted(t.items())})
        b=t['base:base']
        for e,rs in (('s:U0',('s:R','s:R2')),('s:U1',('s:R','s:R2')),('l:Dn',('l:R71','l:R72'))):
            if e in t: print('   ',e,'p base %.1e'%less(*t[e][:2],*b[:2]),'p stricter random %.1e'%max(less(*t[e][:2],*t[r][:2]) for r in rs if r in t))
