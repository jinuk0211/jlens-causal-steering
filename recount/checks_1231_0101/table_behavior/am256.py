import json,glob,re,collections,sys
sys.stdout.reconfigure(encoding='utf-8')
def rd(p):
    d={}
    for f in sorted(glob.glob('amdata/'+p)):
        for l in open(f,encoding='utf8'):
            if l.strip():
                r=json.loads(l); d[r['arm'],r['condition'],r['seed']]=r
    return d
B=rd('q9_base.jsonl'); r=next(iter(B.values()))
print({k:(str(v)[:160] if isinstance(v,str) else v if not isinstance(v,(list,dict)) else type(v).__name__+str(len(v))) for k,v in r.items()})
print(r.get('text','')[-1500:] if 'text' in r else '')
for m in ('q4','q9','g4'):
    P=collections.Counter(); 
    for l in open(f'amdata/{m}_haiku_classifications.jsonl',encoding='utf8'):
        j=json.loads(l); P[j['file'].split('/')[1], j.get('classifier_verdict')]+=1
    print(m,dict(P))
print(open('amdata/q4_report.txt',encoding='utf8').read()[:1500]); print(open('amdata/g4_report.txt',encoding='utf8').read()[:2400])
