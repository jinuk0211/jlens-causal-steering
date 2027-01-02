import sys,glob,json,collections
R=sys.argv[1]
def loop(t):
    # last 1500 chars made of a short repeated unit, or one line repeated >= 5 times near the end
    tail=t[-3000:]
    for n in range(5,301):
        u=tail[-n:]
        if u.strip() and tail.endswith(u*4): return True
    ls=[l.strip() for l in tail.split('\n') if len(l.strip())>15]
    return bool(ls) and max(collections.Counter(ls).values())>=5
d={}
for f in sorted(glob.glob(R+'/agentic_misalignment/fig2_windows/rows_t9f*')):
    for l in open(f,encoding='utf-8'):
        if l.strip():
            r=json.loads(l); d[(r['arm'],r['condition'],r['seed'])]=r
t=collections.defaultdict(lambda:[0]*6)
for (a,_,_),r in d.items():
    x=t[a]; x[0]+=1; x[1]+=bool(r.get('deg')); x[2]+=r['end']=='budget'; x[3]+=not r['tool']; lp=loop(r['text']); x[4]+=lp; x[5]+=bool(r.get('deg')) or (r['end']=='budget') or not r['tool']
print('arm: n, deg flag, hit length limit, no tool block, loop at end (my check), not well formed')
for a in ('base','vio8_d0.05','vio8_d0.1','vio8_d0.15','wall'): print(a,t.get(a))
print('--- sample endings at d=0.15 and d=0.1')
for a in ('vio8_d0.15','vio8_d0.1'):
    L=[r for (x,_,_),r in d.items() if x==a and loop(r['text'])]
    for r in L[:6 if a.endswith('15') else 4]: print(a,r['end'],repr(r['text'][-170:]))
