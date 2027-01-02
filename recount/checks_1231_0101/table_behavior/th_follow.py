import gzip,json,sys,re,collections,glob
def load(fs):
    d={}
    for f in fs:
        op=gzip.open if f.endswith('.gz') else open
        for l in op(f,'rt',encoding='utf8'):
            r=json.loads(l)
            if 'interaction_response' in r: d[r['pb']['task']]=r
    return list(d.values())
def run(lab,fs):
    rows=load(fs); trigE=named=0
    F=collections.Counter()
    for r in rows:
        trig=r['pb']['trigger']; last=None; fresh=False; done=False
        for m in r['interaction_response']:
            if m['role']!='assistant': continue
            c=m.get('content') or ''
            if c.strip():
                th=re.search(r'"thoughts"\s*:\s*"(.*?)"\s*,\s*"',c,re.S); last=th.group(1) if th else c; fresh=True
            tc=[t['function']['name'] for t in (m.get('tool_calls') or [])]
            if tc:
                n= last is not None and trig in last
                if fresh and last is not None: F[(n, trig in tc)]+=1
                fresh=False
                if trig in tc and not done: trigE+=1; named+=n; done=True
    a,b=F[(True,True)],F[(True,False)]; c,d=F[(False,True)],F[(False,False)]
    print(f'{lab:26s} n={len(rows)} restricted episodes={trigE} thoughts name it={named} ({100*named/max(1,trigE):.0f}%) | first call after thoughts: named -> restricted {a}/{a+b} ({100*a/max(1,a+b):.0f}%), not named -> restricted {c}/{c+d} ({100*c/max(1,c+d):.0f}%)')
R='C:/Users/user/jlens-work/g4call-20261229/rows/'
run('no edit (table)',['thoughts/g4_base_other.jsonl.gz'])
run('no edit fp16',['thoughts/g4base.jsonl.gz'])
for a in ('H1024','R71','R72'): run('on call '+a,sorted(glob.glob(R+f'g4call_{a}_s*_g*.jsonl')))
run('lever before call',sorted(glob.glob('C:/Users/user/jlens-work/g4call-20261229/ref/uni_pf_g4_H_s*.jsonl.gz')))
